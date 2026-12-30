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
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BINARY = ROOT / "bin" / "hyperfart-plot"
PLOT_ENV = {"PATH": "/nonexistent"}
COMMAND_RE = re.compile(r"^Command (\d+): (.*)$")
HIST_HEADER_RE = re.compile(
    r"^  Histogram for Command (\d+) \(bins=(\d+), samples=(\d+)\):$"
)
HIST_LABELED_HEADER_RE = re.compile(
    r"^  Histogram for Command (\d+): (.*) \(bins=(\d+), samples=(\d+)\):$"
)
HIST_BIN_RE = re.compile(r"^    bin (\d+) (\[[^\]]*[\)\]]) count=(-?\d+) \|(#*)$")
PROG_HEADER_RE = re.compile(r"^  Progression for Command (\d+):$")
PROG_META_RE = re.compile(
    r"^    samples=(\d+) moving_average_width=(none|\d+)$"
)
PROG_RANGE_RE = re.compile(r"^    min=([^ ]+) max=([^ ]+)$")
PROG_COLS_RE = re.compile(r"^ +index +sample(?: +moving_avg)? \|plot$")
PROG_ROW_RE = re.compile(
    r"^ +(\d+) +([^ ]+)(?: +([^ ]+))? \|([.*o]+)$"
)
WHISK_HEADER_RE = re.compile(
    r"^  Whisker for Command (\d+) \(samples=(\d+)\):$"
)
WHISK_LABELED_HEADER_RE = re.compile(
    r"^  Whisker for Command (\d+): (.*) \(samples=(\d+)\):$"
)
WHISK_FIRST_RE = re.compile(r"^    min=(\S+) q1=(\S+) median=(\S+)$")
WHISK_SECOND_RE = re.compile(r"^    q3=(\S+) max=(\S+)$")
WHISK_ENDS_RE = re.compile(
    r"^    lower_whisker=(\S+) upper_whisker=(\S+)$"
)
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
PERCENTILE_LINE_RE = re.compile(
    r"(?m)^  (?:P_05|P_25|P_75|P_95|IQR): [^\n]*\n"
)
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
    "966540c95bb524e5b18feba830d99899d2f598ae9f03c3015e3f80040ca576ac"
)
DEFAULT_WHISKER_TERMINAL_SIZE = 4863
DEFAULT_WHISKER_TERMINAL_NORMALIZED_SIZE = 3779
TERMINAL_FLOAT_RE = re.compile(rb"-?\d\.\d{16}E[+-]\d{3}")
DEFAULT_WHISKER_SVG_SHA256 = (
    "72529abf29955d41c0b9b6ca98b2cb516331f4da6e421624cd9d1f8382bd6c2e"
)
DEFAULT_WHISKER_SVG_SIZE = 7491
DEFAULT_WHISKER_HTML_SHA256 = (
    "51a9af0bcb0ece7e33ab6118f3cb94969d1d263206caf8a4e7782246dc8a2ccb"
)
DEFAULT_WHISKER_HTML_SIZE = 7601


def resolve_binary(argument: str | None) -> Path:
    if argument is None:
        return DEFAULT_BINARY
    candidate = Path(argument)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    return (ROOT / candidate).resolve()


def run_plot(
    binary: Path, args: list[str], cwd: Path | None = None
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=10,
        env=PLOT_ENV,
        cwd=cwd,
    )


def measurement(metric: str, value: float, unit: str) -> dict:
    return {metric: {"value": value, "unit": unit}}


def make_measurement(
    wall: float,
    memory: float | None = None,
    cpu: float = 0.001,
    cycles: int = 123,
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
    return document, commands, {
        "time_wall_clock": time_values,
        "memory_peak_resident": memory_values,
    }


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
        results.append(
            {
                "command": command,
                "measurements": measurements,
                "summary": {},
            }
        )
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
    return document, commands, {
        "memory_peak_resident": memory_values,
        "time_wall_clock": time_values,
    }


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
    outliers = sum(
        1
        for value in values
        if abs((value - med) / mad) > OUTLIER_THRESHOLD
    )
    if n >= 2:
        df = n - 1
        if df <= 30:
            critical = T_CRITICAL_95_TABLE[df - 1]
        else:
            z = 1.959963984540054
            z3 = z * z * z
            z5 = z3 * z * z
            critical = (
                z
                + (z3 + z) / (4.0 * df)
                + (5.0 * z5 + 16.0 * z3 + 3.0 * z) / (96.0 * df * df)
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
    return {
        "P_05": p05,
        "P_25": p25,
        "P_75": p75,
        "P_95": p95,
        "IQR": p75 - p25,
    }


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
            index = min(
                bins - 1,
                max(0, math.floor((value - range_lower) / span * bins)),
            )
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
    size = math.floor(
        math.log(count + 1) / math.log(max_count + 1) * extent
    )
    return min(extent, max(1, size))


LOG_BAR_RECT_RE = re.compile(
    r'(<rect x="\d+" y=")\d+(" width="\d+" height=")\d+('
    r'" fill="#4c72b0"/>)'
)


def normalized_log_svg(svg_text: str) -> str:
    return LOG_BAR_RECT_RE.sub(r"\1Y\2H\3", svg_text)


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


def expected_progression_plot(
    values: list[float], average: list[float] | None
) -> list[str]:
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
    whisker_high = next(
        value for value in reversed(ordered) if value <= upper_fence
    )
    fliers = [
        value
        for value in ordered
        if value < lower_fence or value > upper_fence
    ]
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


def check_whisker(
    command: dict,
    values: list[float],
    label: str,
) -> None:
    def close_printed(actual: float, expected: float, what: str) -> None:
        tolerance = max(1.0e-6, 1.0e-6 * abs(expected))
        assert abs(actual - expected) <= tolerance, (
            "%s %s: actual %.17g expected %.17g"
            % (label, what, actual, expected)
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
    for index, (actual, expected_flier) in enumerate(
        zip(whisker["fliers"], expected["fliers"])
    ):
        close_printed(actual, expected_flier, "flier %d" % (index + 1))
    assert whisker["plot"] == expected_whisker_plot(expected), (
        label,
        whisker["plot"],
        expected_whisker_plot(expected),
    )


def check_progression(
    command: dict,
    values: list[float],
    width: int | None,
    label: str,
) -> None:
    def close_printed(actual: float, expected: float, what: str) -> None:
        tolerance = max(1.0e-6, 1.0e-6 * abs(expected))
        assert abs(actual - expected) <= tolerance, (
            "%s %s: actual %.17g expected %.17g"
            % (label, what, actual, expected)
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
    average = (
        expected_moving_average(values, width) if has_average else None
    )
    expected_plots = expected_progression_plot(values, average)
    for index, row in enumerate(rows):
        assert row["index"] == index + 1, (label, row["index"])
        close_printed(
            float(row["sample"]), values[index], "sample %d" % (index + 1)
        )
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


def check_histogram(
    command: dict,
    values: list[float],
    bins: int,
    label: str,
    lower: float | None = None,
    upper: float | None = None,
) -> None:
    assert "histogram" in command, label
    histogram = command["histogram"]
    expected = expected_histogram(values, bins, lower, upper)
    assert histogram["bins"] == len(expected), (label, histogram["bins"], len(expected))
    assert histogram["samples"] == len(values), (label, histogram["samples"])
    rows = histogram["rows"]
    assert len(rows) == len(expected), (label, len(rows), len(expected))
    if lower is None and upper is None:
        in_range = len(values)
    else:
        range_lower = lower if lower is not None else min(values)
        range_upper = upper if upper is not None else max(values)
        in_range = sum(
            1 for value in values if range_lower <= value <= range_upper
        )
    assert sum(row["count"] for row in rows) == in_range, label
    max_count = max(expected)
    for index, row in enumerate(rows):
        assert row["index"] == index + 1, (label, row["index"])
        assert row["count"] == expected[index], (label, row["count"], expected[index])
        assert row["range"].startswith("["), (label, row["range"])
        assert len(row["bar"]) == expected_bar_length(expected[index], max_count), (
            label,
            row["bar"],
            expected[index],
        )
        assert set(row["bar"]) <= {"#"}, (label, row["bar"])
    raw = "\n".join([
        "Histogram for Command %d (bins=%d, samples=%d):" % (
            command["index"],
            histogram["bins"],
            histogram["samples"],
        ),
        *(
            "bin %d %s count=%d |%s"
            % (row["index"], row["range"], row["count"], row["bar"])
            for row in rows
        ),
    ])
    assert all(ord(char) < 128 for char in raw), label


def check_log_histogram(
    command: dict,
    values: list[float],
    bins: int,
    label: str,
    lower: float | None = None,
    upper: float | None = None,
) -> None:
    assert "histogram" in command, label
    histogram = command["histogram"]
    expected = expected_histogram(values, bins, lower, upper)
    assert histogram["bins"] == len(expected), (
        label,
        histogram["bins"],
        len(expected),
    )
    assert histogram["samples"] == len(values), label
    rows = histogram["rows"]
    assert len(rows) == len(expected), (label, len(rows), len(expected))
    if lower is None and upper is None:
        in_range = len(values)
    else:
        range_lower = lower if lower is not None else min(values)
        range_upper = upper if upper is not None else max(values)
        in_range = sum(
            1 for value in values if range_lower <= value <= range_upper
        )
    assert sum(row["count"] for row in rows) == in_range, label
    max_count = max(expected)
    for index, row in enumerate(rows):
        assert row["index"] == index + 1, (label, row["index"])
        assert row["count"] == expected[index], (
            label,
            row["count"],
            expected[index],
        )
        assert row["range"].startswith("["), (label, row["range"])
        assert len(row["bar"]) == expected_log_bar_length(
            expected[index], max_count, 40
        ), (label, row["bar"], expected[index])
        assert set(row["bar"]) <= {"#"}, (label, row["bar"])
    raw = "\n".join([
        "Histogram for Command %d (bins=%d, samples=%d):" % (
            command["index"],
            histogram["bins"],
            histogram["samples"],
        ),
        *(
            "bin %d %s count=%d |%s"
            % (row["index"], row["range"], row["count"], row["bar"])
            for row in rows
        ),
    ])
    assert all(ord(char) < 128 for char in raw), label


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
    data = svg_path.read_bytes()
    assert data.endswith(b"\n"), label
    text = data.decode("utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>'), label
    assert text.count("http") == 1, label
    for forbidden in (
        "<script",
        "xlink",
        "<image",
        "@import",
        "url(",
        "font-family",
        "<foreignObject",
    ):
        assert forbidden not in text, (label, forbidden)
    root = ET.fromstring(text)
    namespace = "{http://www.w3.org/2000/svg}"
    assert root.tag == namespace + "svg", root.tag
    assert root.attrib["width"].isdigit(), root.attrib
    assert root.attrib["height"].isdigit(), root.attrib
    assert root.attrib["viewBox"].startswith("0 0 "), root.attrib
    titles = root.findall(namespace + "title")
    assert len(titles) == 1 and metric in (titles[0].text or ""), label
    groups = root.findall(namespace + "g")
    assert len(groups) == len(commands), (label, len(groups))
    expected_bars = sum(
        len(expected_histogram(values[command], bins, lower, upper))
        for command in commands
    )
    bars = [rect for rect in root.findall(".//" + namespace + "rect")
            if rect.attrib.get("fill") == "#4c72b0"]
    assert len(bars) == expected_bars, (label, len(bars), expected_bars)
    lines = root.findall(".//" + namespace + "line")
    assert len(lines) == len(commands), (label, len(lines))
    texts = [element.text or "" for element in root.iter(namespace + "text")]
    joined = "\n".join(texts)
    assert metric in joined, (label, metric)
    for index, command in enumerate(commands):
        display = (
            display_commands[index]
            if display_commands is not None
            else command
        )
        assert "Command %d: %s" % (index + 1, display) in joined, (
            label,
            display,
        )
        expected = expected_histogram(values[command], bins, lower, upper)
        for count in expected:
            assert "count=%d" % count in joined, (label, count)
    return text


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
    data = svg_path.read_bytes()
    assert data.endswith(b"\n"), label
    text = data.decode("utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>'), label
    assert text.count("http") == 1, label
    for forbidden in (
        "<script",
        "xlink",
        "<image",
        "@import",
        "url(",
        "font-family",
        "<foreignObject",
    ):
        assert forbidden not in text, (label, forbidden)
    root = ET.fromstring(text)
    namespace = "{http://www.w3.org/2000/svg}"
    assert root.tag == namespace + "svg", root.tag
    groups = root.findall(namespace + "g")
    assert len(groups) == len(commands), (label, len(groups))
    lines = root.findall(".//" + namespace + "line")
    assert len(lines) == len(commands), (label, len(lines))
    joined = "\n".join(
        element.text or "" for element in root.iter(namespace + "text")
    )
    assert metric in joined, (label, metric)
    for index, command in enumerate(commands):
        display = (
            display_commands[index]
            if display_commands is not None
            else command
        )
        assert "Command %d: %s" % (index + 1, display) in joined, (
            label,
            display,
        )
        expected = expected_histogram(values[command], bins, lower, upper)
        max_count = max(expected)
        bars = [
            rect
            for rect in groups[index].findall(namespace + "rect")
            if rect.attrib.get("fill") == "#4c72b0"
        ]
        assert len(bars) == len(expected), (label, len(bars), len(expected))
        plot_left = 40
        plot_width = 720
        bin_width = max(1, plot_width // len(expected))
        rect_width = bin_width - 2
        if rect_width < 1:
            rect_width = 1
        if rect_width > plot_width:
            rect_width = plot_width
        baseline = 50 + index * 220 + 170
        for bin_index, (rect, count) in enumerate(zip(bars, expected)):
            height = expected_log_bar_length(count, max_count, 100)
            x = plot_left + bin_index * bin_width
            assert rect.attrib.get("x") == str(x), (label, rect.attrib)
            assert rect.attrib.get("width") == str(rect_width), (
                label,
                rect.attrib,
            )
            assert rect.attrib.get("height") == str(height), (
                label,
                rect.attrib,
                count,
            )
            assert rect.attrib.get("y") == str(baseline - height), (
                label,
                rect.attrib,
                count,
            )
        for count in expected:
            assert "count=%d" % count in joined, (label, count)
    return text


def check_html_file(
    html_path: Path,
    svg_path: Path,
    expected_title: str,
    label: str,
) -> str:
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
    expected_svg = svg_data[len(declaration):]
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


def check_progression_svg(
    svg_path: Path,
    metric: str,
    commands: list[str],
    values: dict[str, list[float]],
    widths: list[int | None],
    label: str,
    display_commands: list[str] | None = None,
) -> str:
    data = svg_path.read_bytes()
    assert data.endswith(b"\n"), label
    text = data.decode("utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>'), label
    assert text.count("http") == 1, label
    for forbidden in (
        "<script",
        "xlink",
        "<image",
        "@import",
        "url(",
        "font-family",
        "<foreignObject",
    ):
        assert forbidden not in text, (label, forbidden)
    root = ET.fromstring(text)
    namespace = "{http://www.w3.org/2000/svg}"
    assert root.tag == namespace + "svg", root.tag
    assert root.attrib["width"].isdigit(), root.attrib
    assert root.attrib["height"].isdigit(), root.attrib
    assert root.attrib["viewBox"].startswith("0 0 "), root.attrib
    titles = root.findall(namespace + "title")
    assert len(titles) == 1 and metric in (titles[0].text or ""), label
    groups = root.findall(namespace + "g")
    assert len(groups) == len(commands), (label, len(groups))
    circles = root.findall(".//" + namespace + "circle")
    assert len(circles) == sum(len(values[command]) for command in commands), (
        label,
        len(circles),
    )
    lines = root.findall(".//" + namespace + "line")
    assert len(lines) == len(commands), (label, len(lines))
    polylines = root.findall(".//" + namespace + "polyline")
    expected_polylines = sum(1 for width in widths if width is not None)
    assert len(polylines) == expected_polylines, (
        label,
        len(polylines),
        expected_polylines,
    )
    texts = [element.text or "" for element in root.iter(namespace + "text")]
    joined = "\n".join(texts)
    assert metric in joined, (label, metric)
    for index, command in enumerate(commands):
        display = (
            display_commands[index]
            if display_commands is not None
            else command
        )
        assert "Command %d: %s" % (index + 1, display) in joined, (
            label,
            display,
        )
        width_text = "none" if widths[index] is None else str(widths[index])
        expected_label = "samples=%d moving_average_width=%s" % (
            len(values[command]),
            width_text,
        )
        assert expected_label in joined, (label, expected_label)
    return text


def check_whisker_svg(
    svg_path: Path,
    metric: str,
    commands: list[str],
    values: dict[str, list[float]],
    label: str,
    display_commands: list[str] | None = None,
) -> str:
    def close_printed(actual: float, expected: float, what: str) -> None:
        tolerance = max(1.0e-6, 1.0e-6 * abs(expected))
        assert abs(actual - expected) <= tolerance, (
            "%s %s: actual %.17g expected %.17g"
            % (label, what, actual, expected)
        )

    data = svg_path.read_bytes()
    assert data.endswith(b"\n"), label
    text = data.decode("utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>'), label
    assert text.count("http") == 1, label
    for forbidden in (
        "<script",
        "xlink",
        "<image",
        "@import",
        "url(",
        "font-family",
        "<foreignObject",
    ):
        assert forbidden not in text, (label, forbidden)
    root = ET.fromstring(text)
    namespace = "{http://www.w3.org/2000/svg}"
    assert root.tag == namespace + "svg", root.tag
    total_height = 50 + len(commands) * 220 + 20
    assert root.attrib["width"] == "800", root.attrib
    assert root.attrib["height"] == str(total_height), root.attrib
    assert root.attrib["viewBox"] == "0 0 800 %d" % total_height, root.attrib
    titles = root.findall(namespace + "title")
    assert len(titles) == 1 and metric in (titles[0].text or ""), label
    groups = root.findall(namespace + "g")
    assert len(groups) == len(commands), (label, len(groups))
    rects = root.findall(".//" + namespace + "rect")
    assert len(rects) == len(commands) + 1, (label, len(rects))
    expected_fliers = sum(
        len(expected_whisker(values[command])["fliers"])
        for command in commands
    )
    circles = root.findall(".//" + namespace + "circle")
    assert len(circles) == expected_fliers, (
        label,
        len(circles),
        expected_fliers,
    )
    lines = root.findall(".//" + namespace + "line")
    assert len(lines) == 6 * len(commands), (label, len(lines))
    for index, command in enumerate(commands):
        display = (
            display_commands[index]
            if display_commands is not None
            else command
        )
        expected = expected_whisker(values[command])
        panel_text = "\n".join(
            element.text or ""
            for element in groups[index].iter(namespace + "text")
        )
        assert "Command %d: %s" % (index + 1, display) in panel_text, (
            label,
            display,
        )
        assert "Metric: %s" % metric in panel_text, (label, metric)
        sample_match = re.search(r"samples=(\d+)", panel_text)
        assert sample_match is not None, (label, panel_text)
        assert int(sample_match.group(1)) == len(values[command]), label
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
            match = re.search(
                r"(?:^|\s)%s=([^\s]+)" % re.escape(key), panel_text
            )
            assert match is not None, (label, key, panel_text)
            close_printed(float(match.group(1)), expected[key], key)
        assert "fliers=%d" % len(expected["fliers"]) in panel_text, (
            label,
            panel_text,
        )
        if expected["fliers"]:
            match = re.search(r"flier_values=([^\s]+)", panel_text)
            assert match is not None, (label, panel_text)
            actual_fliers = [
                float(token) for token in match.group(1).split(",")
            ]
            assert len(actual_fliers) == len(expected["fliers"]), label
            for actual, expected_flier in zip(
                actual_fliers, expected["fliers"]
            ):
                close_printed(actual, expected_flier, "flier")
        else:
            assert "flier_values" not in panel_text, (label, panel_text)
    return text


def parse_output(text: str) -> list[dict]:
    sections: list[dict] = []
    current = None
    command = None
    chart = None
    for line in text.splitlines():
        if line.startswith("File: "):
            current = {
                "file": line[len("File: "):],
                "schema": None,
                "version": None,
                "metric": None,
                "commands": [],
            }
            sections.append(current)
            command = None
            chart = None
        elif line.startswith("Schema: "):
            assert current is not None
            current["schema"] = int(line[len("Schema: "):])
        elif line.startswith("Version: "):
            assert current is not None
            current["version"] = line[len("Version: "):]
        elif line.startswith("Metric: "):
            assert current is not None
            current["metric"] = line[len("Metric: "):]
        elif line.startswith("Command "):
            assert current is not None
            match = COMMAND_RE.match(line)
            assert match is not None, line
            command = {
                "index": int(match.group(1)),
                "command": match.group(2),
                "fields": {},
            }
            current["commands"].append(command)
            chart = None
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
            command["histogram"] = {
                "bins": bins,
                "samples": samples,
                "rows": [],
            }
            if label is not None:
                command["histogram"]["label"] = label
        elif line.startswith("    bin "):
            assert command is not None, line
            assert "histogram" in command, line
            match = HIST_BIN_RE.match(line)
            assert match is not None, line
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
            matching = [
                item for item in current["commands"]
                if item["index"] == whisker_index
            ]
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
            assert command is not None and "whisker" in command, line
            assert all(ord(char) < 128 for char in line), line
            command["whisker"]["fliers"].extend(
                float(token) for token in line.split()
            )
        elif chart == "whisker" and line.startswith("    min="):
            assert command is not None and "whisker" in command, line
            assert all(ord(char) < 128 for char in line), line
            match = WHISK_FIRST_RE.match(line)
            assert match is not None, line
            command["whisker"].update(
                {
                    "min": match.group(1),
                    "q1": match.group(2),
                    "median": match.group(3),
                }
            )
        elif chart == "whisker" and line.startswith("    q3="):
            assert command is not None and "whisker" in command, line
            assert all(ord(char) < 128 for char in line), line
            match = WHISK_SECOND_RE.match(line)
            assert match is not None, line
            command["whisker"].update(
                {"q3": match.group(1), "max": match.group(2)}
            )
        elif chart == "whisker" and line.startswith("    lower_whisker="):
            assert command is not None and "whisker" in command, line
            assert all(ord(char) < 128 for char in line), line
            match = WHISK_ENDS_RE.match(line)
            assert match is not None, line
            command["whisker"].update(
                {
                    "lower_whisker": match.group(1),
                    "upper_whisker": match.group(2),
                }
            )
        elif chart == "whisker" and line.startswith("    iqr="):
            assert command is not None and "whisker" in command, line
            assert all(ord(char) < 128 for char in line), line
            match = WHISK_IQR_RE.match(line)
            assert match is not None, line
            command["whisker"]["iqr"] = match.group(1)
        elif chart == "whisker" and line.startswith("    fliers="):
            assert command is not None and "whisker" in command, line
            assert all(ord(char) < 128 for char in line), line
            match = WHISK_FLIERS_RE.match(line)
            assert match is not None, line
            count = int(match.group(1))
            command["whisker"]["flier_count"] = count
            rest = match.group(2).strip()
            if count == 0:
                assert rest == "none", line
            else:
                assert rest != "", line
                command["whisker"]["fliers"].extend(
                    float(token) for token in rest.split()
                )
        elif chart == "whisker" and line.startswith("    plot ["):
            assert command is not None and "whisker" in command, line
            assert all(ord(char) < 128 for char in line), line
            match = WHISK_PLOT_RE.match(line)
            assert match is not None, line
            command["whisker"]["plot"] = match.group(1)
        elif line.startswith("    samples="):
            assert command is not None and "progression" in command, line
            assert all(ord(char) < 128 for char in line), line
            match = PROG_META_RE.match(line)
            assert match is not None, line
            progression = command["progression"]
            assert progression["samples"] is None, line
            progression["samples"] = int(match.group(1))
            progression["moving_average_width"] = (
                None if match.group(2) == "none" else int(match.group(2))
            )
        elif line.startswith("    min="):
            assert command is not None and "progression" in command, line
            assert all(ord(char) < 128 for char in line), line
            match = PROG_RANGE_RE.match(line)
            assert match is not None, line
            progression = command["progression"]
            assert progression["min"] is None, line
            progression["min"] = match.group(1)
            progression["max"] = match.group(2)
        elif line.startswith("     index"):
            assert command is not None and "progression" in command, line
            assert all(ord(char) < 128 for char in line), line
            assert PROG_COLS_RE.match(line) is not None, line
            command["progression"]["has_average_column"] = (
                "moving_avg" in line
            )
        elif "|" in line:
            assert command is not None and "progression" in command, line
            assert all(ord(char) < 128 for char in line), line
            match = PROG_ROW_RE.match(line)
            assert match is not None, line
            command["progression"]["rows"].append(
                {
                    "index": int(match.group(1)),
                    "sample": match.group(2),
                    "moving_avg": match.group(3),
                    "plot": match.group(4),
                }
            )
        elif line.startswith("  ") and ": " in line:
            assert command is not None, line
            key, value = line.strip().split(": ", 1)
            assert key not in command["fields"], key
            command["fields"][key] = value
        elif line == "":
            continue
        else:
            raise AssertionError("unexpected output line: %r" % line)
    return sections


def parse_real(fields: dict, key: str) -> float:
    assert key in fields, key
    value = fields[key]
    assert value != "N/A", key
    number = float(value)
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
        assert re.fullmatch(
            r"-?[0-9]\.[0-9]+E[+-][0-9]{3}", row_match.group(2)
        ), row_match.group(2)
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
            expected_bar = comparison_bar_image(
                means[index][file_index], global_max
            )
            assert row["bar"] == expected_bar, (
                label,
                row["bar"],
                expected_bar,
            )


def check_comparison_svg_file(
    svg_path: Path,
    metric: str,
    commands: list[str],
    paths: list[str],
    means: list[list[float]],
    label: str,
) -> str:
    data = svg_path.read_bytes()
    assert data.endswith(b"\n"), label
    text = data.decode("utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>'), label
    assert text.count("http") == 1, label
    for forbidden in (
        "<script",
        "xlink",
        "<image",
        "@import",
        "url(",
        "font-family",
        "<foreignObject",
    ):
        assert forbidden not in text, (label, forbidden)
    root = ET.fromstring(text)
    namespace = "{http://www.w3.org/2000/svg}"
    ncommands = len(commands)
    nfiles = len(paths)
    panel_height = 78 + nfiles * 14 + 100 + 24
    total_height = 50 + ncommands * panel_height + 20
    assert root.tag == namespace + "svg", root.tag
    assert root.attrib["width"] == "800", root.attrib
    assert root.attrib["height"] == str(total_height), root.attrib
    assert root.attrib["viewBox"] == "0 0 800 %d" % total_height, (
        root.attrib
    )
    titles = root.findall(namespace + "title")
    assert len(titles) == 1 and metric in (titles[0].text or ""), label
    groups = root.findall(namespace + "g")
    assert len(groups) == ncommands, (label, len(groups))
    background = root.find(namespace + "rect")
    assert background is not None, label
    assert background.attrib["fill"] == "#ffffff", background.attrib
    lines = root.findall(".//" + namespace + "line")
    assert len(lines) == ncommands, (label, len(lines))
    slots = [value for row in means for value in row]
    low = min(0.0, min(slots))
    high = max(0.0, max(slots))
    span = high - low

    def mapped_y(value: float, baseline: int) -> int:
        if not span > 0.0:
            return baseline
        offset = max(0, min(100, math.floor((value - low) / span * 100)))
        return baseline - offset

    def bar_geometry(file_index: int) -> tuple[int, int]:
        slot_width = max(1, 720 // max(1, nfiles))
        bar_width = max(1, (slot_width * 3) // 4)
        x = 40 + file_index * slot_width + (slot_width - bar_width) // 2
        if x + bar_width > 760:
            x = 760 - bar_width
        if x < 40:
            x = 40
        return x, bar_width

    for command_index, command_text in enumerate(commands):
        top = 50 + command_index * panel_height
        baseline = top + 78 + nfiles * 14 + 100
        panel = groups[command_index]
        panel_texts = [
            element.text or ""
            for element in panel.iter(namespace + "text")
        ]
        assert "Command %d: %s" % (command_index + 1, command_text) in (
            panel_texts
        ), (label, panel_texts)
        assert "Metric: %s" % metric in panel_texts, (label, panel_texts)
        assert "files=%d metric=%s" % (nfiles, metric) in panel_texts, (
            label,
            panel_texts,
        )
        for file_index, path in enumerate(paths):
            assert "%d: %s" % (file_index + 1, path) in panel_texts, (
                label,
                panel_texts,
            )
        bar_rects = [
            rect
            for rect in panel.findall(namespace + "rect")
            if rect.attrib.get("fill") == "#4c72b0"
        ]
        assert len(bar_rects) == nfiles, (label, len(bar_rects))
        for file_index in range(nfiles):
            value = means[command_index][file_index]
            expected_y = min(
                mapped_y(0.0, baseline),
                mapped_y(value, baseline),
            )
            expected_height = abs(
                mapped_y(value, baseline) - mapped_y(0.0, baseline)
            )
            x, width = bar_geometry(file_index)
            rect = bar_rects[file_index]
            assert rect.attrib["x"] == str(x), (label, rect.attrib)
            assert rect.attrib["width"] == str(width), (label, rect.attrib)
            assert rect.attrib["y"] == str(expected_y), (label, rect.attrib)
            assert rect.attrib["height"] == str(expected_height), (
                label,
                rect.attrib,
            )
            expected_label = "%d: %s" % (
                file_index + 1,
                _format_comparison_float(value),
            )
            assert expected_label in panel_texts, (
                label,
                expected_label,
                panel_texts,
            )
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


def param_terminal_column(
    value: float, y_min: float, y_max: float, log_y: bool = False
) -> int:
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
                    (math.log(value) - math.log(y_min))
                    / (math.log(y_max) - math.log(y_min))
                    * 31
                ),
            ),
        )
    return max(0, min(31, math.floor((value - y_min) / (y_max - y_min) * 31)))


def expected_parametrized_text(
    parameter_name: str,
    metric: str,
    files: list[dict],
    log_y: bool = False,
) -> str:
    all_points = [point for item in files for point in item["points"]]
    y_min = min(mean - stddev for _, _, mean, stddev in all_points)
    y_max = max(mean + stddev for _, _, mean, stddev in all_points)
    lines = [
        "Parametrized (parameter: %s, metric: %s):" % (parameter_name, metric)
    ]
    for item in files:
        lines.append("  File: %s" % item["path"])
        for index, (command, parameter, mean, stddev) in enumerate(
            item["points"], start=1
        ):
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
            low_col = param_terminal_column(
                mean - stddev, y_min, y_max, log_y=log_y
            )
            high_col = param_terminal_column(
                mean + stddev, y_min, y_max, log_y=log_y
            )
            mean_col = param_terminal_column(mean, y_min, y_max, log_y=log_y)
            for column in range(min(low_col, high_col), max(low_col, high_col) + 1):
                chars[column] = "-"
            chars[mean_col] = "*"
            lines.append("      plot [%s]" % "".join(chars))
    return "\n".join(lines) + "\n"


def check_parametrized_svg_file(
    svg_path: Path,
    parameter_name: str,
    metric: str,
    files: list[dict],
    label: str,
    log_x: bool = False,
    log_y: bool = False,
) -> str:
    data = svg_path.read_bytes()
    assert data.endswith(b"\n"), label
    text = data.decode("utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8"?>'), label
    assert text.count("http") == 1, label
    for forbidden in (
        "<script",
        "xlink",
        "<image",
        "@import",
        "url(",
        "font-family",
        "<foreignObject",
    ):
        assert forbidden not in text, (label, forbidden)
    root = ET.fromstring(text)
    namespace = "{http://www.w3.org/2000/svg}"
    total_height = 50 + len(files) * 220 + 20
    assert root.tag == namespace + "svg", root.tag
    assert root.attrib["width"] == "800", root.attrib
    assert root.attrib["height"] == str(total_height), root.attrib
    assert root.attrib["viewBox"] == "0 0 800 %d" % total_height, root.attrib
    titles = root.findall(namespace + "title")
    assert len(titles) == 1, label
    title_text = titles[0].text or ""
    assert parameter_name in title_text and metric in title_text, (
        label,
        title_text,
    )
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

    def mapped_x(value: float) -> int:
        if not x_max > x_min:
            return 400
        if (
            log_x
            and value > 0
            and x_min > 0
            and x_max > 0
            and math.isfinite(value)
            and math.isfinite(x_min)
            and math.isfinite(x_max)
            and math.log(x_max) > math.log(x_min)
        ):
            offset = math.floor(
                (math.log(value) - math.log(x_min))
                / (math.log(x_max) - math.log(x_min))
                * 720
            )
            return 40 + max(0, min(720, offset))
        offset = math.floor((value - x_min) / (x_max - x_min) * 720)
        return 40 + max(0, min(720, offset))

    def mapped_y(value: float, baseline: int) -> int:
        if not y_max > y_min:
            return baseline - 50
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
            offset = math.floor(
                (math.log(value) - math.log(y_min))
                / (math.log(y_max) - math.log(y_min))
                * 100
            )
            return baseline - max(0, min(100, offset))
        offset = math.floor((value - y_min) / (y_max - y_min) * 100)
        return baseline - max(0, min(100, offset))

    for file_index, item in enumerate(files):
        top = 50 + file_index * 220
        baseline = top + 170
        panel = groups[file_index]
        panel_texts = [
            element.text or "" for element in panel.iter(namespace + "text")
        ]
        assert "File: %s" % item["path"] in panel_texts, (
            label,
            panel_texts,
        )
        assert "Parameter: %s Metric: %s" % (parameter_name, metric) in (
            panel_texts
        ), (label, panel_texts)
        subtitle = (
            "points=%d x_min=%s x_max=%s y_min=%s y_max=%s"
            % (
                len(item["points"]),
                _format_chart_float(x_min),
                _format_chart_float(x_max),
                _format_chart_float(y_min),
                _format_chart_float(y_max),
            )
        )
        assert subtitle in panel_texts, (label, subtitle, panel_texts)
        lines = panel.findall(namespace + "line")
        assert len(lines) == 1 + 3 * len(item["points"]), (
            label,
            len(lines),
        )
        axis = lines[0].attrib
        assert axis == {
            "x1": "40",
            "y1": str(baseline),
            "x2": "760",
            "y2": str(baseline),
            "stroke": "#333333",
            "stroke-width": "1",
        }, (label, axis)
        circles = panel.findall(namespace + "circle")
        assert len(circles) == len(item["points"]), (label, len(circles))
        for point_index, (command, parameter, mean, stddev) in enumerate(
            item["points"]
        ):
            x = mapped_x(parameter)
            y_low = mapped_y(mean - stddev, baseline)
            y_high = mapped_y(mean + stddev, baseline)
            y_mean = mapped_y(mean, baseline)
            cap_left = max(40, x - 5)
            cap_right = min(760, x + 5)
            assert 40 <= x <= 760, (label, x)
            base_line = 1 + 3 * point_index
            expected_lines = (
                {
                    "x1": str(x),
                    "y1": str(y_low),
                    "x2": str(x),
                    "y2": str(y_high),
                    "stroke": "#333333",
                    "stroke-width": "1",
                },
                {
                    "x1": str(cap_left),
                    "y1": str(y_low),
                    "x2": str(cap_right),
                    "y2": str(y_low),
                    "stroke": "#333333",
                    "stroke-width": "1",
                },
                {
                    "x1": str(cap_left),
                    "y1": str(y_high),
                    "x2": str(cap_right),
                    "y2": str(y_high),
                    "stroke": "#333333",
                    "stroke-width": "1",
                },
            )
            for offset, expected_attrs in enumerate(expected_lines):
                actual = lines[base_line + offset].attrib
                assert actual == expected_attrs, (
                    label,
                    point_index + 1,
                    offset,
                    actual,
                    expected_attrs,
                )
                assert 40 <= int(actual["x1"]) <= 760, (label, actual)
                assert 40 <= int(actual["x2"]) <= 760, (label, actual)
            circle = circles[point_index].attrib
            assert circle == {
                "cx": str(x),
                "cy": str(y_mean),
                "r": "3",
                "fill": "#4c72b0",
            }, (label, point_index + 1, circle)
            expected_label = (
                "parameter=%s mean=%s stddev=%s command=%s"
                % (
                    _format_chart_float(parameter),
                    _format_chart_float(mean),
                    _format_chart_float(stddev),
                    command,
                )
            )
            assert expected_label in panel_texts, (
                label,
                expected_label,
                panel_texts,
            )
    return text


def assert_close(actual: float, expected: float, label: str) -> None:
    tolerance = max(1.0e-12, 1.0e-9 * abs(expected))
    assert abs(actual - expected) <= tolerance, (
        "%s: actual %.17g expected %.17g" % (label, actual, expected)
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
        "measurements": [
            {metric: {"value": value, "unit": "second"}}
            for value in samples
        ],
    }


def make_param_document(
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


def check_section(
    section: dict,
    expected_file: str,
    expected_version: str,
    expected_metric: str,
    commands: list[str],
    metric_values: dict[str, list[float]],
    label: str,
    display_commands: list[str] | None = None,
) -> None:
    assert section["file"] == expected_file, section["file"]
    assert section["schema"] == 2, section["schema"]
    assert section["version"] == expected_version, section["version"]
    assert section["metric"] == expected_metric, section["metric"]
    assert len(section["commands"]) == len(commands)
    reference = metric_values[commands[0]]
    for index, command_text in enumerate(commands):
        command = section["commands"][index]
        assert command["index"] == index + 1
        display_text = (
            display_commands[index]
            if display_commands is not None
            else command_text
        )
        assert command["command"] == display_text, (
            command["command"],
            display_text,
        )
        fields = command["fields"]
        values = metric_values[command_text]
        summary = expected_summary(values)
        assert parse_int(fields, "Count") == summary["count"], label
        assert_close(parse_real(fields, "Mean"), summary["mean"],
                     "%s mean %d" % (label, index + 1))
        assert_close(parse_real(fields, "StdDev"), summary["stddev"],
                     "%s stddev %d" % (label, index + 1))
        assert_close(parse_real(fields, "Median"), summary["median"],
                     "%s median %d" % (label, index + 1))
        assert_close(parse_real(fields, "Min"), summary["min"],
                     "%s min %d" % (label, index + 1))
        assert_close(parse_real(fields, "Max"), summary["max"],
                     "%s max %d" % (label, index + 1))
        assert parse_int(fields, "Outliers") == summary["outliers"], label
        if summary["ci_lower"] is None:
            assert fields["Ci95Lower"] == "N/A", fields
            assert fields["Ci95Upper"] == "N/A", fields
        else:
            assert_close(parse_real(fields, "Ci95Lower"), summary["ci_lower"],
                         "%s ci lower %d" % (label, index + 1))
            assert_close(parse_real(fields, "Ci95Upper"), summary["ci_upper"],
                         "%s ci upper %d" % (label, index + 1))
        if index == 0:
            assert "WelchT" not in fields
            assert "WelchDf" not in fields
            assert "WelchP" not in fields
            assert "CohensD" not in fields
        else:
            welch = expected_welch(values, reference)
            d_value = expected_cohens_d(values, reference)
            if welch is None:
                assert fields["WelchT"] == "N/A", fields
                assert fields["WelchDf"] == "N/A", fields
                assert fields["WelchP"] == "N/A", fields
            else:
                assert_close(parse_real(fields, "WelchT"), welch["t"],
                             "%s welch t %d" % (label, index + 1))
                assert_close(parse_real(fields, "WelchDf"), welch["df"],
                             "%s welch df %d" % (label, index + 1))
                assert_close(parse_real(fields, "WelchP"), welch["p"],
                             "%s welch p %d" % (label, index + 1))
            if d_value is None:
                assert fields["CohensD"] == "N/A", fields
            else:
                assert_close(parse_real(fields, "CohensD"), d_value,
                             "%s cohens d %d" % (label, index + 1))


def check_no_percentiles(sections: list[dict], label: str) -> None:
    for section in sections:
        for command in section["commands"]:
            fields = command["fields"]
            assert not any(field in fields for field in PERCENTILE_FIELDS), (
                label,
                fields,
            )
            keys = list(fields.keys())
            assert keys[:len(SUMMARY_FIELD_ORDER)] == list(SUMMARY_FIELD_ORDER), (
                label,
                keys,
            )


def check_percentiles(
    command: dict, values: list[float], label: str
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
        assert_close(
            parse_real(fields, field),
            expected[field],
            "%s %s" % (label, field),
        )
    extra = keys[percentile_end:]
    if command["index"] == 1:
        assert extra == [], (label, keys)
    else:
        assert extra == list(WELCH_FIELD_ORDER), (label, keys)


def without_percentile_lines(text: str) -> str:
    return PERCENTILE_LINE_RE.sub("", text)


TIME_SUMMARY_LINE_RE = re.compile(
    r"(?m)^  (?:Mean|StdDev|Median|Min|Max|Ci95Lower|Ci95Upper|"
    r"P_05|P_25|P_75|P_95|IQR): [^\n]*\n"
)
TIME_FIELD_NUMBER_RE = re.compile(r"-?[0-9]\.[0-9]{16}E[+-][0-9]{3}")


def strip_time_summary_lines(text: str) -> str:
    return TIME_SUMMARY_LINE_RE.sub("", text)


def parse_time_field(fields: dict, key: str, suffix: str) -> float:
    assert key in fields, key
    value = fields[key]
    assert value.endswith(suffix), (key, value, suffix)
    number_text = value[: -len(suffix)]
    assert TIME_FIELD_NUMBER_RE.fullmatch(number_text), (key, value)
    number = float(number_text)
    assert math.isfinite(number), (key, value)
    return number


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
        assert_close(
            parse_time_field(fields, field, suffix),
            summary[summary_key] * scale,
            "%s %s" % (label, field),
        )
    if summary["ci_lower"] is None:
        assert fields["Ci95Lower"] == "N/A", (label, fields["Ci95Lower"])
        assert fields["Ci95Upper"] == "N/A", (label, fields["Ci95Upper"])
    else:
        assert_close(
            parse_time_field(fields, "Ci95Lower", suffix),
            summary["ci_lower"] * scale,
            "%s Ci95Lower" % label,
        )
        assert_close(
            parse_time_field(fields, "Ci95Upper", suffix),
            summary["ci_upper"] * scale,
            "%s Ci95Upper" % label,
        )
    if percentiles:
        expected = expected_percentiles(values)
        for field in PERCENTILE_FIELDS:
            assert_close(
                parse_time_field(fields, field, suffix),
                expected[field] * scale,
                "%s %s" % (label, field),
            )


def file_summary_part(text: str) -> str:
    for marker in (
        "\nComparison (metric: ",
        "\nParametrized (parameter: ",
    ):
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

    data = json.loads(
        text, parse_float=parse_float, parse_constant=reject_constant
    )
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
        assert_close(
            command["ci95_lower"], summary["ci_lower"], label + " ci95_lower"
        )
        assert_close(
            command["ci95_upper"], summary["ci_upper"], label + " ci95_upper"
        )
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
    assert file_obj["schema_version"] == 2 and isinstance(
        file_obj["schema_version"], int
    ), label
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
    legacy_binary = (
        resolve_binary(sys.argv[2]) if len(sys.argv) > 2 else None
    )

    hyperfine_doc, hyperfine_commands, hyperfine_values = hyperfine_fixture()
    hyperfine_display = [
        "command-%d" % (index + 1)
        for index in range(len(hyperfine_commands))
    ]
    hyperfart_doc, hyperfart_commands, hyperfart_values = hyperfart_fixture()

    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        hyperfine_path = root / "hyperfine.json"
        hyperfart_path = root / "hyperfart.json"
        hyperfine_path.write_text(
            json.dumps(hyperfine_doc, indent=2), encoding="utf-8"
        )
        hyperfart_path.write_text(
            json.dumps(hyperfart_doc, indent=2), encoding="utf-8"
        )

        progression_counts = [1, 4, 5, 9, 10]
        progression_commands = [
            "progress-%d" % count for count in progression_counts
        ]
        progression_values = {
            command: [float(((index * 3) % 7) + 1) for index in range(count)]
            for command, count in zip(progression_commands, progression_counts)
        }
        progression_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": command,
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in progression_values[command]
                    ],
                }
                for command in progression_commands
            ],
        }
        progression_path = root / "progression.json"
        progression_path.write_text(
            json.dumps(progression_doc, indent=2), encoding="utf-8"
        )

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
        whisker_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": command,
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in whisker_values[command]
                    ],
                }
                for command in whisker_commands
            ],
        }
        whisker_path = root / "whisker.json"
        whisker_path.write_text(
            json.dumps(whisker_doc, indent=2), encoding="utf-8"
        )
        shared_commands = ["shared-low", "shared-high"]
        shared_values = {
            "shared-low": [1.0, 2.0, 3.0, 4.0, 5.0],
            "shared-high": [10.0, 20.0, 30.0, 40.0, 100.0],
        }
        shared_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": command,
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in shared_values[command]
                    ],
                }
                for command in shared_commands
            ],
        }
        shared_path = root / "shared-whisker.json"
        shared_path.write_text(
            json.dumps(shared_doc, indent=2), encoding="utf-8"
        )

        version_run = run_plot(binary, ["--version"])
        assert version_run.returncode == 0, version_run.stderr
        assert version_run.stdout == "hyperfart-plot 0.1.0\n", version_run.stdout
        assert version_run.stderr == "", version_run.stderr

        help_run = run_plot(binary, ["--help"])
        assert help_run.returncode == 0, help_run.stderr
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
            "  --percentiles  print deterministic ASCII percentiles per command"
            in help_run.stdout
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
        assert (
            "  --log-count    scale histogram bars by log(count + 1)"
            in help_run.stdout
        )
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
            "multiple metrics in command-line order (default: primary_metric)"
            in help_run.stdout
        )
        assert help_run.stderr == "", help_run.stderr

        for args, label in (
            ([], "missing files"),
            (["--bogus", str(hyperfine_path)], "unknown option"),
            (["--metric"], "missing metric value"),
        ):
            error_run = run_plot(binary, args)
            assert error_run.returncode == 2, (label, error_run.returncode)
            assert error_run.stdout == "", (label, error_run.stdout)
            assert "error:" in error_run.stderr, (label, error_run.stderr)
        print("ok: help, version, and usage exit statuses")

        default_run = run_plot(binary, [str(hyperfine_path)])
        assert default_run.returncode == 0, default_run.stderr
        assert default_run.stderr == "", default_run.stderr
        sections = parse_output(default_run.stdout)
        assert len(sections) == 1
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
        repeat_run = run_plot(binary, [str(hyperfine_path)])
        assert repeat_run.returncode == 0, repeat_run.stderr
        assert repeat_run.stdout == default_run.stdout, "output is not deterministic"
        assert "start_time" not in default_run.stdout
        assert "platform" not in default_run.stdout
        assert "Histogram" not in default_run.stdout
        print("ok: hyperfine 2.0 default metric statistics, Welch, and N/A cases")

        explicit_run = run_plot(
            binary, ["--metric", "memory_peak_resident", str(hyperfine_path)]
        )
        assert explicit_run.returncode == 0, explicit_run.stderr
        explicit_sections = parse_output(explicit_run.stdout)
        assert len(explicit_sections) == 1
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
        equals_run = run_plot(
            binary, ["--metric=memory_peak_resident", str(hyperfine_path)]
        )
        assert equals_run.returncode == 0, equals_run.stderr
        assert equals_run.stdout == explicit_run.stdout
        print("ok: explicit --metric selection and equals form")

        hyperfart_run = run_plot(binary, [str(hyperfart_path)])
        assert hyperfart_run.returncode == 0, hyperfart_run.stderr
        hyperfart_sections = parse_output(hyperfart_run.stdout)
        assert len(hyperfart_sections) == 1
        check_section(
            hyperfart_sections[0],
            str(hyperfart_path),
            "hyperfart 0.1.0",
            "memory_peak_resident",
            hyperfart_commands,
            hyperfart_values["memory_peak_resident"],
            "hyperfart default metric",
        )
        hyperfart_time_run = run_plot(
            binary, ["--metric", "time_wall_clock", str(hyperfart_path)]
        )
        assert hyperfart_time_run.returncode == 0, hyperfart_time_run.stderr
        hyperfart_time_sections = parse_output(hyperfart_time_run.stdout)
        assert len(hyperfart_time_sections) == 1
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

        multi_run = run_plot(binary, [str(hyperfine_path), str(hyperfart_path)])
        assert multi_run.returncode == 0, multi_run.stderr
        multi_sections = parse_output(multi_run.stdout)
        assert len(multi_sections) == 2
        assert multi_sections[0]["file"] == str(hyperfine_path)
        assert multi_sections[1]["file"] == str(hyperfart_path)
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

        pct_help_run = run_plot(binary, ["--percentiles", "--help"])
        assert pct_help_run.returncode == 0, pct_help_run.stderr
        assert pct_help_run.stdout == help_run.stdout
        assert pct_help_run.stderr == ""

        pct_duplicate = run_plot(
            binary,
            ["--percentiles", "--percentiles", str(hyperfine_path)],
        )
        assert pct_duplicate.returncode == 2, pct_duplicate.returncode
        assert pct_duplicate.stdout == "", pct_duplicate.stdout
        assert pct_duplicate.stderr.startswith(
            "error: option '--percentiles' specified more than once\n"
            "Usage: hyperfart-plot "
        ), pct_duplicate.stderr
        pct_equals = run_plot(
            binary, ["--percentiles=1", str(hyperfine_path)]
        )
        assert pct_equals.returncode == 2, pct_equals.returncode
        assert pct_equals.stdout == "", pct_equals.stdout
        assert pct_equals.stderr.startswith(
            "error: unknown option '--percentiles=1'\n"
            "Usage: hyperfart-plot "
        ), pct_equals.stderr

        for pct_default_sections, pct_label in (
            (sections, "default sections"),
            (explicit_sections, "explicit metric sections"),
            (hyperfart_sections, "hyperfart sections"),
            (multi_sections, "multi default sections"),
        ):
            check_no_percentiles(pct_default_sections, pct_label)

        pct_single = run_plot(
            binary, ["--percentiles", str(hyperfine_path)]
        )
        assert pct_single.returncode == 0, pct_single.stderr
        assert pct_single.stderr == "", pct_single.stderr
        pct_single_sections = parse_output(pct_single.stdout)
        assert len(pct_single_sections) == 1
        for index, command_text in enumerate(hyperfine_commands):
            check_percentiles(
                pct_single_sections[0]["commands"][index],
                hyperfine_values["time_wall_clock"][command_text],
                "percentiles hyperfine %d" % (index + 1),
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
        assert without_percentile_lines(pct_single.stdout) == (
            default_run.stdout
        )
        pct_single_repeat = run_plot(
            binary, ["--percentiles", str(hyperfine_path)]
        )
        assert pct_single_repeat.returncode == 0, pct_single_repeat.stderr
        assert pct_single_repeat.stdout == pct_single.stdout

        pct_multi = run_plot(
            binary,
            [
                "--percentiles",
                str(hyperfine_path),
                str(hyperfart_path),
            ],
        )
        assert pct_multi.returncode == 0, pct_multi.stderr
        assert pct_multi.stderr == "", pct_multi.stderr
        pct_multi_sections = parse_output(pct_multi.stdout)
        assert len(pct_multi_sections) == 2
        for index, command_text in enumerate(hyperfine_commands):
            check_percentiles(
                pct_multi_sections[0]["commands"][index],
                hyperfine_values["time_wall_clock"][command_text],
                "percentiles multi hyperfine %d" % (index + 1),
            )
        for index, command_text in enumerate(hyperfart_commands):
            check_percentiles(
                pct_multi_sections[1]["commands"][index],
                hyperfart_values["memory_peak_resident"][command_text],
                "percentiles multi hyperfart %d" % (index + 1),
            )
        assert without_percentile_lines(pct_multi.stdout) == (
            multi_run.stdout
        )
        pct_order = [
            pct_multi.stdout.index("  Outliers: "),
            pct_multi.stdout.index("  P_05: "),
            pct_multi.stdout.index("  P_25: "),
            pct_multi.stdout.index("  P_75: "),
            pct_multi.stdout.index("  P_95: "),
            pct_multi.stdout.index("  IQR: "),
            pct_multi.stdout.index("  WelchT: "),
        ]
        assert pct_order == sorted(pct_order), pct_order
        pct_multi_repeat = run_plot(
            binary,
            [
                "--percentiles",
                str(hyperfine_path),
                str(hyperfart_path),
            ],
        )
        assert pct_multi_repeat.returncode == 0, pct_multi_repeat.stderr
        assert pct_multi_repeat.stdout == pct_multi.stdout

        pct_metric = run_plot(
            binary,
            [
                "--percentiles",
                "--metric",
                "memory_peak_resident",
                str(hyperfine_path),
            ],
        )
        assert pct_metric.returncode == 0, pct_metric.stderr
        pct_metric_sections = parse_output(pct_metric.stdout)
        assert len(pct_metric_sections) == 1
        for index, command_text in enumerate(hyperfine_commands):
            check_percentiles(
                pct_metric_sections[0]["commands"][index],
                hyperfine_values["memory_peak_resident"][command_text],
                "percentiles metric %d" % (index + 1),
            )
        assert without_percentile_lines(pct_metric.stdout) == (
            explicit_run.stdout
        )

        pct_whisker = run_plot(
            binary, ["--percentiles", str(whisker_path)]
        )
        assert pct_whisker.returncode == 0, pct_whisker.stderr
        pct_whisker_sections = parse_output(pct_whisker.stdout)
        assert len(pct_whisker_sections) == 1
        for index, command_text in enumerate(whisker_commands):
            check_percentiles(
                pct_whisker_sections[0]["commands"][index],
                whisker_values[command_text],
                "percentiles whisker %d" % (index + 1),
            )
        pct_five = pct_whisker_sections[0]["commands"][0]["fields"]
        assert_close(parse_real(pct_five, "P_05"), 1.2, "fixed five p05")
        assert_close(parse_real(pct_five, "P_25"), 2.0, "fixed five p25")
        assert_close(parse_real(pct_five, "P_75"), 4.0, "fixed five p75")
        assert_close(parse_real(pct_five, "P_95"), 4.8, "fixed five p95")
        assert_close(parse_real(pct_five, "IQR"), 2.0, "fixed five iqr")
        pct_two = pct_whisker_sections[0]["commands"][2]["fields"]
        assert_close(parse_real(pct_two, "P_05"), 1.05, "fixed two p05")
        assert_close(parse_real(pct_two, "P_25"), 1.25, "fixed two p25")
        assert_close(parse_real(pct_two, "P_75"), 1.75, "fixed two p75")
        assert_close(parse_real(pct_two, "P_95"), 1.95, "fixed two p95")
        assert_close(parse_real(pct_two, "IQR"), 0.5, "fixed two iqr")
        pct_single_value = pct_whisker_sections[0]["commands"][4]["fields"]
        for pct_field in PERCENTILE_FIELDS[:-1]:
            assert_close(
                parse_real(pct_single_value, pct_field),
                7.0,
                "fixed single %s" % pct_field,
            )
        assert_close(
            parse_real(pct_single_value, "IQR"),
            0.0,
            "fixed single iqr",
        )

        pct_chart_args = [
            "--histogram",
            "--progression",
            "--whisker",
            "--bins",
            "3",
            str(hyperfine_path),
        ]
        pct_chart_plain = run_plot(binary, pct_chart_args)
        assert pct_chart_plain.returncode == 0, pct_chart_plain.stderr
        pct_chart_with = run_plot(
            binary, ["--percentiles", *pct_chart_args]
        )
        assert pct_chart_with.returncode == 0, pct_chart_with.stderr
        assert pct_chart_with.stderr == "", pct_chart_with.stderr
        assert without_percentile_lines(pct_chart_with.stdout) == (
            pct_chart_plain.stdout
        )
        pct_chart_sections = parse_output(pct_chart_with.stdout)
        for index, command_text in enumerate(hyperfine_commands):
            check_percentiles(
                pct_chart_sections[0]["commands"][index],
                hyperfine_values["time_wall_clock"][command_text],
                "percentiles charts %d" % (index + 1),
            )

        pct_comp_commands = ["pct-one", "pct-two"]
        pct_comp_values = {
            "pct-one": ([1.0, 2.0, 3.0], [2.0, 4.0, 6.0]),
            "pct-two": ([10.0, 20.0, 30.0], [20.0, 40.0, 60.0]),
        }
        pct_comp_paths = [root / "pct-c1.json", root / "pct-c2.json"]
        for pct_file_index, pct_path in enumerate(pct_comp_paths):
            pct_results = []
            for pct_command in pct_comp_commands:
                pct_samples = pct_comp_values[pct_command][pct_file_index]
                pct_results.append(
                    {
                        "command": pct_command,
                        "measurements": [
                            {
                                "time_wall_clock": {
                                    "value": value,
                                    "unit": "second",
                                }
                            }
                            for value in pct_samples
                        ],
                    }
                )
            pct_doc = {
                "schema_version": 2,
                "metadata": {"hyperfine_version": "2.0.0"},
                "primary_metric": "time_wall_clock",
                "results": pct_results,
            }
            pct_path.write_text(json.dumps(pct_doc), encoding="utf-8")
        pct_comp_args = [
            "--comparison",
            str(pct_comp_paths[0]),
            str(pct_comp_paths[1]),
        ]
        pct_comp_plain = run_plot(binary, pct_comp_args)
        assert pct_comp_plain.returncode == 0, pct_comp_plain.stderr
        pct_comp_with = run_plot(
            binary, ["--percentiles", *pct_comp_args]
        )
        assert pct_comp_with.returncode == 0, pct_comp_with.stderr
        assert pct_comp_with.stderr == "", pct_comp_with.stderr
        assert without_percentile_lines(pct_comp_with.stdout) == (
            pct_comp_plain.stdout
        )
        pct_comp_file_part, _, _ = split_comparison_output(
            pct_comp_with.stdout
        )
        pct_comp_sections = parse_output(pct_comp_file_part)
        assert len(pct_comp_sections) == 2
        for pct_file_index, pct_section in enumerate(pct_comp_sections):
            for pct_command_index, pct_command in enumerate(pct_comp_commands):
                check_percentiles(
                    pct_section["commands"][pct_command_index],
                    pct_comp_values[pct_command][pct_file_index],
                    "percentiles comparison %d %d"
                    % (pct_file_index + 1, pct_command_index + 1),
                )

        pct_param_path = root / "pct-param.json"
        pct_param_doc = make_param_document(
            [
                make_param_result(
                    "pct-param-one", [1.0, 2.0, 3.0], "p", "1"
                ),
                make_param_result(
                    "pct-param-two", [10.0, 20.0, 30.0], "p", "2"
                ),
            ]
        )
        pct_param_path.write_text(
            json.dumps(pct_param_doc), encoding="utf-8"
        )
        pct_param_args = ["--parametrized", str(pct_param_path)]
        pct_param_plain = run_plot(binary, pct_param_args)
        assert pct_param_plain.returncode == 0, pct_param_plain.stderr
        pct_param_with = run_plot(
            binary, ["--percentiles", *pct_param_args]
        )
        assert pct_param_with.returncode == 0, pct_param_with.stderr
        assert pct_param_with.stderr == "", pct_param_with.stderr
        assert without_percentile_lines(pct_param_with.stdout) == (
            pct_param_plain.stdout
        )
        pct_param_file_part, _ = split_parametrized_output(
            pct_param_with.stdout
        )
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
        pct_svg_plain_run = run_plot(
            binary, ["--svg", str(pct_svg_plain), str(hyperfine_path)]
        )
        assert pct_svg_plain_run.returncode == 0, pct_svg_plain_run.stderr
        pct_svg_with_run = run_plot(
            binary,
            [
                "--percentiles",
                "--svg",
                str(pct_svg_with),
                str(hyperfine_path),
            ],
        )
        assert pct_svg_with_run.returncode == 0, pct_svg_with_run.stderr
        assert pct_svg_with_run.stderr == "", pct_svg_with_run.stderr
        assert pct_svg_with.read_bytes() == pct_svg_plain.read_bytes()
        assert without_percentile_lines(pct_svg_with_run.stdout) == (
            pct_svg_plain_run.stdout
        )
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
        pct_html_plain_run = run_plot(
            binary, ["--html", str(pct_html_plain), str(hyperfine_path)]
        )
        assert pct_html_plain_run.returncode == 0, pct_html_plain_run.stderr
        pct_html_with_run = run_plot(
            binary,
            [
                "--percentiles",
                "--html",
                str(pct_html_with),
                str(hyperfine_path),
            ],
        )
        assert pct_html_with_run.returncode == 0, pct_html_with_run.stderr
        assert pct_html_with_run.stderr == "", pct_html_with_run.stderr
        assert pct_html_with.read_bytes() == pct_html_plain.read_bytes()
        assert without_percentile_lines(pct_html_with_run.stdout) == (
            pct_html_plain_run.stdout
        )
        check_html_file(
            pct_html_with,
            pct_svg_with,
            "hyperfart-plot histogram: time_wall_clock",
            "percentiles histogram html",
        )

        pct_comp_svg_plain = root / "pct-comparison-plain.svg"
        pct_comp_svg_with = root / "pct-comparison-with.svg"
        pct_comp_svg_inputs = [
            str(pct_comp_paths[0]),
            str(pct_comp_paths[1]),
        ]
        pct_comp_svg_plain_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(pct_comp_svg_plain),
                *pct_comp_svg_inputs,
            ],
        )
        assert pct_comp_svg_plain_run.returncode == 0, (
            pct_comp_svg_plain_run.stderr
        )
        pct_comp_svg_with_run = run_plot(
            binary,
            [
                "--percentiles",
                "--comparison",
                "--svg",
                str(pct_comp_svg_with),
                *pct_comp_svg_inputs,
            ],
        )
        assert pct_comp_svg_with_run.returncode == 0, (
            pct_comp_svg_with_run.stderr
        )
        assert pct_comp_svg_with_run.stderr == "", (
            pct_comp_svg_with_run.stderr
        )
        assert pct_comp_svg_with.read_bytes() == (
            pct_comp_svg_plain.read_bytes()
        )
        assert without_percentile_lines(pct_comp_svg_with_run.stdout) == (
            pct_comp_svg_plain_run.stdout
        )
        pct_comp_svg_file_part, _, _ = split_comparison_output(
            pct_comp_svg_with_run.stdout
        )
        pct_comp_svg_sections = parse_output(pct_comp_svg_file_part)
        assert len(pct_comp_svg_sections) == 2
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
        pct_comp_html_plain_run = run_plot(
            binary,
            [
                "--comparison",
                "--html",
                str(pct_comp_html_plain),
                *pct_comp_svg_inputs,
            ],
        )
        assert pct_comp_html_plain_run.returncode == 0, (
            pct_comp_html_plain_run.stderr
        )
        pct_comp_html_with_run = run_plot(
            binary,
            [
                "--percentiles",
                "--comparison",
                "--html",
                str(pct_comp_html_with),
                *pct_comp_svg_inputs,
            ],
        )
        assert pct_comp_html_with_run.returncode == 0, (
            pct_comp_html_with_run.stderr
        )
        assert pct_comp_html_with_run.stderr == "", (
            pct_comp_html_with_run.stderr
        )
        assert pct_comp_html_with.read_bytes() == (
            pct_comp_html_plain.read_bytes()
        )
        assert without_percentile_lines(pct_comp_html_with_run.stdout) == (
            pct_comp_html_plain_run.stdout
        )
        check_html_file(
            pct_comp_html_with,
            pct_comp_svg_with,
            "hyperfart-plot comparison: time_wall_clock",
            "percentiles comparison html",
        )
        print(
            "ok: deterministic percentiles, ordering, and chart invariance"
        )

        histogram_run = run_plot(binary, ["--histogram", str(hyperfine_path)])
        assert histogram_run.returncode == 0, histogram_run.stderr
        assert histogram_run.stderr == "", histogram_run.stderr
        histogram_sections = parse_output(histogram_run.stdout)
        assert len(histogram_sections) == 1
        for index, command_text in enumerate(hyperfine_commands):
            check_histogram(
                histogram_sections[0]["commands"][index],
                hyperfine_values["time_wall_clock"][command_text],
                10,
                "hyperfine histogram %d" % (index + 1),
            )
        repeat_histogram = run_plot(
            binary, ["--histogram", str(hyperfine_path)]
        )
        assert repeat_histogram.returncode == 0, repeat_histogram.stderr
        assert repeat_histogram.stdout == histogram_run.stdout
        bins3_run = run_plot(
            binary, ["--histogram", "--bins", "3", str(hyperfine_path)]
        )
        assert bins3_run.returncode == 0, bins3_run.stderr
        bins3_sections = parse_output(bins3_run.stdout)
        for index, command_text in enumerate(hyperfine_commands):
            check_histogram(
                bins3_sections[0]["commands"][index],
                hyperfine_values["time_wall_clock"][command_text],
                3,
                "hyperfine bins=3 histogram %d" % (index + 1),
            )
        bins_equals_run = run_plot(
            binary, ["--histogram", "--bins=1", str(hyperfine_path)]
        )
        assert bins_equals_run.returncode == 0, bins_equals_run.stderr
        bins_equals_sections = parse_output(bins_equals_run.stdout)
        for index, command_text in enumerate(hyperfine_commands):
            check_histogram(
                bins_equals_sections[0]["commands"][index],
                hyperfine_values["time_wall_clock"][command_text],
                1,
                "hyperfine bins=1 histogram %d" % (index + 1),
            )
        multi_histogram_run = run_plot(
            binary,
            ["--histogram", str(hyperfine_path), str(hyperfart_path)],
        )
        assert multi_histogram_run.returncode == 0, multi_histogram_run.stderr
        multi_histogram_sections = parse_output(multi_histogram_run.stdout)
        assert len(multi_histogram_sections) == 2
        for index, command_text in enumerate(hyperfart_commands):
            check_histogram(
                multi_histogram_sections[1]["commands"][index],
                hyperfart_values["memory_peak_resident"][command_text],
                10,
                "hyperfart histogram %d" % (index + 1),
            )
        print("ok: deterministic ASCII terminal histograms and --bins")

        progression_run = run_plot(
            binary, ["--progression", str(hyperfine_path)]
        )
        assert progression_run.returncode == 0, progression_run.stderr
        assert progression_run.stderr == "", progression_run.stderr
        progression_sections = parse_output(progression_run.stdout)
        assert len(progression_sections) == 1
        for index, command_text in enumerate(hyperfine_commands):
            values = hyperfine_values["time_wall_clock"][command_text]
            check_progression(
                progression_sections[0]["commands"][index],
                values,
                default_moving_average_width(len(values)),
                "hyperfine progression %d" % (index + 1),
            )
        repeat_progression = run_plot(
            binary, ["--progression", str(hyperfine_path)]
        )
        assert repeat_progression.returncode == 0, repeat_progression.stderr
        assert repeat_progression.stdout == progression_run.stdout
        env_progression = subprocess.run(
            [
                "env",
                "-i",
                "PATH=/nonexistent",
                str(binary),
                "--progression",
                str(hyperfine_path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert env_progression.returncode == 0, env_progression.stderr
        assert env_progression.stdout == progression_run.stdout
        assert env_progression.stderr == "", env_progression.stderr
        multi_progression = run_plot(
            binary,
            ["--progression", str(hyperfine_path), str(hyperfart_path)],
        )
        assert multi_progression.returncode == 0, multi_progression.stderr
        multi_progression_sections = parse_output(multi_progression.stdout)
        assert len(multi_progression_sections) == 2
        for index, command_text in enumerate(hyperfart_commands):
            values = hyperfart_values["memory_peak_resident"][command_text]
            check_progression(
                multi_progression_sections[1]["commands"][index],
                values,
                default_moving_average_width(len(values)),
                "hyperfart progression %d" % (index + 1),
            )
        print("ok: deterministic ASCII progression charts, multiple files, env -i")

        default_width_run = run_plot(
            binary, ["--progression", str(progression_path)]
        )
        assert default_width_run.returncode == 0, default_width_run.stderr
        default_width_sections = parse_output(default_width_run.stdout)
        expected_default_widths = [
            default_moving_average_width(count)
            for count in progression_counts
        ]
        assert expected_default_widths == [1, 1, 1, 1, 2], expected_default_widths
        for index, command_text in enumerate(progression_commands):
            check_progression(
                default_width_sections[0]["commands"][index],
                progression_values[command_text],
                expected_default_widths[index],
                "default progression width %d" % (index + 1),
            )
        width_run = run_plot(
            binary,
            ["--progression", "--moving-average-width", "3",
             str(progression_path)],
        )
        assert width_run.returncode == 0, width_run.stderr
        width_sections = parse_output(width_run.stdout)
        for index, command_text in enumerate(progression_commands):
            check_progression(
                width_sections[0]["commands"][index],
                progression_values[command_text],
                3,
                "width 3 progression %d" % (index + 1),
            )
        width_equals_run = run_plot(
            binary,
            ["--progression", "--moving-average-width=1",
             str(progression_path)],
        )
        assert width_equals_run.returncode == 0, width_equals_run.stderr
        width_equals_sections = parse_output(width_equals_run.stdout)
        for index, command_text in enumerate(progression_commands):
            check_progression(
                width_equals_sections[0]["commands"][index],
                progression_values[command_text],
                1,
                "width=1 progression %d" % (index + 1),
            )
        no_average_run = run_plot(
            binary, ["--progression", "--no-moving-average",
                     str(progression_path)]
        )
        assert no_average_run.returncode == 0, no_average_run.stderr
        no_average_sections = parse_output(no_average_run.stdout)
        for index, command_text in enumerate(progression_commands):
            check_progression(
                no_average_sections[0]["commands"][index],
                progression_values[command_text],
                None,
                "no moving average progression %d" % (index + 1),
            )
        override_run = run_plot(
            binary,
            ["--progression", "--no-moving-average",
             "--moving-average-width", "10000", str(progression_path)],
        )
        assert override_run.returncode == 0, override_run.stderr
        override_sections = parse_output(override_run.stdout)
        for index, command_text in enumerate(progression_commands):
            check_progression(
                override_sections[0]["commands"][index],
                progression_values[command_text],
                None,
                "no moving average overrides width %d" % (index + 1),
            )
        print("ok: moving-average defaults, widths, and --no-moving-average")

        short_long_terminal = run_plot(
            binary,
            ["--progression", "--moving-average-width", "3",
             str(progression_path)],
        )
        assert short_long_terminal.returncode == 0, (
            short_long_terminal.stderr
        )
        assert short_long_terminal.stdout == width_run.stdout
        short_forms = (
            (["-w", "3"], "separate"),
            (["-w3"], "attached"),
            (["-w=3"], "equals"),
        )
        for short_args, label in short_forms:
            short_terminal = run_plot(
                binary,
                ["--progression", *short_args, str(progression_path)],
            )
            assert short_terminal.returncode == 0, (
                label,
                short_terminal.stderr,
            )
            assert short_terminal.stderr == "", (label, short_terminal.stderr)
            assert short_terminal.stdout == short_long_terminal.stdout, label
            short_repeat = run_plot(
                binary,
                ["--progression", *short_args, str(progression_path)],
            )
            assert short_repeat.returncode == 0, (label, short_repeat.stderr)
            assert short_repeat.stdout == short_terminal.stdout, label
            short_sections = parse_output(short_terminal.stdout)
            for index, command_text in enumerate(progression_commands):
                check_progression(
                    short_sections[0]["commands"][index],
                    progression_values[command_text],
                    3,
                    "%s -w width 3 progression %d" % (label, index + 1),
                )

        short_long_svg = root / "short-long-width3.svg"
        short_long_html = root / "short-long-width3.html"
        short_long_svg_run = run_plot(
            binary,
            ["--progression", "--moving-average-width", "3", "--svg",
             str(short_long_svg), str(progression_path)],
        )
        assert short_long_svg_run.returncode == 0, short_long_svg_run.stderr
        short_long_html_run = run_plot(
            binary,
            ["--progression", "--moving-average-width", "3", "--html",
             str(short_long_html), str(progression_path)],
        )
        assert short_long_html_run.returncode == 0, short_long_html_run.stderr
        for short_args, label in short_forms:
            short_svg = root / ("short-%s-width3.svg" % label)
            short_svg_run = run_plot(
                binary,
                ["--progression", *short_args, "--svg", str(short_svg),
                 str(progression_path)],
            )
            assert short_svg_run.returncode == 0, (label, short_svg_run.stderr)
            assert short_svg_run.stderr == "", (label, short_svg_run.stderr)
            assert short_svg_run.stdout == short_long_svg_run.stdout, label
            assert short_svg.read_bytes() == short_long_svg.read_bytes(), label
            short_svg_repeat = root / ("short-%s-width3-repeat.svg" % label)
            short_svg_repeat_run = run_plot(
                binary,
                ["--progression", *short_args, "--svg",
                 str(short_svg_repeat), str(progression_path)],
            )
            assert short_svg_repeat_run.returncode == 0, (
                label,
                short_svg_repeat_run.stderr,
            )
            assert short_svg_repeat.read_bytes() == short_svg.read_bytes(), label
            short_html = root / ("short-%s-width3.html" % label)
            short_html_run = run_plot(
                binary,
                ["--progression", *short_args, "--html", str(short_html),
                 str(progression_path)],
            )
            assert short_html_run.returncode == 0, (
                label,
                short_html_run.stderr,
            )
            assert short_html_run.stderr == "", (label, short_html_run.stderr)
            assert short_html_run.stdout == short_long_html_run.stdout, label
            assert short_html.read_bytes() == short_long_html.read_bytes(), label
            short_html_repeat = root / (
                "short-%s-width3-repeat.html" % label
            )
            short_html_repeat_run = run_plot(
                binary,
                ["--progression", *short_args, "--html",
                 str(short_html_repeat), str(progression_path)],
            )
            assert short_html_repeat_run.returncode == 0, (
                label,
                short_html_repeat_run.stderr,
            )
            assert short_html_repeat.read_bytes() == short_html.read_bytes(), label
        print("ok: -w short forms match --moving-average-width terminal, SVG, and HTML")

        no_average_long = run_plot(
            binary,
            ["--progression", "--no-moving-average",
             "--moving-average-width", "3", str(progression_path)],
        )
        assert no_average_long.returncode == 0, no_average_long.stderr
        for short_args, label in short_forms:
            no_average_short = run_plot(
                binary,
                ["--progression", "--no-moving-average", *short_args,
                 str(progression_path)],
            )
            assert no_average_short.returncode == 0, (
                label,
                no_average_short.stderr,
            )
            assert no_average_short.stdout == no_average_long.stdout, label
            no_average_sections = parse_output(no_average_short.stdout)
            for index, command_text in enumerate(progression_commands):
                check_progression(
                    no_average_sections[0]["commands"][index],
                    progression_values[command_text],
                    None,
                    "%s no-average width 3 progression %d"
                    % (label, index + 1),
                )
        print("ok: -w validates width and suppresses curve with --no-moving-average")

        default_short_terminal = run_plot(
            binary, ["--progression", "progression.json"], cwd=root
        )
        assert default_short_terminal.returncode == 0, (
            default_short_terminal.stderr
        )
        assert default_short_terminal.stderr == "", (
            default_short_terminal.stderr
        )
        default_short_bytes = default_short_terminal.stdout.encode("utf-8")
        assert len(default_short_bytes) == 4701, len(default_short_bytes)
        assert hashlib.sha256(default_short_bytes).hexdigest() == (
            "c6571abf62f3e6da3e7f836bffc864bd27ebadc69e7a6d0dc99e86ea0ec07a8b"
        )
        default_short_svg = root / "inc5-default-progression.svg"
        default_short_svg_run = run_plot(
            binary,
            ["--progression", "--svg", str(default_short_svg),
             str(progression_path)],
        )
        assert default_short_svg_run.returncode == 0, (
            default_short_svg_run.stderr
        )
        default_short_svg_bytes = default_short_svg.read_bytes()
        assert len(default_short_svg_bytes) == 4133, len(default_short_svg_bytes)
        assert hashlib.sha256(default_short_svg_bytes).hexdigest() == (
            "230ca16e83c3ef738409b2b17f9fb916def3fafd6737b0d8fd5a92aada2780c9"
        )
        default_short_html = root / "inc5-default-progression.html"
        default_short_html_run = run_plot(
            binary,
            ["--progression", "--html", str(default_short_html),
             str(progression_path)],
        )
        assert default_short_html_run.returncode == 0, (
            default_short_html_run.stderr
        )
        default_short_html_bytes = default_short_html.read_bytes()
        assert len(default_short_html_bytes) == 4247, (
            len(default_short_html_bytes)
        )
        assert hashlib.sha256(default_short_html_bytes).hexdigest() == (
            "6ec0925dca634073c99ff599ea37270cb21b15f17023de5d2bf7c7c399451080"
        )
        print("ok: default progression terminal, SVG, and HTML bytes match pre-change output")

        short_error_cases = (
            (["-w", "3", str(progression_path)],
             "-w without progression"),
            (["--whisker", "-w", "3", str(hyperfine_path)],
             "-w with whisker without progression"),
            (["--histogram", "-w3", str(hyperfine_path)],
             "-w attached with histogram without progression"),
            (["--progression", "-w"], "-w missing value"),
            (["--progression", "-w=", str(progression_path)],
             "-w empty equals value"),
            (["--progression", "-w", "abc", str(progression_path)],
             "-w non-integer"),
            (["--progression", "-w3x", str(progression_path)],
             "-w attached non-integer"),
            (["--progression", "-w", "-1", str(progression_path)],
             "-w negative"),
            (["--progression", "-w=0", str(progression_path)],
             "-w equals zero"),
            (["--progression", "-w", "10001", str(progression_path)],
             "-w over 10000"),
            (["--progression", "-w3", "-w4", str(progression_path)],
             "-w duplicate"),
            (["--progression", "-w", "3", "--moving-average-width", "4",
              str(progression_path)], "-w mixed duplicate long"),
            (["--progression", "--moving-average-width", "3", "-w=4",
              str(progression_path)], "long mixed duplicate -w"),
            (["--progression", "--no-moving-average", "-w", "0",
              str(progression_path)],
             "no-moving-average -w still validates width"),
        )
        for args, label in short_error_cases:
            short_error = run_plot(binary, args)
            assert short_error.returncode == 2, (
                label,
                short_error.returncode,
                short_error.stderr,
            )
            assert short_error.stdout == "", (label, short_error.stdout)
            assert short_error.stderr.startswith("error:"), (
                label,
                short_error.stderr,
            )
            assert "Usage:" in short_error.stderr, (label, short_error.stderr)
        print("ok: -w validation and progression requirement errors exit 2")

        whisker_run = run_plot(binary, ["--whisker", str(whisker_path)])
        assert whisker_run.returncode == 0, whisker_run.stderr
        assert whisker_run.stderr == "", whisker_run.stderr
        whisker_sections = parse_output(whisker_run.stdout)
        assert len(whisker_sections) == 1
        for index, command_text in enumerate(whisker_commands):
            command = whisker_sections[0]["commands"][index]
            assert "histogram" not in command, command_text
            assert "progression" not in command, command_text
            check_whisker(
                command,
                whisker_values[command_text],
                "whisker fixture %d" % (index + 1),
            )
        repeat_whisker = run_plot(binary, ["--whisker", str(whisker_path)])
        assert repeat_whisker.returncode == 0, repeat_whisker.stderr
        assert repeat_whisker.stdout == whisker_run.stdout
        env_whisker = subprocess.run(
            [
                "env",
                "-i",
                "PATH=/nonexistent",
                str(binary),
                "--whisker",
                str(whisker_path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert env_whisker.returncode == 0, env_whisker.stderr
        assert env_whisker.stdout == whisker_run.stdout
        assert env_whisker.stderr == "", env_whisker.stderr
        multi_whisker = run_plot(
            binary,
            ["--whisker", str(hyperfine_path), str(hyperfart_path)],
        )
        assert multi_whisker.returncode == 0, multi_whisker.stderr
        multi_whisker_sections = parse_output(multi_whisker.stdout)
        assert len(multi_whisker_sections) == 2
        for index, command_text in enumerate(hyperfine_commands):
            check_whisker(
                multi_whisker_sections[0]["commands"][index],
                hyperfine_values["time_wall_clock"][command_text],
                "multi-file hyperfine whisker %d" % (index + 1),
            )
        for index, command_text in enumerate(hyperfart_commands):
            check_whisker(
                multi_whisker_sections[1]["commands"][index],
                hyperfart_values["memory_peak_resident"][command_text],
                "multi-file hyperfart whisker %d" % (index + 1),
            )
        print("ok: deterministic ASCII whisker charts, fixtures, fliers, "
              "multiple files, env -i")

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
        sorted_whisker_run = run_plot(
            binary,
            ["--whisker", "--sort-by", "median", str(whisker_path)],
        )
        assert sorted_whisker_run.returncode == 0, sorted_whisker_run.stderr
        assert sorted_whisker_run.stderr == "", sorted_whisker_run.stderr
        sorted_sections = parse_output(sorted_whisker_run.stdout)
        assert len(sorted_sections) == 1, len(sorted_sections)
        sorted_section = sorted_sections[0]
        assert [command["command"] for command in sorted_section["commands"]] == (
            whisker_commands
        )
        for index, command_text in enumerate(whisker_commands):
            command = sorted_section["commands"][index]
            assert command["index"] == index + 1, command["index"]
            check_whisker(
                command,
                whisker_values[command_text],
                "sorted whisker fixture %d" % (index + 1),
            )
        summary_lines = re.findall(
            r"(?m)^Command (\d+): (.*)$", sorted_whisker_run.stdout
        )
        assert summary_lines == [
            (str(index + 1), command_text)
            for index, command_text in enumerate(whisker_commands)
        ], summary_lines
        sorted_whisker_headers = re.findall(
            r"(?m)^  Whisker for Command (\d+) \(samples=(\d+)\):$",
            sorted_whisker_run.stdout,
        )
        assert [int(index) for index, _ in sorted_whisker_headers] == (
            sorted_whisker_indices
        ), sorted_whisker_headers
        assert [int(samples) for _, samples in sorted_whisker_headers] == [
            len(whisker_values[whisker_commands[index - 1]])
            for index in sorted_whisker_indices
        ], sorted_whisker_headers
        assert sorted_whisker_run.stdout.rfind("\nCommand ") < (
            sorted_whisker_run.stdout.find("  Whisker for Command ")
        )
        equals_whisker_run = run_plot(
            binary,
            ["--whisker", "--sort-by=median", str(whisker_path)],
        )
        assert equals_whisker_run.returncode == 0, equals_whisker_run.stderr
        assert equals_whisker_run.stderr == "", equals_whisker_run.stderr
        assert equals_whisker_run.stdout == sorted_whisker_run.stdout
        repeat_sorted_whisker = run_plot(
            binary,
            ["--whisker", "--sort-by", "median", str(whisker_path)],
        )
        assert repeat_sorted_whisker.returncode == 0, (
            repeat_sorted_whisker.stderr
        )
        assert repeat_sorted_whisker.stdout == sorted_whisker_run.stdout

        sorted_whisker_svg = root / "sorted-whisker.svg"
        sorted_svg_run = run_plot(
            binary,
            ["--whisker", "--sort-by", "median", "--svg",
             str(sorted_whisker_svg), str(whisker_path)],
        )
        assert sorted_svg_run.returncode == 0, sorted_svg_run.stderr
        assert sorted_svg_run.stderr == "", sorted_svg_run.stderr
        assert sorted_svg_run.stdout == sorted_whisker_run.stdout
        check_whisker_svg(
            sorted_whisker_svg,
            "time_wall_clock",
            sorted_whisker_commands,
            whisker_values,
            "sorted whisker svg",
        )
        sorted_whisker_svg_equals = root / "sorted-whisker-equals.svg"
        sorted_svg_equals_run = run_plot(
            binary,
            ["--whisker", "--sort-by=median", "--svg",
             str(sorted_whisker_svg_equals), str(whisker_path)],
        )
        assert sorted_svg_equals_run.returncode == 0, (
            sorted_svg_equals_run.stderr
        )
        assert sorted_svg_equals_run.stderr == "", sorted_svg_equals_run.stderr
        assert sorted_svg_equals_run.stdout == sorted_svg_run.stdout
        assert (
            sorted_whisker_svg_equals.read_bytes()
            == sorted_whisker_svg.read_bytes()
        )
        sorted_whisker_svg_repeat = root / "sorted-whisker-repeat.svg"
        sorted_svg_repeat_run = run_plot(
            binary,
            ["--whisker", "--sort-by", "median", "--svg",
             str(sorted_whisker_svg_repeat), str(whisker_path)],
        )
        assert sorted_svg_repeat_run.returncode == 0, (
            sorted_svg_repeat_run.stderr
        )
        assert sorted_svg_repeat_run.stdout == sorted_svg_run.stdout
        assert (
            sorted_whisker_svg_repeat.read_bytes()
            == sorted_whisker_svg.read_bytes()
        )

        sorted_whisker_html = root / "sorted-whisker.html"
        sorted_html_run = run_plot(
            binary,
            ["--whisker", "--sort-by", "median", "--html",
             str(sorted_whisker_html), str(whisker_path)],
        )
        assert sorted_html_run.returncode == 0, sorted_html_run.stderr
        assert sorted_html_run.stderr == "", sorted_html_run.stderr
        assert sorted_html_run.stdout == sorted_whisker_run.stdout
        check_html_file(
            sorted_whisker_html,
            sorted_whisker_svg,
            "hyperfart-plot whisker: time_wall_clock",
            "sorted whisker html",
        )
        sorted_whisker_html_equals = root / "sorted-whisker-equals.html"
        sorted_html_equals_run = run_plot(
            binary,
            ["--whisker", "--sort-by=median", "--html",
             str(sorted_whisker_html_equals), str(whisker_path)],
        )
        assert sorted_html_equals_run.returncode == 0, (
            sorted_html_equals_run.stderr
        )
        assert sorted_html_equals_run.stderr == "", (
            sorted_html_equals_run.stderr
        )
        assert sorted_html_equals_run.stdout == sorted_html_run.stdout
        assert (
            sorted_whisker_html_equals.read_bytes()
            == sorted_whisker_html.read_bytes()
        )
        sorted_whisker_html_repeat = root / "sorted-whisker-repeat.html"
        sorted_html_repeat_run = run_plot(
            binary,
            ["--whisker", "--sort-by", "median", "--html",
             str(sorted_whisker_html_repeat), str(whisker_path)],
        )
        assert sorted_html_repeat_run.returncode == 0, (
            sorted_html_repeat_run.stderr
        )
        assert sorted_html_repeat_run.stdout == sorted_html_run.stdout
        assert (
            sorted_whisker_html_repeat.read_bytes()
            == sorted_whisker_html.read_bytes()
        )
        print("ok: --sort-by median orders whisker terminal, SVG, and HTML "
              "panels stably with equals form and repeat determinism")

        default_whisker_cases = (
            (
                ["--whisker", "whisker.json"],
                None,
                None,
                None,
                "default whisker terminal",
            ),
            (
                ["--whisker", "--svg", "sort-default-whisker.svg",
                 "whisker.json"],
                root / "sort-default-whisker.svg",
                DEFAULT_WHISKER_SVG_SHA256,
                DEFAULT_WHISKER_SVG_SIZE,
                "default whisker svg",
            ),
            (
                ["--whisker", "--html", "sort-default-whisker.html",
                 "whisker.json"],
                root / "sort-default-whisker.html",
                DEFAULT_WHISKER_HTML_SHA256,
                DEFAULT_WHISKER_HTML_SIZE,
                "default whisker html",
            ),
        )
        for args, target, file_sha256, file_size, label in default_whisker_cases:
            default_run = run_plot(binary, args, cwd=root)
            assert default_run.returncode == 0, (label, default_run.stderr)
            assert default_run.stderr == "", (label, default_run.stderr)
            terminal_bytes = default_run.stdout.encode("utf-8")
            assert len(terminal_bytes) == DEFAULT_WHISKER_TERMINAL_SIZE, label
            normalized_terminal = TERMINAL_FLOAT_RE.sub(
                b"<FLOAT>", terminal_bytes
            )
            assert len(normalized_terminal) == (
                DEFAULT_WHISKER_TERMINAL_NORMALIZED_SIZE
            ), label
            assert (
                hashlib.sha256(normalized_terminal).hexdigest()
                == DEFAULT_WHISKER_TERMINAL_NORMALIZED_SHA256
            ), label
            if target is not None:
                data = target.read_bytes()
                assert len(data) == file_size, (label, len(data), file_size)
                assert hashlib.sha256(data).hexdigest() == file_sha256, label
        print("ok: default --whisker terminal layout, SVG, and HTML bytes "
              "match pre-change reference")

        sort_error_cases = (
            (["--whisker", "--sort-by"], "sort missing", None),
            (["--whisker", "--sort-by=", str(whisker_path)],
             "sort empty", None),
            (["--whisker", "--sort-by", "mean", str(whisker_path)],
             "sort invalid", None),
            (["--whisker", "--sort-by", "Median", str(whisker_path)],
             "sort case sensitive", None),
            (["--whisker", "--sort-by", "median", "--sort-by", "median",
              str(whisker_path)], "sort duplicate", None),
            (["--whisker", "--sort-by=median", "--sort-by", "median",
              str(whisker_path)], "sort equals duplicate", None),
            (["--sort-by", "median", str(whisker_path)],
             "sort without whisker", None),
            (["--sort-by=median", str(whisker_path)],
             "sort equals without whisker", None),
            (["--sort-by", "median", "--svg",
              str(root / "sort-no-whisker.svg"), str(whisker_path)],
             "sort svg without whisker", root / "sort-no-whisker.svg"),
            (["--whisker", "--sort-by", "median", "--svg",
              str(root / "sort-conflict.svg"), "--histogram",
              str(whisker_path)],
             "sort selector conflict", root / "sort-conflict.svg"),
            (["--whisker", "--sort-by=", "--svg",
              str(root / "sort-empty.svg"), str(whisker_path)],
             "sort empty svg", root / "sort-empty.svg"),
        )
        for args, label, target in sort_error_cases:
            failed = run_plot(binary, args, cwd=root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert failed.stderr.startswith("error: "), (label, failed.stderr)
            assert "Usage: " in failed.stderr, (label, failed.stderr)
            if target is not None:
                assert not target.exists(), (label, target)
        print("ok: --sort-by validation errors exit 2 without output files")

        sorted_hist_run = run_plot(
            binary,
            ["--histogram", "--whisker", "--sort-by", "median",
             str(whisker_path)],
        )
        assert sorted_hist_run.returncode == 0, sorted_hist_run.stderr
        assert sorted_hist_run.stderr == "", sorted_hist_run.stderr
        sorted_hist_sections = parse_output(sorted_hist_run.stdout)
        assert len(sorted_hist_sections) == 1
        assert [command["command"] for command in
                sorted_hist_sections[0]["commands"]] == whisker_commands
        for index, command_text in enumerate(whisker_commands):
            command = sorted_hist_sections[0]["commands"][index]
            check_histogram(
                command,
                whisker_values[command_text],
                10,
                "sorted whisker histogram %d" % (index + 1),
            )
            check_whisker(
                command,
                whisker_values[command_text],
                "sorted hist whisker %d" % (index + 1),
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
        assert [int(index) for index in sorted_hist_whisker_headers] == (
            sorted_whisker_indices
        )
        assert sorted_hist_run.stdout.rfind("  Histogram for Command ") < (
            sorted_hist_run.stdout.find("  Whisker for Command ")
        )

        comparison_sorted_run = run_plot(
            binary,
            ["--whisker", "--comparison", "--sort-by", "median",
             str(whisker_path), str(whisker_path)],
        )
        assert comparison_sorted_run.returncode == 0, (
            comparison_sorted_run.stderr
        )
        assert comparison_sorted_run.stderr == "", (
            comparison_sorted_run.stderr
        )
        comparison_default_run = run_plot(
            binary,
            ["--comparison", str(whisker_path), str(whisker_path)],
        )
        assert comparison_default_run.returncode == 0, (
            comparison_default_run.stderr
        )
        sorted_file_part, sorted_comp_text, _ = split_comparison_output(
            comparison_sorted_run.stdout
        )
        _, default_comp_text, _ = split_comparison_output(
            comparison_default_run.stdout
        )
        assert sorted_comp_text == default_comp_text
        sorted_comparison_sections = parse_output(sorted_file_part)
        assert len(sorted_comparison_sections) == 2
        for section in sorted_comparison_sections:
            assert [command["command"] for command in section["commands"]] == (
                whisker_commands
            )
            for index, command_text in enumerate(whisker_commands):
                check_whisker(
                    section["commands"][index],
                    whisker_values[command_text],
                    "sorted comparison whisker %d" % (index + 1),
                )
        assert comparison_sorted_run.stdout.rfind(
            "  Whisker for Command "
        ) < comparison_sorted_run.stdout.index("\nComparison (metric: ")
        print("ok: --sort-by median preserves histogram order and comparison "
              "output outside whisker order")

        both_run = run_plot(
            binary,
            ["--histogram", "--progression", "--bins", "3",
             str(hyperfine_path)],
        )
        assert both_run.returncode == 0, both_run.stderr
        both_sections = parse_output(both_run.stdout)
        assert len(both_sections) == 1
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
            assert both_run.stdout.index(hist_marker) < both_run.stdout.index(
                prog_marker
            )
            if index + 1 < len(hyperfine_commands):
                next_command = "\nCommand %d: " % (index + 2)
                assert both_run.stdout.index(prog_marker) < both_run.stdout.index(
                    next_command
                )
        print("ok: histogram prints before progression per command")

        all_charts_run = run_plot(
            binary,
            ["--histogram", "--progression", "--whisker", "--bins", "3",
             str(hyperfine_path)],
        )
        assert all_charts_run.returncode == 0, all_charts_run.stderr
        all_charts_sections = parse_output(all_charts_run.stdout)
        assert len(all_charts_sections) == 1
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
                next_command = "\nCommand %d: " % (index + 2)
                assert all_charts_run.stdout.index(whisk_marker) < (
                    all_charts_run.stdout.index(next_command)
                )
        print("ok: histogram, progression, and whisker print in order per command")

        svg_path = root / "histogram.svg"
        svg_run = run_plot(
            binary, ["--svg", str(svg_path), str(hyperfine_path)]
        )
        assert svg_run.returncode == 0, svg_run.stderr
        assert svg_run.stderr == "", svg_run.stderr
        svg_sections = parse_output(svg_run.stdout)
        assert len(svg_sections) == 1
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
        svg_repeat_run = run_plot(
            binary, ["--svg", str(svg_repeat_path), str(hyperfine_path)]
        )
        assert svg_repeat_run.returncode == 0, svg_repeat_run.stderr
        assert svg_repeat_path.read_bytes() == svg_path.read_bytes()
        svg_bins_run = run_plot(
            binary,
            ["--bins=3", "--svg=" + str(root / "histogram-3.svg"),
             str(hyperfine_path)],
        )
        assert svg_bins_run.returncode == 0, svg_bins_run.stderr
        check_svg(
            root / "histogram-3.svg",
            "time_wall_clock",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            3,
            "hyperfine svg bins=3",
            display_commands=hyperfine_display,
        )
        svg_hist_run = run_plot(
            binary,
            ["--histogram", "--svg", str(root / "both.svg"),
             str(hyperfine_path)],
        )
        assert svg_hist_run.returncode == 0, svg_hist_run.stderr
        assert "Histogram for Command 1" in svg_hist_run.stdout
        assert (root / "both.svg").is_file()
        special_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "echo 'a' & <b> \"c\"",
                    "measurements": [
                        {"time_wall_clock": {"value": 1.0, "unit": "second"}},
                        {"time_wall_clock": {"value": 2.0, "unit": "second"}},
                    ],
                }
            ],
        }
        special_path = root / "special.json"
        special_path.write_text(json.dumps(special_doc), encoding="utf-8")
        special_svg = root / "special.svg"
        special_run = run_plot(
            binary, ["--svg", str(special_svg), str(special_path)]
        )
        assert special_run.returncode == 0, special_run.stderr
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

        progression_svg_path = root / "progression.svg"
        progression_svg_run = run_plot(
            binary,
            ["--progression", "--svg", str(progression_svg_path),
             str(hyperfine_path)],
        )
        assert progression_svg_run.returncode == 0, progression_svg_run.stderr
        assert progression_svg_run.stderr == "", progression_svg_run.stderr
        progression_svg_terminal = parse_output(progression_svg_run.stdout)
        assert len(progression_svg_terminal) == 1
        for index, command_text in enumerate(hyperfine_commands):
            values = hyperfine_values["time_wall_clock"][command_text]
            check_progression(
                progression_svg_terminal[0]["commands"][index],
                values,
                default_moving_average_width(len(values)),
                "progression svg terminal %d" % (index + 1),
            )
        progression_svg_widths = [
            default_moving_average_width(
                len(hyperfine_values["time_wall_clock"][command])
            )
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
        progression_svg_repeat_run = run_plot(
            binary,
            ["--progression", "--svg", str(progression_svg_repeat),
             str(hyperfine_path)],
        )
        assert progression_svg_repeat_run.returncode == 0, (
            progression_svg_repeat_run.stderr
        )
        assert (
            progression_svg_repeat.read_bytes()
            == progression_svg_path.read_bytes()
        )
        progression_svg_no_average = root / "progression-no-average.svg"
        no_average_svg_run = run_plot(
            binary,
            ["--progression", "--no-moving-average", "--svg",
             str(progression_svg_no_average), str(hyperfine_path)],
        )
        assert no_average_svg_run.returncode == 0, no_average_svg_run.stderr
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
        special_progression_run = run_plot(
            binary,
            ["--progression", "--svg", str(special_progression_svg),
             str(special_path)],
        )
        assert special_progression_run.returncode == 0, (
            special_progression_run.stderr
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
        whisker_svg_run = run_plot(
            binary,
            ["--whisker", "--svg", str(whisker_svg_path), str(whisker_path)],
        )
        assert whisker_svg_run.returncode == 0, whisker_svg_run.stderr
        assert whisker_svg_run.stderr == "", whisker_svg_run.stderr
        whisker_svg_terminal = parse_output(whisker_svg_run.stdout)
        assert len(whisker_svg_terminal) == 1
        for index, command_text in enumerate(whisker_commands):
            command = whisker_svg_terminal[0]["commands"][index]
            assert "histogram" not in command, command_text
            assert "progression" not in command, command_text
            check_whisker(
                command,
                whisker_values[command_text],
                "whisker svg terminal %d" % (index + 1),
            )
        check_whisker_svg(
            whisker_svg_path,
            "time_wall_clock",
            whisker_commands,
            whisker_values,
            "whisker svg",
        )
        whisker_svg_repeat = root / "whisker-repeat.svg"
        whisker_svg_repeat_run = run_plot(
            binary,
            ["--whisker", "--svg", str(whisker_svg_repeat),
             str(whisker_path)],
        )
        assert whisker_svg_repeat_run.returncode == 0, (
            whisker_svg_repeat_run.stderr
        )
        assert (
            whisker_svg_repeat.read_bytes()
            == whisker_svg_path.read_bytes()
        )
        assert whisker_svg_repeat_run.stdout == whisker_svg_run.stdout

        shared_svg_path = root / "shared-whisker.svg"
        shared_svg_run = run_plot(
            binary,
            ["--whisker", "--svg", str(shared_svg_path), str(shared_path)],
        )
        assert shared_svg_run.returncode == 0, shared_svg_run.stderr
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
            rect for rect in shared_root.findall(".//" + namespace + "rect")
            if rect.attrib.get("x") == "320"
        ]
        assert len(box_rects) == 2, len(box_rects)
        assert box_rects[0].attrib["y"] == "217", box_rects[0].attrib
        assert box_rects[0].attrib["height"] == "2", box_rects[0].attrib
        assert box_rects[1].attrib["y"] == "401", box_rects[1].attrib
        assert box_rects[1].attrib["height"] == "20", box_rects[1].attrib
        assert box_rects[1].attrib["y"] != "407", box_rects[1].attrib
        median_lines = [
            line for line in shared_root.findall(".//" + namespace + "line")
            if line.attrib.get("stroke") == "#000000"
        ]
        assert len(median_lines) == 2, len(median_lines)
        assert median_lines[0].attrib["y1"] == "218", median_lines[0].attrib
        assert median_lines[1].attrib["y1"] == "411", median_lines[1].attrib
        flier_circles = shared_root.findall(".//" + namespace + "circle")
        assert len(flier_circles) == 1, len(flier_circles)
        assert flier_circles[0].attrib["cy"] == "340", (
            flier_circles[0].attrib
        )
        print("ok: self-contained deterministic SVG whisker and shared scale")

        control_command = "ctl \u0001 & <x> \"q\" 's'\u001f"
        control_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": control_command,
                    "measurements": [
                        {"time_wall_clock": {"value": 1.0, "unit": "second"}},
                        {"time_wall_clock": {"value": 2.0, "unit": "second"}},
                    ],
                }
            ],
        }
        control_path = root / "control.json"
        control_path.write_text(
            json.dumps(control_doc), encoding="utf-8"
        )
        control_hist_svg = root / "control-histogram.svg"
        control_hist_run = run_plot(
            binary, ["--svg", str(control_hist_svg), str(control_path)]
        )
        assert control_hist_run.returncode == 0, control_hist_run.stderr
        control_prog_svg = root / "control-progression.svg"
        control_prog_run = run_plot(
            binary,
            ["--progression", "--svg", str(control_prog_svg),
             str(control_path)],
        )
        assert control_prog_run.returncode == 0, control_prog_run.stderr
        control_whisk_svg = root / "control-whisker.svg"
        control_whisk_run = run_plot(
            binary,
            ["--whisker", "--svg", str(control_whisk_svg),
             str(control_path)],
        )
        assert control_whisk_run.returncode == 0, control_whisk_run.stderr
        for control_svg, control_label in (
            (control_hist_svg, "control histogram svg"),
            (control_prog_svg, "control progression svg"),
            (control_whisk_svg, "control whisker svg"),
        ):
            control_data = control_svg.read_bytes()
            control_root = assert_xml_without_control_bytes(
                control_data, control_label
            )
            namespace = "{http://www.w3.org/2000/svg}"
            joined = "\n".join(
                element.text or ""
                for element in control_root.iter(namespace + "text")
            )
            assert "\ufffd" in joined, control_label
            control_text = control_data.decode("utf-8")
            for escaped in ("&amp;", "&lt;", "&gt;", "&quot;", "&apos;"):
                assert escaped in control_text, (control_label, escaped)
        print("ok: SVG replaces disallowed control bytes and stays valid XML")

        for args, label in (
            (["--bins", "0", str(hyperfine_path)], "bins zero"),
            (["--bins", "101", str(hyperfine_path)], "bins over 100"),
            (["--bins=0", str(hyperfine_path)], "bins equals zero"),
            (["--bins=abc", str(hyperfine_path)], "bins non integer"),
            (["--bins=", str(hyperfine_path)], "bins empty"),
            (["--bins", "2", str(hyperfine_path)], "bins without chart"),
            (["--histogram", "--bins", "2", "--bins", "3",
              str(hyperfine_path)], "bins duplicate"),
            (["--histogram", "--histogram", str(hyperfine_path)],
             "histogram duplicate"),
            (["--histogram", "--bins", str(hyperfine_path)],
             "bins missing value"),
            (["--svg", str(root / "none.svg")], "svg zero files"),
            (["--svg", str(root / "multi.svg"), str(hyperfine_path),
              str(hyperfart_path)], "svg multiple files"),
            (["--svg"], "svg missing value"),
            (["--svg=", str(hyperfine_path)], "svg empty value"),
            (["--svg", str(root / "dup.svg"), "--svg",
              str(root / "dup2.svg"), str(hyperfine_path)],
             "svg duplicate"),
            (["--progression", "--progression", str(hyperfine_path)],
             "progression duplicate"),
            (["--whisker", "--whisker", str(hyperfine_path)],
             "whisker duplicate"),
            (["--bins", "--whisker", str(hyperfine_path)],
             "bins with whisker only"),
            (["--whisker", "--bins", "3", str(hyperfine_path)],
             "bins with whisker only reversed"),
            (["--whisker", "--svg", str(root / "whisker-zero.svg")],
             "whisker svg zero files"),
            (["--whisker", "--svg", str(root / "whisker-multi.svg"),
              str(hyperfine_path), str(hyperfart_path)],
             "whisker svg multiple files"),
            (["--whisker", "--svg", str(root / "whisker-bins.svg"),
              "--bins", "3", str(hyperfine_path)],
             "bins with whisker svg"),
            (["--histogram", "--whisker", "--svg",
              str(root / "hist-whisk.svg"), str(hyperfine_path)],
             "histogram whisker svg combination"),
            (["--progression", "--whisker", "--svg",
              str(root / "prog-whisk.svg"), str(hyperfine_path)],
             "progression whisker svg combination"),
            (["--histogram", "--progression", "--whisker", "--svg",
              str(root / "all-selectors.svg"), str(hyperfine_path)],
             "all three selectors svg combination"),
            (["--whisker", "--moving-average-width", "3",
              str(hyperfine_path)],
             "width without progression with whisker"),
            (["--whisker", "--no-moving-average", str(hyperfine_path)],
             "no-moving-average without progression with whisker"),
            (["--whisker", "--svg", "-", str(hyperfine_path)],
             "whisker svg dash"),
            (["--whisker", "--svg=-", str(hyperfine_path)],
             "whisker svg equals dash"),
            (["--progression", "--moving-average-width", "0",
              str(hyperfine_path)], "width zero"),
            (["--progression", "--moving-average-width", "10001",
              str(hyperfine_path)], "width over 10000"),
            (["--progression", "--moving-average-width=0",
              str(hyperfine_path)], "width equals zero"),
            (["--progression", "--moving-average-width=abc",
              str(hyperfine_path)], "width non integer"),
            (["--progression", "--moving-average-width=",
              str(hyperfine_path)], "width empty"),
            (["--progression", "--moving-average-width"],
             "width missing value"),
            (["--moving-average-width", "3", str(hyperfine_path)],
             "width without progression"),
            (["--progression", "--moving-average-width", "3",
              "--moving-average-width", "4", str(hyperfine_path)],
             "width duplicate"),
            (["--progression", "--moving-average-width=3",
              "--moving-average-width=4", str(hyperfine_path)],
             "width equals duplicate"),
            (["--no-moving-average", str(hyperfine_path)],
             "no-moving-average without progression"),
            (["--progression", "--no-moving-average", "--no-moving-average",
              str(hyperfine_path)], "no-moving-average duplicate"),
            (["--progression", "--no-moving-average",
              "--moving-average-width", "0", str(hyperfine_path)],
             "no-moving-average still validates width"),
            (["--histogram", "--progression", "--svg",
              str(root / "both-charts.svg"), str(hyperfine_path)],
             "histogram progression svg combination"),
            (["--progression", "--bins", "3", str(hyperfine_path)],
             "bins with progression only"),
            (["--progression", "--svg", str(root / "prog-bins.svg"),
              "--bins", "3", str(hyperfine_path)],
             "bins with progression svg"),
            (["--progression", "--svg", str(root / "prog-multi.svg"),
              str(hyperfine_path), str(hyperfart_path)],
             "progression svg multiple files"),
            (["--progression", "--svg", str(root / "prog-zero.svg")],
             "progression svg zero files"),
            (["--svg", "-", str(hyperfine_path)], "svg dash"),
            (["--svg=-", str(hyperfine_path)], "svg equals dash"),
        ):
            chart_error = run_plot(binary, args, cwd=root)
            assert chart_error.returncode == 2, (label, chart_error.returncode)
            assert chart_error.stdout == "", (label, chart_error.stdout)
            assert "error:" in chart_error.stderr, (label, chart_error.stderr)
            assert "Usage:" in chart_error.stderr, (label, chart_error.stderr)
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
        unwritable_run = run_plot(
            binary, ["--svg", str(unwritable), str(hyperfine_path)]
        )
        assert unwritable_run.returncode == 1, unwritable_run.returncode
        assert unwritable_run.stdout == "", unwritable_run.stdout
        assert "Error:" in unwritable_run.stderr, unwritable_run.stderr
        assert not unwritable.exists()
        invalid_svg = root / "invalid-input.svg"
        invalid_svg_run = run_plot(
            binary, ["--svg", str(invalid_svg), str(root / "missing.json")]
        )
        assert invalid_svg_run.returncode == 1, invalid_svg_run.returncode
        assert invalid_svg_run.stdout == "", invalid_svg_run.stdout
        assert "Error:" in invalid_svg_run.stderr, invalid_svg_run.stderr
        assert not invalid_svg.exists()
        print("ok: SVG write and input errors exit 1 without partial output")

        malformed_path = root / "malformed.json"
        malformed_path.write_text('{"schema_version": 2,', encoding="utf-8")
        trailing_path = root / "trailing.json"
        trailing_path.write_text(
            json.dumps(hyperfine_doc) + " trailing", encoding="utf-8"
        )
        schema_path = root / "schema1.json"
        schema_one = dict(hyperfine_doc)
        schema_one["schema_version"] = 1
        schema_path.write_text(json.dumps(schema_one), encoding="utf-8")
        nonnumeric_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "a",
                    "measurements": [
                        {"time_wall_clock": {"value": "fast", "unit": "second"}}
                    ],
                }
            ],
        }
        nonnumeric_path = root / "nonnumeric.json"
        nonnumeric_path.write_text(json.dumps(nonnumeric_doc), encoding="utf-8")

        error_cases = [
            ([str(root / "missing.json")], "missing file", "Error:"),
            ([str(malformed_path)], "malformed json", "Error:"),
            ([str(trailing_path)], "trailing data", "Error:"),
            ([str(schema_path)], "unsupported schema", "Error:"),
            ([str(nonnumeric_path)], "non-numeric metric", "Error:"),
            (["--metric", "absent_metric", str(hyperfine_path)],
             "missing metric", "Error:"),
        ]
        for args, label, marker in error_cases:
            failed = run_plot(binary, args)
            assert failed.returncode == 1, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert marker in failed.stderr, (label, failed.stderr)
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
                measurements = (
                    b'[{"time_wall_clock": {"value": ' + value + b"}}]"
                )
            if results is None:
                results = (
                    b'[{"command": ' + command + b', "measurements": '
                    + measurements + b"}]"
                )
            document = (
                b'{"schema_version": ' + schema_token
                + b', "metadata": ' + metadata
                + b', "primary_metric": ' + primary_metric
                + b', "results": ' + results
            )
            if extra is not None:
                document += b', "extra": ' + extra
            return document + b"}"

        def nested_json(levels: int, kind: str) -> bytes:
            if kind == "array":
                return b"[" * levels + b"1" + b"]" * levels
            if kind == "object":
                return b'{"a":' * levels + b"1" + b"}" * levels
            opens = [
                b'{"a":' if index % 2 == 0 else b"["
                for index in range(levels)
            ]
            closes = [
                b"}" if index % 2 == 0 else b"]"
                for index in range(levels)
            ]
            return b"".join(opens) + b"1" + b"".join(reversed(closes))

        malformed_cases = (
            (
                "adv-missing-colon.json",
                b'{"schema_version" 2}',
                "expected ':' after object member name",
            ),
            (
                "adv-control.json",
                b'{"command": "\x01"}',
                "unescaped control character in string",
            ),
            (
                "adv-invalid-unicode.json",
                b'{"a": "\\u12g4"}',
                "invalid unicode escape in string",
            ),
            (
                "adv-bom.json",
                b"\xef\xbb\xbf" + adversarial_export(),
                "unexpected character",
            ),
            (
                "adv-trailing-second.json",
                adversarial_export() + b" {}",
                "trailing data after JSON value",
            ),
            (
                "adv-whitespace.json",
                b" \t\r\n",
                "unexpected end of input",
            ),
        )
        for name, data, expected in malformed_cases:
            path = root / name
            path.write_bytes(data)
            target = root / (name + ".svg")
            failed = run_plot(
                binary, ["--svg", str(target), str(path)], cwd=root
            )
            assert failed.returncode == 1, (name, failed.returncode)
            assert failed.stdout == "", (name, failed.stdout)
            assert failed.stderr.startswith("Error:"), (name, failed.stderr)
            assert expected in failed.stderr, (name, expected, failed.stderr)
            assert not target.exists(), (name, target)

        for kind in ("array", "object", "mixed"):
            accepted_depth = root / f"adv-depth64-{kind}.json"
            accepted_depth.write_bytes(
                adversarial_export(extra=nested_json(63, kind))
            )
            accepted_run = run_plot(binary, [str(accepted_depth)], cwd=root)
            assert accepted_run.returncode == 0, (
                kind,
                accepted_run.stderr,
            )
            assert accepted_run.stderr == "", (kind, accepted_run.stderr)
            assert "File: " in accepted_run.stdout, (kind, accepted_run.stdout)
            rejected_depth = root / f"adv-depth65-{kind}.json"
            rejected_depth.write_bytes(
                adversarial_export(extra=nested_json(64, kind))
            )
            reject_target = root / f"adv-depth65-{kind}.svg"
            rejected_run = run_plot(
                binary,
                ["--svg", str(reject_target), str(rejected_depth)],
                cwd=root,
            )
            assert rejected_run.returncode == 1, (kind, rejected_run.returncode)
            assert rejected_run.stdout == "", (kind, rejected_run.stdout)
            assert rejected_run.stderr.startswith("Error:"), (
                kind,
                rejected_run.stderr,
            )
            assert "maximum nesting depth exceeded" in rejected_run.stderr, (
                kind,
                rejected_run.stderr,
            )
            assert not reject_target.exists(), (kind, reject_target)

        escapes_command = (
            b'\\"\\\\\\/\\b\\f\\n\\r\\t\\u0000\\u001F\\u00e9\\u00E9'
            b"\\uD83D\\uDE00"
            b"\xc3\xa9\xe9\xff"
        )
        escapes_path = root / "adv-escapes.json"
        escapes_path.write_bytes(
            adversarial_export(command=b'"' + escapes_command + b'"')
        )
        escapes_summary = root / "adv-escapes-summary.json"
        escapes_run = subprocess.run(
            [
                str(binary),
                "--summary-json",
                str(escapes_summary),
                str(escapes_path),
            ],
            capture_output=True,
            timeout=10,
            env=PLOT_ENV,
            cwd=root,
        )
        assert escapes_run.returncode == 0, escapes_run.stderr
        assert escapes_run.stderr == b"", escapes_run.stderr
        decoded_escapes = (
            b'"' + b"\\" + b"/" + b"\x08\x0c\n\r\t\x00\x1f"
            + b"\xc3\xa9" * 2
            + b"\xf0\x9f\x98\x80"
            + b"\xc3\xa9\xe9\xff"
        )
        expected_command_line = b"Command 1: " + decoded_escapes + b"\n"
        assert expected_command_line in escapes_run.stdout, (
            escapes_run.stdout[:300]
        )
        expected_display_json = (
            b'"\\"\\\\/\\b\\f\\n\\r\\t\\u0000\\u001f'
            b"\xc3\xa9\xc3\xa9\xf0\x9f\x98\x80\xc3\xa9\xe9\xff\""
        )
        summary_data = escapes_summary.read_bytes()
        assert summary_data.endswith(b"\n"), summary_data[-20:]
        display_line = (
            b'          "display_name": ' + expected_display_json + b",\n"
        )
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
            (
                "adv-schema-zero.json",
                adversarial_export(schema_token=b"0"),
                "unsupported schema_version",
            ),
            (
                "adv-schema-negative.json",
                adversarial_export(schema_token=b"-2"),
                "unsupported schema_version",
            ),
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
            (
                "adv-numeric-fraction.json",
                adversarial_export(value=b"1.e2"),
                "invalid number fraction",
            ),
            (
                "adv-numeric-short.json",
                adversarial_export(value=b"1e+"),
                "invalid number exponent",
            ),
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
            (
                "adv-null-results.json",
                adversarial_export(results=b"null"),
                "field 'results' must be an array",
            ),
            (
                "adv-null-measurements.json",
                adversarial_export(measurements=b"null"),
                "result 1 field 'measurements' must be an array",
            ),
            (
                "adv-empty-results.json",
                adversarial_export(results=b"[]"),
                "must contain at least one result",
            ),
            (
                "adv-empty-measurements.json",
                adversarial_export(measurements=b"[]"),
                "has no measurements",
            ),
        )
        for name, data, expected in exit_one_cases:
            path = root / name
            path.write_bytes(data)
            target = root / (name + ".svg")
            failed = run_plot(
                binary, ["--svg", str(target), str(path)], cwd=root
            )
            assert failed.returncode == 1, (name, failed.returncode)
            assert failed.stdout == "", (name, failed.stdout)
            assert failed.stderr.startswith("Error:"), (name, failed.stderr)
            assert expected in failed.stderr, (name, expected, failed.stderr)
            assert not target.exists(), (name, target)

        input_dir = root / "adv-input-dir"
        input_dir.mkdir()
        directory_run = run_plot(binary, [str(input_dir)], cwd=root)
        assert directory_run.returncode == 1, directory_run.returncode
        assert directory_run.stdout == "", directory_run.stdout
        assert directory_run.stderr.startswith("Error:"), directory_run.stderr
        assert "could not read file" in directory_run.stderr, (
            directory_run.stderr
        )

        empty_target = root / "adv-empty-input.svg"
        empty_run = run_plot(
            binary, ["--svg", str(empty_target), ""], cwd=root
        )
        assert empty_run.returncode == 1, empty_run.returncode
        assert empty_run.stdout == "", empty_run.stdout
        assert empty_run.stderr.startswith("Error:"), empty_run.stderr
        assert "could not open file ''" in empty_run.stderr, empty_run.stderr
        assert not empty_target.exists(), empty_target

        output_dir = root / "adv-output-dir"
        output_dir.mkdir()
        for option in ("--svg", "--html", "--summary-json"):
            failed = run_plot(
                binary,
                [option, str(output_dir), str(hyperfine_path)],
                cwd=root,
            )
            assert failed.returncode == 1, (option, failed.returncode)
            assert failed.stdout == "", (option, failed.stdout)
            assert failed.stderr.startswith("Error:"), (option, failed.stderr)
            assert "for writing" in failed.stderr, (option, failed.stderr)
            assert output_dir.is_dir() and not any(output_dir.iterdir()), (
                option,
            )

        if os.geteuid() != 0:
            private_input = root / "adv-mode000.json"
            private_input.write_bytes(adversarial_export())
            private_input.chmod(0)
            private_target = root / "adv-mode000.svg"
            try:
                failed = run_plot(
                    binary,
                    ["--svg", str(private_target), str(private_input)],
                    cwd=root,
                )
            finally:
                private_input.chmod(0o644)
            assert failed.returncode == 1, failed.returncode
            assert failed.stdout == "", failed.stdout
            assert failed.stderr.startswith("Error:"), failed.stderr
            assert "could not open file" in failed.stderr, failed.stderr
            assert not private_target.exists(), private_target

            for option, suffix in (
                ("--svg", ".svg"),
                ("--html", ".html"),
                ("--summary-json", ".json"),
            ):
                read_only = root / ("adv-readonly" + suffix)
                read_only.write_bytes(b"keep")
                read_only.chmod(0o444)
                try:
                    failed = run_plot(
                        binary,
                        [option, str(read_only), str(hyperfine_path)],
                        cwd=root,
                    )
                finally:
                    read_only.chmod(0o644)
                assert failed.returncode == 1, (option, failed.returncode)
                assert failed.stdout == "", (option, failed.stdout)
                assert failed.stderr.startswith("Error:"), (
                    option,
                    failed.stderr,
                )
                assert "for writing" in failed.stderr, (
                    option,
                    failed.stderr,
                )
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
            failed = run_plot(
                binary,
                [*options, "--svg", str(target), str(hyperfine_path)],
                cwd=root,
            )
            assert failed.returncode == 2, (options, failed.returncode)
            assert failed.stdout == "", (options, failed.stdout)
            assert failed.stderr.startswith("error:"), (options, failed.stderr)
            assert "unknown option" in failed.stderr, (options, failed.stderr)
            assert "Usage:" in failed.stderr, (options, failed.stderr)
            assert not target.exists(), (options, target)
        print("ok: adversarial JSON reader cases")
        print("ok: adversarial CLI filesystem and option errors")

        comparison_commands = ["echo one", "echo two"]
        comp1_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": comparison_commands[0],
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (1.0, 2.0, 3.0)
                    ],
                },
                {
                    "command": comparison_commands[1],
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (10.0, 20.0, 30.0)
                    ],
                },
            ],
        }
        comp2_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": comparison_commands[0],
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (2.0, 4.0, 6.0)
                    ],
                },
                {
                    "command": comparison_commands[1],
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (20.0, 40.0, 60.0)
                    ],
                },
            ],
        }
        (root / "c1.json").write_text(json.dumps(comp1_doc), encoding="utf-8")
        (root / "c2.json").write_text(json.dumps(comp2_doc), encoding="utf-8")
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
        comparison_run = run_plot(
            binary, ["--comparison", "c1.json", "c2.json"], cwd=root
        )
        assert comparison_run.returncode == 0, comparison_run.stderr
        assert comparison_run.stderr == "", comparison_run.stderr
        file_part, comp_text, comp_section = split_comparison_output(
            comparison_run.stdout
        )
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
        file_sections = parse_output(file_part)
        assert len(file_sections) == 2, len(file_sections)
        assert file_sections[0]["file"] == "c1.json"
        assert file_sections[1]["file"] == "c2.json"
        comparison_repeat = run_plot(
            binary, ["--comparison", "c1.json", "c2.json"], cwd=root
        )
        assert comparison_repeat.returncode == 0, comparison_repeat.stderr
        assert comparison_repeat.stdout == comparison_run.stdout

        one_file_comparison = run_plot(
            binary, ["--comparison", "c1.json"], cwd=root
        )
        assert one_file_comparison.returncode == 0, one_file_comparison.stderr
        _, _, one_section = split_comparison_output(one_file_comparison.stdout)
        check_comparison_section(
            one_section,
            "time_wall_clock",
            comparison_commands,
            ["c1.json"],
            [[2.0], [20.0]],
            "one-file comparison",
        )

        combined_comparison = run_plot(
            binary,
            [
                "--histogram",
                "--progression",
                "--whisker",
                "--comparison",
                "c1.json",
                "c2.json",
            ],
            cwd=root,
        )
        assert combined_comparison.returncode == 0, combined_comparison.stderr
        combined_file_part, combined_comp_text, _ = split_comparison_output(
            combined_comparison.stdout
        )
        assert combined_comp_text == expected_comparison
        combined_sections = parse_output(combined_file_part)
        assert len(combined_sections) == 2
        for section in combined_sections:
            for command in section["commands"]:
                assert "histogram" in command
                assert "progression" in command
                assert "whisker" in command
        assert combined_comparison.stdout.index(
            "  Whisker for Command 2 "
        ) < combined_comparison.stdout.index("\nComparison (metric: ")

        comparison_svg = root / "comparison.svg"
        comparison_svg_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(comparison_svg),
                "c1.json",
                "c2.json",
            ],
            cwd=root,
        )
        assert comparison_svg_run.returncode == 0, comparison_svg_run.stderr
        assert comparison_svg_run.stderr == "", comparison_svg_run.stderr
        svg_file_part, svg_comp_text, _ = split_comparison_output(
            comparison_svg_run.stdout
        )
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
        comparison_svg_repeat_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(comparison_svg_repeat),
                "c1.json",
                "c2.json",
            ],
            cwd=root,
        )
        assert comparison_svg_repeat_run.returncode == 0, (
            comparison_svg_repeat_run.stderr
        )
        assert comparison_svg_repeat.read_bytes() == comparison_svg.read_bytes()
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
        assert first_panel_rects == [
            ("85", "251", "5"),
            ("445", "246", "10"),
        ], first_panel_rects
        assert second_panel_rects == [
            ("85", "436", "50"),
            ("445", "386", "100"),
        ], second_panel_rects
        assert first_panel_rects[0][1] != "206"

        one_svg = root / "comparison-one.svg"
        one_svg_run = run_plot(
            binary,
            ["--comparison", "--svg", str(one_svg), "c1.json"],
            cwd=root,
        )
        assert one_svg_run.returncode == 0, one_svg_run.stderr
        assert len(parse_output(split_comparison_output(one_svg_run.stdout)[0])) == 1
        check_comparison_svg_file(
            one_svg,
            "time_wall_clock",
            comparison_commands,
            ["c1.json"],
            [[2.0], [20.0]],
            "one-file comparison svg",
        )

        neg_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "signed",
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (-5.0, -3.0, -1.0)
                    ],
                }
            ],
        }
        zero_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "signed",
                    "measurements": [
                        {"time_wall_clock": {"value": 0.0, "unit": "second"}}
                        for _ in range(3)
                    ],
                }
            ],
        }
        (root / "neg1.json").write_text(json.dumps(neg_doc), encoding="utf-8")
        (root / "zero1.json").write_text(json.dumps(zero_doc), encoding="utf-8")
        signed_svg = root / "signed.svg"
        signed_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(signed_svg),
                "neg1.json",
                "zero1.json",
            ],
            cwd=root,
        )
        assert signed_run.returncode == 0, signed_run.stderr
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
        signed_bars = [
            rect for rect in signed_rects if rect.attrib.get("fill") == "#4c72b0"
        ]
        assert [
            (rect.attrib["y"], rect.attrib["height"]) for rect in signed_bars
        ] == [("156", "100"), ("156", "0")
        ], [rect.attrib for rect in signed_bars]
        all_zero_svg = root / "all-zero.svg"
        all_zero_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(all_zero_svg),
                "zero1.json",
                "zero1.json",
            ],
            cwd=root,
        )
        assert all_zero_run.returncode == 0, all_zero_run.stderr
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
        assert [
            (rect.attrib["y"], rect.attrib["height"])
            for rect in all_zero_bars
        ] == [("256", "0"), ("256", "0")
        ], [rect.attrib for rect in all_zero_bars]

        env_comparison = subprocess.run(
            [
                "env",
                "-i",
                "PATH=/nonexistent",
                str(binary),
                "--comparison",
                "c1.json",
                "c2.json",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=root,
        )
        assert env_comparison.returncode == 0, env_comparison.stderr
        assert env_comparison.stdout == comparison_run.stdout
        assert env_comparison.stderr == "", env_comparison.stderr

        special_metric = "metric&<m>"
        special_comp_command = "esc & <x> \"q\" 's'\u0001"
        special_comp_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": special_metric,
            "results": [
                {
                    "command": special_comp_command,
                    "measurements": [
                        {special_metric: {"value": 1.0}},
                        {special_metric: {"value": 2.0}},
                    ],
                }
            ],
        }
        special_name = "esc&file.json"
        (root / special_name).write_text(
            json.dumps(special_comp_doc), encoding="utf-8"
        )
        special_comp_svg = root / "special-comparison.svg"
        special_comp_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(special_comp_svg),
                special_name,
            ],
            cwd=root,
        )
        assert special_comp_run.returncode == 0, special_comp_run.stderr
        special_data = special_comp_svg.read_bytes()
        special_root = assert_xml_without_control_bytes(
            special_data, "special comparison svg"
        )
        special_raw = special_data.decode("utf-8")
        for escaped in (
            "&amp;",
            "&lt;",
            "&gt;",
            "&quot;",
            "&apos;",
        ):
            assert escaped in special_raw, escaped
        assert "esc&amp;file.json" in special_raw
        special_joined = "\n".join(
            element.text or ""
            for element in special_root.iter(ns + "text")
        )
        assert "\ufffd" in special_joined
        assert "metric&<m>" in special_joined

        metric_file = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "memory_peak_resident",
            "results": [
                {
                    "command": comparison_commands[0],
                    "measurements": [
                        {
                            "memory_peak_resident": {"value": 1024.0},
                            "time_wall_clock": {"value": value, "unit": "second"},
                        }
                        for value in (2.0, 4.0, 6.0)
                    ],
                },
                {
                    "command": comparison_commands[1],
                    "measurements": [
                        {
                            "memory_peak_resident": {"value": 4096.0},
                            "time_wall_clock": {"value": value, "unit": "second"},
                        }
                        for value in (20.0, 40.0, 60.0)
                    ],
                },
            ],
        }
        (root / "primary-mem.json").write_text(
            json.dumps(metric_file), encoding="utf-8"
        )
        explicit_metric_run = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--comparison",
                "c1.json",
                "primary-mem.json",
            ],
            cwd=root,
        )
        assert explicit_metric_run.returncode == 0, explicit_metric_run.stderr
        _, _, explicit_section = split_comparison_output(
            explicit_metric_run.stdout
        )
        check_comparison_section(
            explicit_section,
            "time_wall_clock",
            comparison_commands,
            ["c1.json", "primary-mem.json"],
            comparison_means,
            "explicit metric comparison",
        )
        explicit_svg = root / "explicit-metric.svg"
        explicit_svg_run = run_plot(
            binary,
            [
                "--metric=time_wall_clock",
                "--comparison",
                "--svg=" + str(explicit_svg),
                "c1.json",
                "primary-mem.json",
            ],
            cwd=root,
        )
        assert explicit_svg_run.returncode == 0, explicit_svg_run.stderr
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
        (root / "mismatch-count.json").write_text(
            json.dumps(mismatched_count_doc), encoding="utf-8"
        )
        mismatched_order_doc = dict(comp1_doc)
        mismatched_order_doc["results"] = list(
            reversed(comp1_doc["results"])
        )
        (root / "mismatch-order.json").write_text(
            json.dumps(mismatched_order_doc), encoding="utf-8"
        )
        mismatched_text_doc = json.loads(json.dumps(comp1_doc))
        mismatched_text_doc["results"][1]["command"] = "echo two!"
        (root / "mismatch-text.json").write_text(
            json.dumps(mismatched_text_doc), encoding="utf-8"
        )

        for extra_args, label, target_name in (
            (
                ["mismatch-count.json"],
                "comparison command count mismatch",
                "mismatch-count.svg",
            ),
            (
                ["mismatch-order.json"],
                "comparison command order mismatch",
                "mismatch-order.svg",
            ),
            (
                ["mismatch-text.json"],
                "comparison command text mismatch",
                "mismatch-text.svg",
            ),
            (
                ["primary-mem.json"],
                "comparison conflicting primary metrics",
                "mismatch-metric.svg",
            ),
        ):
            target = root / target_name
            failed = run_plot(
                binary,
                [
                    "--comparison",
                    "--svg",
                    str(target),
                    "c1.json",
                    *extra_args,
                ],
                cwd=root,
            )
            assert failed.returncode == 1, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert "Error:" in failed.stderr, (label, failed.stderr)
            assert "command list mismatch" in failed.stderr or (
                "different metrics" in failed.stderr
            ), (label, failed.stderr)
            assert not target.exists(), (label, target_name)
        plain_fail = run_plot(
            binary, ["--comparison", "c1.json", "primary-mem.json"], cwd=root
        )
        assert plain_fail.returncode == 1, plain_fail.returncode
        assert plain_fail.stdout == "", plain_fail.stdout
        assert "Error:" in plain_fail.stderr, plain_fail.stderr

        option_failures = (
            (["--comparison", "--comparison", "c1.json"], "comparison duplicate", None),
            (["--comparison"], "comparison zero files", None),
            (["--comparison", "--svg", str(root / "comparison-zero.svg")], "comparison svg zero files", root / "comparison-zero.svg"),
            (["--comparison", "--histogram", "--svg", str(root / "sel1.svg"), "c1.json"], "comparison histogram svg", root / "sel1.svg"),
            (["--comparison", "--progression", "--svg", str(root / "sel2.svg"), "c1.json"], "comparison progression svg", root / "sel2.svg"),
            (["--comparison", "--whisker", "--svg", str(root / "sel3.svg"), "c1.json"], "comparison whisker svg", root / "sel3.svg"),
            (["--comparison", "--bins", "3", "c1.json"], "comparison bins", None),
            (["--comparison", "--svg", str(root / "comp-bins.svg"), "--bins", "3", "c1.json"], "comparison svg bins", root / "comp-bins.svg"),
            (["--comparison", "--svg", "-", "c1.json"], "comparison svg dash", None),
            (["--comparison", "--svg=-", "c1.json"], "comparison svg equals dash", None),
        )
        for args, label, target in option_failures:
            failed = run_plot(binary, args, cwd=root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert "error:" in failed.stderr, (label, failed.stderr)
            assert "Usage:" in failed.stderr, (label, failed.stderr)
            if target is not None:
                assert not target.exists(), (label, target)
        assert not (root / "-").exists()
        print("ok: comparison validation and option errors exit as documented")

        param_a_points = [
            ("a-one", 1.0, 10.0, 1.0),
            ("a-two", 2.0, 20.0, 2.0),
        ]
        param_b_points = [
            ("b-one", 2.0, 30.0, 3.0),
            ("b-two", 4.0, 40.0, 4.0),
        ]
        assert_close(expected_summary([9.0, 10.0, 11.0])["stddev"], 1.0,
                     "parametrized fixture stddev 1")
        assert_close(expected_summary([18.0, 20.0, 22.0])["stddev"], 2.0,
                     "parametrized fixture stddev 2")
        assert_close(expected_summary([27.0, 30.0, 33.0])["stddev"], 3.0,
                     "parametrized fixture stddev 3")
        assert_close(expected_summary([36.0, 40.0, 44.0])["stddev"], 4.0,
                     "parametrized fixture stddev 4")
        param_a_doc = make_param_document([
            make_param_result("a-one", [9.0, 10.0, 11.0], "p", "1"),
            make_param_result("a-two", [18.0, 20.0, 22.0], "p", "2"),
        ])
        param_b_doc = make_param_document([
            make_param_result("b-one", [27.0, 30.0, 33.0], "p", 2),
            make_param_result("b-two", [36.0, 40.0, 44.0], "p", 4),
        ])
        (root / "pa.json").write_text(
            json.dumps(param_a_doc, indent=2), encoding="utf-8"
        )
        (root / "pb.json").write_text(
            json.dumps(param_b_doc, indent=2), encoding="utf-8"
        )
        param_files = [
            {"path": "pa.json", "points": param_a_points},
            {"path": "pb.json", "points": param_b_points},
        ]

        param_one_run = run_plot(
            binary, ["--parametrized", "pa.json"], cwd=root
        )
        assert param_one_run.returncode == 0, param_one_run.stderr
        assert param_one_run.stderr == "", param_one_run.stderr
        one_file_part, one_param_text = split_parametrized_output(
            param_one_run.stdout
        )
        one_sections = parse_output(one_file_part)
        assert len(one_sections) == 1, len(one_sections)
        assert one_param_text == expected_parametrized_text(
            "p",
            "time_wall_clock",
            [{"path": "pa.json", "points": param_a_points}],
        )
        assert "      plot [--*--" in one_param_text

        param_two_run = run_plot(
            binary, ["--parametrized", "pa.json", "pb.json"], cwd=root
        )
        assert param_two_run.returncode == 0, param_two_run.stderr
        assert param_two_run.stderr == "", param_two_run.stderr
        two_file_part, two_param_text = split_parametrized_output(
            param_two_run.stdout
        )
        two_sections = parse_output(two_file_part)
        assert len(two_sections) == 2, len(two_sections)
        assert two_sections[0]["file"] == "pa.json", two_sections[0]
        assert two_sections[1]["file"] == "pb.json", two_sections[1]
        for section, commands, expected_points in (
            (two_sections[0], ["a-one", "a-two"], param_a_points),
            (two_sections[1], ["b-one", "b-two"], param_b_points),
        ):
            assert len(section["commands"]) == len(commands)
            for index, (command_text, point) in enumerate(
                zip(commands, expected_points)
            ):
                command = section["commands"][index]
                assert command["command"] == command_text
                fields = command["fields"]
                assert parse_int(fields, "Count") == 3
                assert_close(
                    parse_real(fields, "Mean"),
                    point[2],
                    "parametrized summary mean %s" % command_text,
                )
                assert_close(
                    parse_real(fields, "StdDev"),
                    point[3],
                    "parametrized summary stddev %s" % command_text,
                )
        assert two_param_text == expected_parametrized_text(
            "p", "time_wall_clock", param_files
        )
        for plot_text in (
            "      plot [*-..............................]",
            "      plot [.......--*--....................]",
            "      plot [...............---*---..........]",
            "      plot [.......................----*----]",
        ):
            assert plot_text in two_param_text, plot_text
        assert one_param_text != two_param_text
        param_two_repeat = run_plot(
            binary, ["--parametrized", "pa.json", "pb.json"], cwd=root
        )
        assert param_two_repeat.returncode == 0, param_two_repeat.stderr
        assert param_two_repeat.stdout == param_two_run.stdout
        print("ok: deterministic ASCII parametrized terminal output and shared plots")

        grammar_doc = make_param_document([
            make_param_result("g-one", [2.0, 2.0, 2.0], "p", "+2"),
            make_param_result("g-two", [1.0, 1.0, 1.0], "p", -0.5),
        ])
        (root / "grammar.json").write_text(
            json.dumps(grammar_doc), encoding="utf-8"
        )
        grammar_svg = root / "grammar.svg"
        grammar_run = run_plot(
            binary,
            ["--parametrized", "--svg", str(grammar_svg), "grammar.json"],
            cwd=root,
        )
        assert grammar_run.returncode == 0, grammar_run.stderr
        grammar_text = check_parametrized_svg_file(
            grammar_svg,
            "p",
            "time_wall_clock",
            [
                {
                    "path": "grammar.json",
                    "points": [
                        ("g-one", 2.0, 2.0, 0.0),
                        ("g-two", -0.5, 1.0, 0.0),
                    ],
                }
            ],
            "parametrized grammar svg",
        )
        grammar_root = ET.fromstring(grammar_text)
        grammar_ns = "{http://www.w3.org/2000/svg}"
        grammar_circles = grammar_root.findall(".//" + grammar_ns + "circle")
        assert [circle.attrib["cx"] for circle in grammar_circles] == [
            "760",
            "40",
        ], [circle.attrib for circle in grammar_circles]

        dup_doc = make_param_document([
            make_param_result("d-one", [9.0, 10.0, 11.0], "p", "1"),
            make_param_result("d-two", [18.0, 20.0, 22.0], "p", "1"),
        ])
        (root / "dup.json").write_text(json.dumps(dup_doc), encoding="utf-8")
        dup_run = run_plot(
            binary, ["--parametrized", "dup.json"], cwd=root
        )
        assert dup_run.returncode == 0, dup_run.stderr
        _, dup_param_text = split_parametrized_output(dup_run.stdout)
        assert dup_param_text == expected_parametrized_text(
            "p",
            "time_wall_clock",
            [
                {
                    "path": "dup.json",
                    "points": [
                        ("d-one", 1.0, 10.0, 1.0),
                        ("d-two", 1.0, 20.0, 2.0),
                    ],
                }
            ],
        )
        dup_svg = root / "dup.svg"
        dup_svg_run = run_plot(
            binary,
            ["--parametrized", "--svg", str(dup_svg), "dup.json"],
            cwd=root,
        )
        assert dup_svg_run.returncode == 0, dup_svg_run.stderr
        dup_svg_text = check_parametrized_svg_file(
            dup_svg,
            "p",
            "time_wall_clock",
            [
                {
                    "path": "dup.json",
                    "points": [
                        ("d-one", 1.0, 10.0, 1.0),
                        ("d-two", 1.0, 20.0, 2.0),
                    ],
                }
            ],
            "duplicate parameter svg",
        )
        dup_root = ET.fromstring(dup_svg_text)
        dup_circles = dup_root.findall(
            ".//{http://www.w3.org/2000/svg}circle"
        )
        assert [circle.attrib["cx"] for circle in dup_circles] == [
            "400",
            "400",
        ], [circle.attrib for circle in dup_circles]

        one_sample_doc = make_param_document([
            make_param_result("only", [7.0], "p", "5")
        ])
        (root / "one-sample.json").write_text(
            json.dumps(one_sample_doc), encoding="utf-8"
        )
        one_sample_run = run_plot(
            binary, ["--parametrized", "one-sample.json"], cwd=root
        )
        assert one_sample_run.returncode == 0, one_sample_run.stderr
        _, one_sample_param = split_parametrized_output(one_sample_run.stdout)
        assert one_sample_param == expected_parametrized_text(
            "p",
            "time_wall_clock",
            [
                {
                    "path": "one-sample.json",
                    "points": [("only", 5.0, 7.0, 0.0)],
                }
            ],
        )
        assert "      plot [*...............................]" in one_sample_param
        one_sample_svg = root / "one-sample.svg"
        one_sample_svg_run = run_plot(
            binary,
            ["--parametrized", "--svg", str(one_sample_svg),
             "one-sample.json"],
            cwd=root,
        )
        assert one_sample_svg_run.returncode == 0, one_sample_svg_run.stderr
        one_sample_text = check_parametrized_svg_file(
            one_sample_svg,
            "p",
            "time_wall_clock",
            [
                {
                    "path": "one-sample.json",
                    "points": [("only", 5.0, 7.0, 0.0)],
                }
            ],
            "one sample parametrized svg",
        )
        assert 'width="800" height="290" viewBox="0 0 800 290"' in one_sample_text
        assert (
            '<line x1="400" y1="170" x2="400" y2="170" '
            'stroke="#333333" stroke-width="1"/>'
        ) in one_sample_text
        assert one_sample_text.count(
            '<line x1="395" y1="170" x2="405" y2="170" '
            'stroke="#333333" stroke-width="1"/>'
        ) == 2
        assert (
            '<circle cx="400" cy="170" r="3" fill="#4c72b0"/>'
        ) in one_sample_text

        combo1_doc = make_param_document([
            make_param_result("echo one", [1.0, 2.0, 3.0], "p", "1"),
            make_param_result("echo two", [10.0, 20.0, 30.0], "p", "2"),
        ])
        combo2_doc = make_param_document([
            make_param_result("echo one", [2.0, 4.0, 6.0], "p", "3"),
            make_param_result("echo two", [20.0, 40.0, 60.0], "p", "4"),
        ])
        (root / "combo1.json").write_text(
            json.dumps(combo1_doc), encoding="utf-8"
        )
        (root / "combo2.json").write_text(
            json.dumps(combo2_doc), encoding="utf-8"
        )
        combo_run = run_plot(
            binary,
            ["--comparison", "--parametrized", "combo1.json", "combo2.json"],
            cwd=root,
        )
        assert combo_run.returncode == 0, combo_run.stderr
        assert combo_run.stderr == "", combo_run.stderr
        combo_prefix, combo_param_text = split_parametrized_output(
            combo_run.stdout
        )
        combo_file_part, combo_comp_text, combo_comp_section = (
            split_comparison_output(combo_prefix)
        )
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
        param_svg_run = run_plot(
            binary,
            ["--parametrized", "--svg", str(param_svg),
             "pa.json", "pb.json"],
            cwd=root,
        )
        assert param_svg_run.returncode == 0, param_svg_run.stderr
        assert param_svg_run.stderr == "", param_svg_run.stderr
        assert param_svg_run.stdout == param_two_run.stdout
        param_svg_text = check_parametrized_svg_file(
            param_svg, "p", "time_wall_clock", param_files,
            "two-file parametrized svg",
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
            (line.attrib["x1"], line.attrib["y1"],
             line.attrib["x2"], line.attrib["y2"])
            for line in panel1_lines[1:]
        ] == [
            ("40", "220", "40", "215"),
            ("40", "220", "45", "220"),
            ("40", "215", "45", "215"),
            ("280", "195", "280", "183"),
            ("275", "195", "285", "195"),
            ("275", "183", "285", "183"),
        ]
        assert [
            (line.attrib["x1"], line.attrib["y1"],
             line.attrib["x2"], line.attrib["y2"])
            for line in panel2_lines[1:]
        ] == [
            ("280", "389", "280", "372"),
            ("275", "389", "285", "389"),
            ("275", "372", "285", "372"),
            ("760", "363", "760", "340"),
            ("755", "363", "760", "363"),
            ("755", "340", "760", "340"),
        ]
        panel1_circles = param_groups[0].findall(param_ns + "circle")
        panel2_circles = param_groups[1].findall(param_ns + "circle")
        assert [
            (circle.attrib["cx"], circle.attrib["cy"])
            for circle in panel1_circles
        ] == [("40", "218"), ("280", "189")]
        assert [
            (circle.attrib["cx"], circle.attrib["cy"])
            for circle in panel2_circles
        ] == [("280", "380"), ("760", "352")]
        assert panel1_circles[1].attrib["cx"] == "280"
        assert panel1_circles[1].attrib["cx"] != "760"
        assert panel2_circles[0].attrib["cx"] == "280"
        assert panel2_circles[0].attrib["cx"] != "40"
        assert panel1_circles[1].attrib["cy"] == "189"
        assert panel1_circles[1].attrib["cy"] != "136"

        param_svg_repeat = root / "parametrized-repeat.svg"
        param_svg_repeat_run = run_plot(
            binary,
            ["--parametrized", "--svg", str(param_svg_repeat),
             "pa.json", "pb.json"],
            cwd=root,
        )
        assert param_svg_repeat_run.returncode == 0, (
            param_svg_repeat_run.stderr
        )
        assert param_svg_repeat_run.stdout == param_svg_run.stdout
        assert param_svg_repeat.read_bytes() == param_svg.read_bytes()

        env_param_svg = root / "parametrized-env.svg"
        env_param_svg_run = subprocess.run(
            [
                "env",
                "-i",
                "PATH=/nonexistent",
                str(binary),
                "--parametrized",
                "--svg",
                str(env_param_svg),
                "pa.json",
                "pb.json",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=root,
        )
        assert env_param_svg_run.returncode == 0, env_param_svg_run.stderr
        assert env_param_svg_run.stdout == param_svg_run.stdout
        assert env_param_svg_run.stderr == "", env_param_svg_run.stderr
        assert env_param_svg.read_bytes() == param_svg.read_bytes()
        for locale_env in (
            {"PATH": "/nonexistent", "LC_ALL": "C"},
            {"PATH": "/nonexistent", "LC_ALL": "C.UTF-8", "COLUMNS": "40"},
        ):
            locale_run = subprocess.run(
                [
                    str(binary),
                    "--parametrized",
                    "pa.json",
                    "pb.json",
                ],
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
        (root / special_param_file).write_text(
            json.dumps(special_param_doc), encoding="utf-8"
        )
        special_param_svg = root / "special-parametrized.svg"
        special_param_run = run_plot(
            binary,
            [
                "--parametrized",
                "--svg",
                str(special_param_svg),
                special_param_file,
            ],
            cwd=root,
        )
        assert special_param_run.returncode == 0, special_param_run.stderr
        assert special_param_run.stderr == "", special_param_run.stderr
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
            for element in special_param_root.iter(
                "{http://www.w3.org/2000/svg}text"
            )
        )
        assert "\ufffd" in special_param_joined
        assert special_param_metric in special_param_joined
        assert "p&<\"'\ufffd" in special_param_joined
        assert "esc & <x> \"q\" 's'\ufffd" in special_param_joined

        multi_param_doc = make_param_document([
            make_param_result("multi", [1.0, 2.0], "p", "1")
        ])
        multi_param_doc["results"][0]["parameters"]["q"] = {
            "value": "2"
        }
        (root / "multi-param.json").write_text(
            json.dumps(multi_param_doc), encoding="utf-8"
        )
        multi_param_run = run_plot(
            binary, ["multi-param.json"], cwd=root
        )
        assert multi_param_run.returncode == 0, multi_param_run.stderr
        assert multi_param_run.stderr == "", multi_param_run.stderr
        assert "Parametrized" not in multi_param_run.stdout
        multi_param_sections = parse_output(multi_param_run.stdout)
        assert len(multi_param_sections) == 1
        check_section(
            multi_param_sections[0],
            "multi-param.json",
            "hyperfine 2.0.0",
            "time_wall_clock",
            ["multi"],
            {"multi": [1.0, 2.0]},
            "multi parameter default summary",
        )
        multi_param_fail = run_plot(
            binary, ["--parametrized", "multi-param.json"], cwd=root
        )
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
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            },
                        }
                        for value in (9.0, 10.0, 11.0)
                    ],
                }
            ],
            metric="memory_peak_resident",
        )
        (root / "param-mem.json").write_text(
            json.dumps(param_mem_doc), encoding="utf-8"
        )
        explicit_param_metric_run = run_plot(
            binary,
            [
                "--parametrized",
                "--metric",
                "time_wall_clock",
                "pa.json",
                "param-mem.json",
            ],
            cwd=root,
        )
        assert explicit_param_metric_run.returncode == 0, (
            explicit_param_metric_run.stderr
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
            "err-array.json": make_param_document([
                {
                    "command": "a",
                    "parameters": [],
                    "measurements": [raw_param_ok],
                }
            ]),
            "err-zero.json": make_param_document([
                {
                    "command": "a",
                    "parameters": {},
                    "measurements": [raw_param_ok],
                }
            ]),
            "err-multi.json": make_param_document([
                {
                    "command": "a",
                    "parameters": {
                        "p": {"value": "1"},
                        "q": {"value": "2"},
                    },
                    "measurements": [raw_param_ok],
                }
            ]),
            "err-missing-value.json": make_param_document([
                {
                    "command": "a",
                    "parameters": {"p": {}},
                    "measurements": [raw_param_ok],
                }
            ]),
            "err-bad-value-object.json": make_param_document([
                {
                    "command": "a",
                    "parameters": {"p": 2},
                    "measurements": [raw_param_ok],
                }
            ]),
            "err-nonnumeric.json": make_param_document([
                {
                    "command": "a",
                    "parameters": {"p": {"value": "fast"}},
                    "measurements": [raw_param_ok],
                }
            ]),
            "err-whitespace.json": make_param_document([
                {
                    "command": "a",
                    "parameters": {"p": {"value": " 1"}},
                    "measurements": [raw_param_ok],
                }
            ]),
            "err-nan.json": make_param_document([
                {
                    "command": "a",
                    "parameters": {"p": {"value": "NaN"}},
                    "measurements": [raw_param_ok],
                }
            ]),
            "err-inf.json": make_param_document([
                {
                    "command": "a",
                    "parameters": {"p": {"value": "Inf"}},
                    "measurements": [raw_param_ok],
                }
            ]),
            "err-overflow.json": make_param_document([
                {
                    "command": "a",
                    "parameters": {"p": {"value": "1e999"}},
                    "measurements": [raw_param_ok],
                }
            ]),
            "err-mismatch-within.json": make_param_document([
                make_param_result("a", [9.0, 10.0, 11.0], "p", "1"),
                make_param_result("b", [18.0, 20.0, 22.0], "q", "2"),
            ]),
            "err-mismatch-file.json": make_param_document([
                make_param_result("c", [9.0, 10.0, 11.0], "q", "1")
            ]),
            "err-metric.json": make_param_document(
                [
                    {
                        "command": "mem",
                        "parameters": {"p": {"value": "1"}},
                        "measurements": [
                            {
                                "memory_peak_resident": {
                                    "value": value
                                }
                            }
                            for value in (1024.0, 2048.0, 3072.0)
                        ],
                    }
                ],
                metric="memory_peak_resident",
            ),
        }
        for name, document in error_docs.items():
            (root / name).write_text(
                json.dumps(document), encoding="utf-8"
            )
        error_param_cases = [
            ("err-missing.json", "missing-parameters", ["err-missing.json"],
             "missing required field 'parameters'"),
            ("err-array.json", "non-object-parameters", ["err-array.json"],
             "must be an object"),
            ("err-zero.json", "zero-parameters", ["err-zero.json"],
             "exactly one parameter"),
            ("err-multi.json", "multiple-parameters", ["err-multi.json"],
             "exactly one parameter"),
            ("err-missing-value.json", "missing-value",
             ["err-missing-value.json"], "missing field 'value'"),
            ("err-bad-value-object.json", "bad-value-object",
             ["err-bad-value-object.json"], "must be an object"),
            ("err-nonnumeric.json", "nonnumeric-string",
             ["err-nonnumeric.json"], "finite decimal number"),
            ("err-whitespace.json", "whitespace-string",
             ["err-whitespace.json"], "finite decimal number"),
            ("err-nan.json", "nan-string", ["err-nan.json"],
             "finite decimal number"),
            ("err-inf.json", "inf-string", ["err-inf.json"],
             "finite decimal number"),
            ("err-overflow.json", "overflow-string",
             ["err-overflow.json"], "finite decimal number"),
            ("err-mismatch-within.json", "parameter-name-mismatch-result",
             ["err-mismatch-within.json"], "parameter name"),
            ("err-mismatch-file.json", "parameter-name-mismatch-file",
             ["pa.json", "err-mismatch-file.json"], "parameter name"),
            ("err-metric.json", "parametrized-metric-mismatch",
             ["pa.json", "err-metric.json"], "different metrics"),
        ]
        for index, (_, label, args, expected) in enumerate(error_param_cases):
            failed = run_plot(
                binary, ["--parametrized", *args], cwd=root
            )
            assert failed.returncode == 1, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert "Error:" in failed.stderr, (label, failed.stderr)
            assert expected in failed.stderr, (label, expected, failed.stderr)
            target = root / ("param-error-%d.svg" % index)
            failed_svg = run_plot(
                binary,
                ["--parametrized", "--svg", str(target), *args],
                cwd=root,
            )
            assert failed_svg.returncode == 1, (label, failed_svg.returncode)
            assert failed_svg.stdout == "", (label, failed_svg.stdout)
            assert "Error:" in failed_svg.stderr, (label, failed_svg.stderr)
            assert expected in failed_svg.stderr, (
                label,
                expected,
                failed_svg.stderr,
            )
            assert not target.exists(), (label, target)

        param_option_failures = (
            (["--parametrized", "--parametrized", "pa.json"],
             "parametrized duplicate", None),
            (["--parametrized"], "parametrized zero files", None),
            (["--parametrized", "--svg", str(root / "param-zero.svg")],
             "parametrized svg zero files", root / "param-zero.svg"),
            (["--parametrized", "--histogram", "--svg",
              str(root / "param-hist.svg"), "pa.json"],
             "parametrized histogram svg", root / "param-hist.svg"),
            (["--parametrized", "--progression", "--svg",
              str(root / "param-prog.svg"), "pa.json"],
             "parametrized progression svg", root / "param-prog.svg"),
            (["--parametrized", "--whisker", "--svg",
              str(root / "param-whisk.svg"), "pa.json"],
             "parametrized whisker svg", root / "param-whisk.svg"),
            (["--parametrized", "--comparison", "--svg",
              str(root / "param-comp.svg"), "pa.json", "pa.json"],
             "parametrized comparison svg", root / "param-comp.svg"),
            (["--parametrized", "--bins", "3", "pa.json"],
             "parametrized bins", None),
            (["--parametrized", "--svg", str(root / "param-bins.svg"),
              "--bins", "3", "pa.json"],
             "parametrized svg bins", root / "param-bins.svg"),
            (["--parametrized", "--svg", "-", "pa.json"],
             "parametrized svg dash", None),
            (["--parametrized", "--svg=-", "pa.json"],
             "parametrized svg equals dash", None),
            (["--parametrized", "--moving-average-width", "3", "pa.json"],
             "parametrized width requires progression", None),
            (["--parametrized", "--no-moving-average", "pa.json"],
             "parametrized no-moving-average requires progression", None),
        )
        for args, label, target in param_option_failures:
            failed = run_plot(binary, args, cwd=root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert "error:" in failed.stderr, (label, failed.stderr)
            assert "Usage:" in failed.stderr, (label, failed.stderr)
            if target is not None:
                assert not target.exists(), (label, target)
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
        for name, html_prefix, svg_prefix, inputs, expected_title, label in (
            html_chart_cases
        ):
            svg_path = root / ("html-%s.svg" % name)
            html_path = root / ("html-%s.html" % name)
            svg_run = run_plot(
                binary, [*svg_prefix, str(svg_path), *inputs], cwd=root
            )
            assert svg_run.returncode == 0, (label, svg_run.stderr)
            assert svg_run.stderr == "", (label, svg_run.stderr)
            html_run = run_plot(
                binary, [*html_prefix, str(html_path), *inputs], cwd=root
            )
            assert html_run.returncode == 0, (label, html_run.stderr)
            assert html_run.stderr == "", (label, html_run.stderr)
            assert html_run.stdout == svg_run.stdout, label
            assert html_path.is_file(), label
            check_html_file(html_path, svg_path, expected_title, label)
            html_repeat = root / ("html-%s-repeat.html" % name)
            repeat_run = run_plot(
                binary, [*html_prefix, str(html_repeat), *inputs], cwd=root
            )
            assert repeat_run.returncode == 0, (label, repeat_run.stderr)
            assert repeat_run.stdout == html_run.stdout, label
            assert html_repeat.read_bytes() == html_path.read_bytes(), label
            env_html = root / ("html-%s-env.html" % name)
            env_run = subprocess.run(
                [
                    "env",
                    "-i",
                    "PATH=/nonexistent",
                    str(binary),
                    *html_prefix,
                    str(env_html),
                    *inputs,
                ],
                capture_output=True,
                text=True,
                timeout=10,
                cwd=root,
            )
            assert env_run.returncode == 0, (label, env_run.stderr)
            assert env_run.stderr == "", (label, env_run.stderr)
            assert env_run.stdout == html_run.stdout, label
            assert env_html.read_bytes() == html_path.read_bytes(), label

        html_bins_svg = root / "html-bins.svg"
        html_bins_path = root / "html-bins.html"
        html_bins_svg_run = run_plot(
            binary,
            ["--bins=3", "--svg=" + str(html_bins_svg), str(hyperfine_path)],
            cwd=root,
        )
        assert html_bins_svg_run.returncode == 0, html_bins_svg_run.stderr
        html_bins_run = run_plot(
            binary,
            ["--bins=3", "--html=" + str(html_bins_path), str(hyperfine_path)],
            cwd=root,
        )
        assert html_bins_run.returncode == 0, html_bins_run.stderr
        assert html_bins_run.stderr == "", html_bins_run.stderr
        assert html_bins_run.stdout == html_bins_svg_run.stdout, (
            html_bins_run.stdout,
            html_bins_svg_run.stdout,
        )
        check_html_file(
            html_bins_path,
            html_bins_svg,
            "hyperfart-plot histogram: time_wall_clock",
            "html bins=3",
        )

        special_html_svg = root / "special-metric.svg"
        special_html_path = root / "special-metric.html"
        special_svg_run = run_plot(
            binary,
            ["--svg", str(special_html_svg), special_param_file],
            cwd=root,
        )
        assert special_svg_run.returncode == 0, special_svg_run.stderr
        special_html_run = run_plot(
            binary,
            ["--html", str(special_html_path), special_param_file],
            cwd=root,
        )
        assert special_html_run.returncode == 0, special_html_run.stderr
        assert special_html_run.stdout == special_svg_run.stdout
        check_html_file(
            special_html_path,
            special_html_svg,
            "hyperfart-plot histogram: metric&amp;&lt;m&gt;",
            "special metric html title",
        )
        print("ok: self-contained deterministic HTML charts")

        html_error_cases = (
            (["--html", str(root / "dup1.html"), "--html",
              str(root / "dup2.html"), str(hyperfine_path)],
             "html duplicate", root / "dup1.html"),
            (["--html"], "html missing value", None),
            (["--html=", str(hyperfine_path)], "html empty value", None),
            (["--html", "-", str(hyperfine_path)], "html dash", None),
            (["--html=-", str(hyperfine_path)], "html equals dash", None),
            (["--svg", str(root / "both-svg.svg"), "--html",
              str(root / "both.html"), str(hyperfine_path)],
             "html svg combined", root / "both.html"),
            (["--html", str(root / "sel1.html"), "--histogram",
              "--progression", str(hyperfine_path)],
             "html histogram progression conflict", root / "sel1.html"),
            (["--html", str(root / "sel2.html"), "--progression",
              "--whisker", str(hyperfine_path)],
             "html progression whisker conflict", root / "sel2.html"),
            (["--bins", "3", "--progression", "--html",
              str(root / "bins-prog.html"), str(hyperfine_path)],
             "html progression bins", root / "bins-prog.html"),
            (["--bins", "3", "--whisker", "--html",
              str(root / "bins-whisk.html"), str(whisker_path)],
             "html whisker bins", root / "bins-whisk.html"),
            (["--bins", "3", "--comparison", "--html",
              str(root / "bins-comp.html"), "c1.json", "c2.json"],
             "html comparison bins", root / "bins-comp.html"),
            (["--bins", "3", "--parametrized", "--html",
              str(root / "bins-param.html"), "pa.json", "pb.json"],
             "html parametrized bins", root / "bins-param.html"),
            (["--html", str(root / "zero-hist.html")],
             "html histogram zero files", root / "zero-hist.html"),
            (["--histogram", "--html", str(root / "zero-hist2.html")],
             "html explicit histogram zero files", root / "zero-hist2.html"),
            (["--histogram", "--html", str(root / "multi-hist.html"),
              str(hyperfine_path), str(hyperfart_path)],
             "html histogram multiple files", root / "multi-hist.html"),
            (["--progression", "--html", str(root / "zero-prog.html")],
             "html progression zero files", root / "zero-prog.html"),
            (["--progression", "--html", str(root / "multi-prog.html"),
              str(hyperfine_path), str(hyperfart_path)],
             "html progression multiple files", root / "multi-prog.html"),
            (["--whisker", "--html", str(root / "zero-whisk.html")],
             "html whisker zero files", root / "zero-whisk.html"),
            (["--whisker", "--html", str(root / "multi-whisk.html"),
              str(hyperfine_path), str(hyperfart_path)],
             "html whisker multiple files", root / "multi-whisk.html"),
            (["--comparison", "--html", str(root / "zero-comp.html")],
             "html comparison zero files", root / "zero-comp.html"),
            (["--parametrized", "--html", str(root / "zero-param.html")],
             "html parametrized zero files", root / "zero-param.html"),
        )
        for args, label, target in html_error_cases:
            failed = run_plot(binary, args, cwd=root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert "error:" in failed.stderr, (label, failed.stderr)
            assert "Usage:" in failed.stderr, (label, failed.stderr)
            if target is not None:
                assert not target.exists(), (label, target)
        assert not (root / "-").exists()
        assert not (root / "both-svg.svg").exists()
        print("ok: HTML option and input errors exit 2")

        unwritable_html = root / "missing-dir" / "out.html"
        unwritable_html_run = run_plot(
            binary, ["--html", str(unwritable_html), str(hyperfine_path)],
            cwd=root,
        )
        assert unwritable_html_run.returncode == 1, (
            unwritable_html_run.returncode
        )
        assert unwritable_html_run.stdout == "", unwritable_html_run.stdout
        assert "Error:" in unwritable_html_run.stderr, (
            unwritable_html_run.stderr
        )
        assert not unwritable_html.exists()
        invalid_html = root / "invalid-input.html"
        invalid_html_run = run_plot(
            binary,
            ["--html", str(invalid_html), str(root / "missing.json")],
            cwd=root,
        )
        assert invalid_html_run.returncode == 1, invalid_html_run.returncode
        assert invalid_html_run.stdout == "", invalid_html_run.stdout
        assert "Error:" in invalid_html_run.stderr, invalid_html_run.stderr
        assert not invalid_html.exists()
        invalid_param_html = root / "invalid-param.html"
        invalid_param_html_run = run_plot(
            binary,
            ["--parametrized", "--html", str(invalid_param_html),
             "pa.json", "err-metric.json"],
            cwd=root,
        )
        assert invalid_param_html_run.returncode == 1, (
            invalid_param_html_run.returncode
        )
        assert invalid_param_html_run.stdout == "", (
            invalid_param_html_run.stdout
        )
        assert "Error:" in invalid_param_html_run.stderr, (
            invalid_param_html_run.stderr
        )
        assert not invalid_param_html.exists()
        print("ok: HTML write and input errors exit 1 without partial output")

        named_commands = ["raw-one", "raw-two"]
        named_display = ["alpha task", "beta task"]
        named_values = {
            "raw-one": [1.0, 3.0],
            "raw-two": [2.0, 4.0],
        }
        named_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": command,
                    "name": named_display[index],
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in named_values[command]
                    ],
                }
                for index, command in enumerate(named_commands)
            ],
        }
        named_path = root / "named.json"
        named_path.write_text(json.dumps(named_doc), encoding="utf-8")
        named_other_values = {
            "other-one": [2.0, 4.0],
            "other-two": [4.0, 8.0],
        }
        named_other_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": command,
                    "name": named_display[index],
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in named_other_values[command]
                    ],
                }
                for index, command in enumerate(["other-one", "other-two"])
            ],
        }
        (root / "named-other.json").write_text(
            json.dumps(named_other_doc), encoding="utf-8"
        )
        named_mismatch_doc = json.loads(json.dumps(named_doc))
        named_mismatch_doc["results"][1]["name"] = "gamma task"
        (root / "named-mismatch.json").write_text(
            json.dumps(named_mismatch_doc), encoding="utf-8"
        )

        named_charts_run = run_plot(
            binary,
            ["--histogram", "--progression", "--whisker", "named.json"],
            cwd=root,
        )
        assert named_charts_run.returncode == 0, named_charts_run.stderr
        assert named_charts_run.stderr == "", named_charts_run.stderr
        named_sections = parse_output(named_charts_run.stdout)
        assert len(named_sections) == 1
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
        assert [
            command["command"] for command in named_sections[0]["commands"]
        ] == named_display
        named_charts_repeat = run_plot(
            binary,
            ["--histogram", "--progression", "--whisker", "named.json"],
            cwd=root,
        )
        assert named_charts_repeat.returncode == 0, named_charts_repeat.stderr
        assert named_charts_repeat.stdout == named_charts_run.stdout

        named_hist_svg = root / "named-hist.svg"
        named_hist_svg_run = run_plot(
            binary,
            ["--svg", str(named_hist_svg), "named.json"],
            cwd=root,
        )
        assert named_hist_svg_run.returncode == 0, named_hist_svg_run.stderr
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
        named_hist_svg_repeat_run = run_plot(
            binary,
            ["--svg", str(named_hist_svg_repeat), "named.json"],
            cwd=root,
        )
        assert named_hist_svg_repeat_run.returncode == 0, (
            named_hist_svg_repeat_run.stderr
        )
        assert named_hist_svg_repeat.read_bytes() == named_hist_svg.read_bytes()

        named_hist_html = root / "named-hist.html"
        named_hist_html_run = run_plot(
            binary,
            ["--html", str(named_hist_html), "named.json"],
            cwd=root,
        )
        assert named_hist_html_run.returncode == 0, named_hist_html_run.stderr
        check_html_file(
            named_hist_html,
            named_hist_svg,
            "hyperfart-plot histogram: time_wall_clock",
            "named histogram html",
        )
        named_hist_html_repeat = root / "named-hist-repeat.html"
        named_hist_html_repeat_run = run_plot(
            binary,
            ["--html", str(named_hist_html_repeat), "named.json"],
            cwd=root,
        )
        assert named_hist_html_repeat_run.returncode == 0, (
            named_hist_html_repeat_run.stderr
        )
        assert named_hist_html_repeat.read_bytes() == named_hist_html.read_bytes()

        named_prog_svg = root / "named-prog.svg"
        named_prog_svg_run = run_plot(
            binary,
            ["--progression", "--svg", str(named_prog_svg), "named.json"],
            cwd=root,
        )
        assert named_prog_svg_run.returncode == 0, named_prog_svg_run.stderr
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
        named_whisk_svg_run = run_plot(
            binary,
            ["--whisker", "--svg", str(named_whisk_svg), "named.json"],
            cwd=root,
        )
        assert named_whisk_svg_run.returncode == 0, named_whisk_svg_run.stderr
        check_whisker_svg(
            named_whisk_svg,
            "time_wall_clock",
            named_commands,
            named_values,
            "named whisker svg",
            display_commands=named_display,
        )

        named_comp_run = run_plot(
            binary,
            ["--comparison", "named.json", "named-other.json"],
            cwd=root,
        )
        assert named_comp_run.returncode == 0, named_comp_run.stderr
        assert named_comp_run.stderr == "", named_comp_run.stderr
        _, _, named_comp_section = split_comparison_output(
            named_comp_run.stdout
        )
        check_comparison_section(
            named_comp_section,
            "time_wall_clock",
            named_display,
            ["named.json", "named-other.json"],
            [[2.0, 3.0], [3.0, 6.0]],
            "named comparison section",
        )
        named_comp_svg = root / "named-comparison.svg"
        named_comp_svg_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(named_comp_svg),
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert named_comp_svg_run.returncode == 0, named_comp_svg_run.stderr
        check_comparison_svg_file(
            named_comp_svg,
            "time_wall_clock",
            named_display,
            ["named.json", "named-other.json"],
            [[2.0, 3.0], [3.0, 6.0]],
            "named comparison svg",
        )

        named_param_doc = make_param_document([
            {
                **make_param_result("param-raw", [1.0, 2.0, 3.0], "p", "1"),
                "name": "param display",
            }
        ])
        (root / "named-param.json").write_text(
            json.dumps(named_param_doc), encoding="utf-8"
        )
        named_param_run = run_plot(
            binary, ["--parametrized", "named-param.json"], cwd=root
        )
        assert named_param_run.returncode == 0, named_param_run.stderr
        named_param_file_part, named_param_text = split_parametrized_output(
            named_param_run.stdout
        )
        named_param_sections = parse_output(named_param_file_part)
        assert len(named_param_sections) == 1
        assert len(named_param_sections[0]["commands"]) == 1
        assert named_param_sections[0]["commands"][0]["command"] == (
            "param display"
        )
        assert parse_int(
            named_param_sections[0]["commands"][0]["fields"], "Count"
        ) == 3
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
        named_param_svg_run = run_plot(
            binary,
            [
                "--parametrized",
                "--svg",
                str(named_param_svg),
                "named-param.json",
            ],
            cwd=root,
        )
        assert named_param_svg_run.returncode == 0, (
            named_param_svg_run.stderr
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
            [
                "--comparison",
                "--svg",
                str(named_mismatch_target),
                "named.json",
                "named-mismatch.json",
            ],
            cwd=root,
        )
        assert named_mismatch_run.returncode == 1, named_mismatch_run.returncode
        assert named_mismatch_run.stdout == "", named_mismatch_run.stdout
        assert "Error:" in named_mismatch_run.stderr, named_mismatch_run.stderr
        assert "command list mismatch" in named_mismatch_run.stderr, (
            named_mismatch_run.stderr
        )
        assert not named_mismatch_target.exists(), named_mismatch_target
        print(
            "ok: result name drives terminal headings, chart labels, and "
            "comparison matching"
        )

        labels_hist_run = run_plot(
            binary,
            ["--histogram", "--labels", "A,B", "named.json"],
            cwd=root,
        )
        assert labels_hist_run.returncode == 0, labels_hist_run.stderr
        assert labels_hist_run.stderr == "", labels_hist_run.stderr
        assert (
            "  Histogram for Command 1: A (bins=10, samples=2):\n"
            in labels_hist_run.stdout
        )
        assert (
            "  Histogram for Command 2: B (bins=10, samples=2):\n"
            in labels_hist_run.stdout
        )
        assert "Command 1: alpha task\n" in labels_hist_run.stdout
        assert "Command 2: beta task\n" in labels_hist_run.stdout
        labels_hist_sections = parse_output(labels_hist_run.stdout)
        assert (
            labels_hist_sections[0]["commands"][0]["histogram"]["label"]
            == "A"
        )
        assert (
            labels_hist_sections[0]["commands"][1]["histogram"]["label"]
            == "B"
        )
        labels_hist_eq_run = run_plot(
            binary,
            ["--labels=A,B", "--histogram", "named.json"],
            cwd=root,
        )
        assert labels_hist_eq_run.returncode == 0, labels_hist_eq_run.stderr
        assert labels_hist_eq_run.stdout == labels_hist_run.stdout
        labels_hist_repeat = run_plot(
            binary,
            ["--histogram", "--labels", "A,B", "named.json"],
            cwd=root,
        )
        assert labels_hist_repeat.returncode == 0, labels_hist_repeat.stderr
        assert labels_hist_repeat.stdout == labels_hist_run.stdout

        labels_whisk_run = run_plot(
            binary,
            ["--whisker", "--labels", "A,B", "named.json"],
            cwd=root,
        )
        assert labels_whisk_run.returncode == 0, labels_whisk_run.stderr
        assert labels_whisk_run.stderr == "", labels_whisk_run.stderr
        assert (
            "  Whisker for Command 1: A (samples=2):\n"
            in labels_whisk_run.stdout
        )
        assert (
            "  Whisker for Command 2: B (samples=2):\n"
            in labels_whisk_run.stdout
        )
        assert "Command 1: alpha task\n" in labels_whisk_run.stdout
        assert "Command 2: beta task\n" in labels_whisk_run.stdout
        labels_whisk_sections = parse_output(labels_whisk_run.stdout)
        assert (
            labels_whisk_sections[0]["commands"][0]["whisker"]["label"] == "A"
        )
        assert (
            labels_whisk_sections[0]["commands"][1]["whisker"]["label"] == "B"
        )

        labels_space_run = run_plot(
            binary,
            ["--histogram", "--labels", "A, B", "named.json"],
            cwd=root,
        )
        assert labels_space_run.returncode == 0, labels_space_run.stderr
        assert "  Histogram for Command 1: A (bins=10, samples=2):\n" in (
            labels_space_run.stdout
        )
        assert "  Histogram for Command 2:  B (bins=10, samples=2):\n" in (
            labels_space_run.stdout
        )
        labels_distinct_space_run = run_plot(
            binary,
            ["--histogram", "--labels", "A, A", "named.json"],
            cwd=root,
        )
        assert labels_distinct_space_run.returncode == 0, (
            labels_distinct_space_run.stderr
        )
        assert "  Histogram for Command 1: A (bins=10, samples=2):\n" in (
            labels_distinct_space_run.stdout
        )
        assert "  Histogram for Command 2:  A (bins=10, samples=2):\n" in (
            labels_distinct_space_run.stdout
        )

        labels_hist_svg = root / "labels-hist.svg"
        labels_hist_svg_run = run_plot(
            binary,
            [
                "--labels",
                "A,B",
                "--svg",
                str(labels_hist_svg),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_hist_svg_run.returncode == 0, (
            labels_hist_svg_run.stderr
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
        labels_hist_svg_run2 = run_plot(
            binary,
            [
                "--labels=A,B",
                "--svg",
                str(labels_hist_svg),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_hist_svg_run2.returncode == 0, (
            labels_hist_svg_run2.stderr
        )
        assert labels_hist_svg.read_bytes() == labels_hist_svg_bytes
        labels_hist_html = root / "labels-hist.html"
        labels_hist_html_run = run_plot(
            binary,
            [
                "--labels",
                "A,B",
                "--html",
                str(labels_hist_html),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_hist_html_run.returncode == 0, (
            labels_hist_html_run.stderr
        )
        check_html_file(
            labels_hist_html,
            labels_hist_svg,
            "hyperfart-plot histogram: time_wall_clock",
            "labels histogram html",
        )
        labels_hist_html_bytes = labels_hist_html.read_bytes()
        labels_hist_html_run2 = run_plot(
            binary,
            [
                "--labels=A,B",
                "--html",
                str(labels_hist_html),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_hist_html_run2.returncode == 0, (
            labels_hist_html_run2.stderr
        )
        assert labels_hist_html.read_bytes() == labels_hist_html_bytes

        labels_special_svg = root / "labels-special-hist.svg"
        labels_special_run = run_plot(
            binary,
            [
                "--labels",
                "A & <B>,C",
                "--svg",
                str(labels_special_svg),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_special_run.returncode == 0, (
            labels_special_run.stderr
        )
        labels_special_text = labels_special_svg.read_text(encoding="utf-8")
        assert (
            "Command 1: A &amp; &lt;B&gt;</text>" in labels_special_text
        )
        assert "A & <B>" not in labels_special_text
        labels_special_html = root / "labels-special-hist.html"
        labels_special_html_run = run_plot(
            binary,
            [
                "--labels",
                "A & <B>,C",
                "--html",
                str(labels_special_html),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_special_html_run.returncode == 0, (
            labels_special_html_run.stderr
        )
        check_html_file(
            labels_special_html,
            labels_special_svg,
            "hyperfart-plot histogram: time_wall_clock",
            "labels special histogram html",
        )
        labels_special_terminal = run_plot(
            binary,
            ["--histogram", "--labels", "A & <B>,C", "named.json"],
            cwd=root,
        )
        assert labels_special_terminal.returncode == 0, (
            labels_special_terminal.stderr
        )
        assert (
            "  Histogram for Command 1: A & <B> (bins=10, samples=2):\n"
            in labels_special_terminal.stdout
        )

        labels_whisk_svg = root / "labels-whisk.svg"
        labels_whisk_svg_run = run_plot(
            binary,
            [
                "--whisker",
                "--labels=A,B",
                "--svg",
                str(labels_whisk_svg),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_whisk_svg_run.returncode == 0, (
            labels_whisk_svg_run.stderr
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
        labels_whisk_svg_run2 = run_plot(
            binary,
            [
                "--whisker",
                "--labels",
                "A,B",
                "--svg",
                str(labels_whisk_svg),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_whisk_svg_run2.returncode == 0, (
            labels_whisk_svg_run2.stderr
        )
        assert labels_whisk_svg.read_bytes() == labels_whisk_svg_bytes
        labels_whisk_html = root / "labels-whisk.html"
        labels_whisk_html_run = run_plot(
            binary,
            [
                "--whisker",
                "--labels",
                "A,B",
                "--html",
                str(labels_whisk_html),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_whisk_html_run.returncode == 0, (
            labels_whisk_html_run.stderr
        )
        check_html_file(
            labels_whisk_html,
            labels_whisk_svg,
            "hyperfart-plot whisker: time_wall_clock",
            "labels whisker html",
        )
        labels_whisk_html_bytes = labels_whisk_html.read_bytes()
        labels_whisk_html_run2 = run_plot(
            binary,
            [
                "--whisker",
                "--labels=A,B",
                "--html",
                str(labels_whisk_html),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_whisk_html_run2.returncode == 0, (
            labels_whisk_html_run2.stderr
        )
        assert labels_whisk_html.read_bytes() == labels_whisk_html_bytes
        labels_whisk_special_svg = root / "labels-special-whisk.svg"
        labels_whisk_special_run = run_plot(
            binary,
            [
                "--whisker",
                "--labels",
                "A & <B>,C",
                "--svg",
                str(labels_whisk_special_svg),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_whisk_special_run.returncode == 0, (
            labels_whisk_special_run.stderr
        )
        assert (
            "Command 1: A &amp; &lt;B&gt;</text>"
            in labels_whisk_special_svg.read_text(encoding="utf-8")
        )

        labels_sort_values = {
            "slow-raw": [10.0, 20.0, 30.0],
            "fast-raw": [1.0, 2.0, 3.0],
        }
        labels_sort_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "slow-raw",
                    "name": "slow name",
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in labels_sort_values["slow-raw"]
                    ],
                },
                {
                    "command": "fast-raw",
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in labels_sort_values["fast-raw"]
                    ],
                },
            ],
        }
        (root / "labels-sort.json").write_text(
            json.dumps(labels_sort_doc), encoding="utf-8"
        )
        labels_sort_terminal = run_plot(
            binary,
            [
                "--whisker",
                "--sort-by",
                "median",
                "--labels",
                "SLOW,FAST",
                "labels-sort.json",
            ],
            cwd=root,
        )
        assert labels_sort_terminal.returncode == 0, (
            labels_sort_terminal.stderr
        )
        assert (
            "  Whisker for Command 2: FAST (samples=3):\n"
            in labels_sort_terminal.stdout
        )
        assert (
            "  Whisker for Command 1: SLOW (samples=3):\n"
            in labels_sort_terminal.stdout
        )
        assert labels_sort_terminal.stdout.index(
            "  Whisker for Command 2: FAST (samples=3):\n"
        ) < labels_sort_terminal.stdout.index(
            "  Whisker for Command 1: SLOW (samples=3):\n"
        )
        assert "Command 1: slow name\n" in labels_sort_terminal.stdout
        assert "Command 2: fast-raw\n" in labels_sort_terminal.stdout
        labels_sort_svg = root / "labels-sort-whisker.svg"
        labels_sort_svg_run = run_plot(
            binary,
            [
                "--whisker",
                "--sort-by",
                "median",
                "--labels",
                "SLOW,FAST",
                "--svg",
                str(labels_sort_svg),
                "labels-sort.json",
            ],
            cwd=root,
        )
        assert labels_sort_svg_run.returncode == 0, (
            labels_sort_svg_run.stderr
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
        labels_sort_html_run = run_plot(
            binary,
            [
                "--whisker",
                "--sort-by",
                "median",
                "--labels",
                "SLOW,FAST",
                "--html",
                str(labels_sort_html),
                "labels-sort.json",
            ],
            cwd=root,
        )
        assert labels_sort_html_run.returncode == 0, (
            labels_sort_html_run.stderr
        )
        check_html_file(
            labels_sort_html,
            labels_sort_svg,
            "hyperfart-plot whisker: time_wall_clock",
            "labels sorted whisker html",
        )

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

        labels_log_plain = run_plot(
            binary,
            ["--histogram", "--log-count", "named.json"],
            cwd=root,
        )
        labels_log_labeled = run_plot(
            binary,
            [
                "--histogram",
                "--log-count",
                "--labels",
                "A,B",
                "named.json",
            ],
            cwd=root,
        )
        assert labels_log_labeled.returncode == 0, labels_log_labeled.stderr
        assert replace_label_headers(
            labels_log_labeled.stdout, ["A", "B"]
        ) == labels_log_plain.stdout
        labels_log_sections = parse_output(labels_log_labeled.stdout)
        labels_log_plain_sections = parse_output(labels_log_plain.stdout)
        for index in range(2):
            assert labels_log_sections[0]["commands"][index]["histogram"][
                "rows"
            ] == labels_log_plain_sections[0]["commands"][index][
                "histogram"
            ]["rows"]

        labels_title_plain_svg = root / "labels-title-plain.svg"
        labels_title_svg = root / "labels-title.svg"
        labels_title_plain_run = run_plot(
            binary,
            [
                "--histogram",
                "--title",
                "Label Title",
                "--svg",
                str(labels_title_plain_svg),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_title_plain_run.returncode == 0, (
            labels_title_plain_run.stderr
        )
        labels_title_run = run_plot(
            binary,
            [
                "--histogram",
                "--title",
                "Label Title",
                "--labels",
                "A,B",
                "--svg",
                str(labels_title_svg),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_title_run.returncode == 0, labels_title_run.stderr
        labels_title_text = labels_title_svg.read_text(encoding="utf-8")
        labels_title_plain_text = labels_title_plain_svg.read_text(
            encoding="utf-8"
        )
        assert "<title>Label Title</title>" in labels_title_text
        assert (
            labels_title_text.replace(
                "Command 1: A</text>", "Command 1: alpha task</text>"
            ).replace(
                "Command 2: B</text>", "Command 2: beta task</text>"
            )
            == labels_title_plain_text
        )

        labels_bounds_plain_run = run_plot(
            binary,
            [
                "--histogram",
                "--bins",
                "3",
                "--min",
                "0",
                "--max",
                "5",
                "named.json",
            ],
            cwd=root,
        )
        labels_bounds_run = run_plot(
            binary,
            [
                "--histogram",
                "--bins",
                "3",
                "--min",
                "0",
                "--max",
                "5",
                "--labels",
                "A,B",
                "named.json",
            ],
            cwd=root,
        )
        assert labels_bounds_run.returncode == 0, labels_bounds_run.stderr
        assert replace_label_headers(
            labels_bounds_run.stdout, ["A", "B"]
        ) == labels_bounds_plain_run.stdout
        labels_bounds_svg_plain = root / "labels-bounds-plain.svg"
        labels_bounds_svg = root / "labels-bounds.svg"
        labels_bounds_svg_plain_run = run_plot(
            binary,
            [
                "--bins",
                "3",
                "--min",
                "0",
                "--max",
                "5",
                "--svg",
                str(labels_bounds_svg_plain),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_bounds_svg_plain_run.returncode == 0, (
            labels_bounds_svg_plain_run.stderr
        )
        labels_bounds_svg_run = run_plot(
            binary,
            [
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
                "named.json",
            ],
            cwd=root,
        )
        assert labels_bounds_svg_run.returncode == 0, (
            labels_bounds_svg_run.stderr
        )
        assert labels_bounds_svg.read_text(encoding="utf-8").replace(
            "Command 1: A</text>", "Command 1: alpha task</text>"
        ).replace(
            "Command 2: B</text>", "Command 2: beta task</text>"
        ) == labels_bounds_svg_plain.read_text(encoding="utf-8")

        labels_prog_plain = run_plot(
            binary,
            ["--histogram", "--progression", "named.json"],
            cwd=root,
        )
        labels_prog_labeled = run_plot(
            binary,
            [
                "--histogram",
                "--progression",
                "--labels",
                "A,B",
                "named.json",
            ],
            cwd=root,
        )
        assert labels_prog_labeled.returncode == 0, labels_prog_labeled.stderr
        assert replace_label_headers(
            labels_prog_labeled.stdout, ["A", "B"]
        ) == labels_prog_plain.stdout
        labels_wprog_plain = run_plot(
            binary,
            ["--whisker", "--progression", "named.json"],
            cwd=root,
        )
        labels_wprog_labeled = run_plot(
            binary,
            [
                "--whisker",
                "--progression",
                "--labels",
                "A,B",
                "named.json",
            ],
            cwd=root,
        )
        assert labels_wprog_labeled.returncode == 0, (
            labels_wprog_labeled.stderr
        )
        assert replace_label_headers(
            labels_wprog_labeled.stdout, ["A", "B"]
        ) == labels_wprog_plain.stdout

        labels_comp_plain = run_plot(
            binary,
            ["--histogram", "--comparison", "named.json"],
            cwd=root,
        )
        labels_comp_labeled = run_plot(
            binary,
            [
                "--histogram",
                "--comparison",
                "--labels",
                "A,B",
                "named.json",
            ],
            cwd=root,
        )
        assert labels_comp_plain.returncode == 0, labels_comp_plain.stderr
        assert labels_comp_labeled.returncode == 0, (
            labels_comp_labeled.stderr
        )
        assert replace_label_headers(
            labels_comp_labeled.stdout, ["A", "B"]
        ) == labels_comp_plain.stdout
        labels_wcomp_plain = run_plot(
            binary,
            ["--whisker", "--comparison", "named.json"],
            cwd=root,
        )
        labels_wcomp_labeled = run_plot(
            binary,
            [
                "--whisker",
                "--comparison",
                "--labels",
                "A,B",
                "named.json",
            ],
            cwd=root,
        )
        assert labels_wcomp_plain.returncode == 0, labels_wcomp_plain.stderr
        assert labels_wcomp_labeled.returncode == 0, (
            labels_wcomp_labeled.stderr
        )
        assert replace_label_headers(
            labels_wcomp_labeled.stdout, ["A", "B"]
        ) == labels_wcomp_plain.stdout

        labels_param_doc = make_param_document([
            make_param_result("param-raw", [1.0, 2.0, 3.0], "p", "1")
        ])
        (root / "labels-param.json").write_text(
            json.dumps(labels_param_doc), encoding="utf-8"
        )
        labels_param_plain = run_plot(
            binary,
            ["--histogram", "--parametrized", "labels-param.json"],
            cwd=root,
        )
        labels_param_labeled = run_plot(
            binary,
            [
                "--histogram",
                "--parametrized",
                "--labels",
                "P",
                "labels-param.json",
            ],
            cwd=root,
        )
        assert labels_param_plain.returncode == 0, labels_param_plain.stderr
        assert labels_param_labeled.returncode == 0, (
            labels_param_labeled.stderr
        )
        assert replace_label_headers(
            labels_param_labeled.stdout, ["P"]
        ) == labels_param_plain.stdout
        labels_wparam_plain = run_plot(
            binary,
            ["--whisker", "--parametrized", "labels-param.json"],
            cwd=root,
        )
        labels_wparam_labeled = run_plot(
            binary,
            [
                "--whisker",
                "--parametrized",
                "--labels",
                "P",
                "labels-param.json",
            ],
            cwd=root,
        )
        assert labels_wparam_plain.returncode == 0, labels_wparam_plain.stderr
        assert labels_wparam_labeled.returncode == 0, (
            labels_wparam_labeled.stderr
        )
        assert replace_label_headers(
            labels_wparam_labeled.stdout, ["P"]
        ) == labels_wparam_plain.stdout

        labels_default_hist = run_plot(
            binary, ["--histogram", "named.json"], cwd=root
        )
        assert labels_default_hist.returncode == 0, labels_default_hist.stderr
        assert (
            "  Histogram for Command 1 (bins=10, samples=2):\n"
            in labels_default_hist.stdout
        )
        assert (
            "  Histogram for Command 2 (bins=10, samples=2):\n"
            in labels_default_hist.stdout
        )
        assert "Command 1: alpha task\n" in labels_default_hist.stdout
        labels_default_whisk_svg = root / "labels-default-whisker.svg"
        labels_default_whisk_run = run_plot(
            binary,
            [
                "--whisker",
                "--svg",
                str(labels_default_whisk_svg),
                "named.json",
            ],
            cwd=root,
        )
        assert labels_default_whisk_run.returncode == 0, (
            labels_default_whisk_run.stderr
        )
        check_whisker_svg(
            labels_default_whisk_svg,
            "time_wall_clock",
            named_commands,
            named_values,
            "labels absent default whisker svg",
            display_commands=named_display,
        )
        assert (
            "Command 1: alpha task</text>"
            in labels_default_whisk_svg.read_text(encoding="utf-8")
        )
        print(
            "ok: --labels labels histogram and whisker panels in terminal, "
            "SVG, and HTML with preserved whitespace, escaping, median sort "
            "reordering, and option combinations"
        )

        labels_error_cases = (
            (
                ["--histogram", "named.json", "--labels"],
                "labels missing value",
                "error: option '--labels' requires a value",
                None,
            ),
            (
                ["--histogram", "--labels", "", "named.json"],
                "labels empty value",
                "error: option '--labels' requires a non-empty value",
                None,
            ),
            (
                ["--histogram", "--labels=", "named.json"],
                "labels equals empty value",
                "error: option '--labels' requires a non-empty value",
                None,
            ),
            (
                ["--histogram", "--labels", "A,,B", "named.json"],
                "labels empty middle element",
                "error: option '--labels' requires non-empty comma-separated "
                "labels",
                None,
            ),
            (
                ["--histogram", "--labels", "A,", "named.json"],
                "labels trailing comma",
                "error: option '--labels' requires non-empty comma-separated "
                "labels",
                None,
            ),
            (
                ["--histogram", "--labels", ",A", "named.json"],
                "labels leading comma",
                "error: option '--labels' requires non-empty comma-separated "
                "labels",
                None,
            ),
            (
                ["--histogram", "--labels", "A,B", "--labels", "A,B",
                 "named.json"],
                "labels duplicate option",
                "error: option '--labels' specified more than once",
                None,
            ),
            (
                ["--histogram", "--labels", "A,B", "--labels=A,B",
                 "named.json"],
                "labels duplicate mixed option",
                "error: option '--labels' specified more than once",
                None,
            ),
            (
                ["--histogram", "--labels", "A,A", "named.json"],
                "labels duplicate string",
                "error: option '--labels' contains duplicate label 'A'",
                None,
            ),
            (
                ["--histogram", "--labels", "A", "named.json"],
                "labels count too small",
                "error: option '--labels' count does not match input result "
                "count",
                None,
            ),
            (
                ["--histogram", "--labels", "A,B,C", "named.json"],
                "labels count too large",
                "error: option '--labels' count does not match input result "
                "count",
                None,
            ),
            (
                ["--histogram", "--svg", "labels-mismatch.svg", "--labels",
                 "A", "named.json"],
                "labels count mismatch svg",
                "error: option '--labels' count does not match input result "
                "count",
                root / "labels-mismatch.svg",
            ),
            (
                ["--histogram", "--html", "labels-mismatch.html", "--labels",
                 "A,B,C", "named.json"],
                "labels count mismatch html",
                "error: option '--labels' count does not match input result "
                "count",
                root / "labels-mismatch.html",
            ),
            (
                ["--histogram", "--labels", "A,B", "named.json",
                 "named.json"],
                "labels multiple files",
                "error: option '--labels' requires exactly one input file",
                None,
            ),
            (
                ["--whisker", "--svg", "labels-multi.svg", "--labels", "A,B",
                 "named.json", "named.json"],
                "labels multiple files svg",
                "error: option '--labels' requires exactly one input file",
                root / "labels-multi.svg",
            ),
            (
                ["--labels", "A,B", "named.json"],
                "labels alone",
                "error: option '--labels' requires '--histogram' or "
                "'--whisker' output",
                None,
            ),
            (
                ["--progression", "--labels", "A,B", "named.json"],
                "labels with progression",
                "error: option '--labels' requires '--histogram' or "
                "'--whisker' output",
                None,
            ),
            (
                ["--comparison", "--labels", "A,B", "named.json",
                 "named-other.json"],
                "labels with comparison",
                "error: option '--labels' requires '--histogram' or "
                "'--whisker' output",
                None,
            ),
            (
                ["--parametrized", "--labels", "P", "labels-param.json"],
                "labels with parametrized",
                "error: option '--labels' requires '--histogram' or "
                "'--whisker' output",
                None,
            ),
            (
                ["--progression", "--svg", "labels-bad-prog.svg", "--labels",
                 "A,B", "named.json"],
                "labels with progression svg",
                "error: option '--labels' requires '--histogram' or "
                "'--whisker' output",
                root / "labels-bad-prog.svg",
            ),
            (
                ["--progression", "--html", "labels-bad-prog.html",
                 "--labels", "A,B", "named.json"],
                "labels with progression html",
                "error: option '--labels' requires '--histogram' or "
                "'--whisker' output",
                root / "labels-bad-prog.html",
            ),
            (
                ["--comparison", "--svg", "labels-bad-comp.svg", "--labels",
                 "A,B", "named.json", "named-other.json"],
                "labels with comparison svg",
                "error: option '--labels' requires '--histogram' or "
                "'--whisker' output",
                root / "labels-bad-comp.svg",
            ),
            (
                ["--comparison", "--html", "labels-bad-comp.html", "--labels",
                 "A,B", "named.json", "named-other.json"],
                "labels with comparison html",
                "error: option '--labels' requires '--histogram' or "
                "'--whisker' output",
                root / "labels-bad-comp.html",
            ),
            (
                ["--parametrized", "--svg", "labels-bad-param.svg",
                 "--labels", "P", "labels-param.json"],
                "labels with parametrized svg",
                "error: option '--labels' requires '--histogram' or "
                "'--whisker' output",
                root / "labels-bad-param.svg",
            ),
            (
                ["--parametrized", "--html", "labels-bad-param.html",
                 "--labels", "P", "labels-param.json"],
                "labels with parametrized html",
                "error: option '--labels' requires '--histogram' or "
                "'--whisker' output",
                root / "labels-bad-param.html",
            ),
            (
                ["--histogram", "--labels"],
                "labels missing value without file",
                "error: option '--labels' requires a value",
                None,
            ),
        )
        for args, label, message, target in labels_error_cases:
            failed = run_plot(binary, args, cwd=root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert message in failed.stderr, (label, failed.stderr)
            assert "Usage: hyperfart-plot " in failed.stderr, (
                label,
                failed.stderr,
            )
            if target is not None:
                assert not target.exists(), (label, target)
        print(
            "ok: --labels validation exits 2 with empty stdout, usage, and "
            "no chart files"
        )

        bn_third_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": comparison_commands[0],
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (2.0, 3.0, 4.0)
                    ],
                },
                {
                    "command": comparison_commands[1],
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (20.0, 30.0, 40.0)
                    ],
                },
            ],
        }
        (root / "bn-third.json").write_text(
            json.dumps(bn_third_doc), encoding="utf-8"
        )

        bn_term = run_plot(
            binary,
            [
                "--comparison",
                "--benchmark-names",
                "baseline,candidate",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_term.returncode == 0, bn_term.stderr
        assert bn_term.stderr == "", bn_term.stderr
        bn_file_part, bn_comp_text, bn_section = split_comparison_output(
            bn_term.stdout
        )
        check_comparison_section(
            bn_section,
            "time_wall_clock",
            named_display,
            ["baseline", "candidate"],
            [[2.0, 3.0], [3.0, 6.0]],
            "benchmark names named two-file",
        )
        bn_file_sections = parse_output(bn_file_part)
        assert len(bn_file_sections) == 2, len(bn_file_sections)
        assert bn_file_sections[0]["file"] == "named.json"
        assert bn_file_sections[1]["file"] == "named-other.json"
        assert "  Command 1: alpha task\n" in bn_term.stdout
        assert "  Command 2: beta task\n" in bn_term.stdout
        assert "named.json" not in bn_comp_text, bn_comp_text
        assert "named-other.json" not in bn_comp_text, bn_comp_text
        bn_term_repeat = run_plot(
            binary,
            [
                "--comparison",
                "--benchmark-names",
                "baseline,candidate",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_term_repeat.returncode == 0, bn_term_repeat.stderr
        assert bn_term_repeat.stdout == bn_term.stdout
        bn_term_eq = run_plot(
            binary,
            [
                "--comparison",
                "--benchmark-names=baseline,candidate",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_term_eq.returncode == 0, bn_term_eq.stderr
        assert bn_term_eq.stdout == bn_term.stdout

        bn_three = run_plot(
            binary,
            [
                "--comparison",
                "--benchmark-names",
                "A,B,C",
                "c1.json",
                "c2.json",
                "bn-third.json",
            ],
            cwd=root,
        )
        assert bn_three.returncode == 0, bn_three.stderr
        assert bn_three.stderr == "", bn_three.stderr
        bn_three_file_part, _, bn_three_section = split_comparison_output(
            bn_three.stdout
        )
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
        bn_mismatch = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(bn_mismatch_target),
                "--benchmark-names",
                "baseline,candidate",
                "named.json",
                "named-mismatch.json",
            ],
            cwd=root,
        )
        assert bn_mismatch.returncode == 1, bn_mismatch.returncode
        assert bn_mismatch.stdout == "", bn_mismatch.stdout
        assert "Error:" in bn_mismatch.stderr, bn_mismatch.stderr
        assert "command list mismatch" in bn_mismatch.stderr, (
            bn_mismatch.stderr
        )
        assert not bn_mismatch_target.exists(), bn_mismatch_target
        print(
            "ok: --benchmark-names labels terminal comparison rows with "
            "display names and per-file paths unchanged"
        )

        bn_svg = root / "bn-comparison.svg"
        bn_svg_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(bn_svg),
                "--benchmark-names",
                "baseline,candidate",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_svg_run.returncode == 0, bn_svg_run.stderr
        assert bn_svg_run.stderr == "", bn_svg_run.stderr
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
        bn_svg_repeat_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(bn_svg_repeat),
                "--benchmark-names",
                "baseline,candidate",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_svg_repeat_run.returncode == 0, bn_svg_repeat_run.stderr
        assert bn_svg_repeat.read_bytes() == bn_svg.read_bytes()
        assert bn_svg_repeat_run.stdout == bn_svg_run.stdout
        bn_svg_eq = root / "bn-comparison-eq.svg"
        bn_svg_eq_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(bn_svg_eq),
                "--benchmark-names=baseline,candidate",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_svg_eq_run.returncode == 0, bn_svg_eq_run.stderr
        assert bn_svg_eq.read_bytes() == bn_svg.read_bytes()

        bn_html = root / "bn-comparison.html"
        bn_html_run = run_plot(
            binary,
            [
                "--comparison",
                "--html",
                str(bn_html),
                "--benchmark-names",
                "baseline,candidate",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_html_run.returncode == 0, bn_html_run.stderr
        assert bn_html_run.stderr == "", bn_html_run.stderr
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

        bn_space = run_plot(
            binary,
            [
                "--comparison",
                "--benchmark-names",
                "baseline, candidate",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_space.returncode == 0, bn_space.stderr
        _, bn_space_comp, bn_space_section = split_comparison_output(
            bn_space.stdout
        )
        assert bn_space_section["commands"][0]["rows"][0]["path"] == (
            "baseline"
        )
        assert bn_space_section["commands"][0]["rows"][1]["path"] == (
            " candidate"
        )
        assert "     candidate  3.0000000000000000E+000 |" in bn_space_comp
        bn_space_svg = root / "bn-comparison-space.svg"
        bn_space_svg_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(bn_space_svg),
                "--benchmark-names",
                "baseline, candidate",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_space_svg_run.returncode == 0, bn_space_svg_run.stderr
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
        bn_special_escaped = (
            "a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;\ufffd"
        )
        bn_special_term = run_plot(
            binary,
            [
                "--comparison",
                "--benchmark-names",
                bn_special + ",second",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_special_term.returncode == 0, bn_special_term.stderr
        assert (
            "\n    " + bn_special + "  2.0000000000000000E+000 |"
            in bn_special_term.stdout
        )
        bn_special_svg = root / "bn-special.svg"
        bn_special_svg_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(bn_special_svg),
                "--benchmark-names",
                bn_special + ",second",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_special_svg_run.returncode == 0, bn_special_svg_run.stderr
        bn_special_data = bn_special_svg.read_bytes()
        assert_xml_without_control_bytes(bn_special_data, "bn special svg")
        bn_special_raw = bn_special_data.decode("utf-8")
        assert "1: " + bn_special_escaped in bn_special_raw
        assert "2: second" in bn_special_raw
        bn_special_html = root / "bn-special.html"
        bn_special_html_run = run_plot(
            binary,
            [
                "--comparison",
                "--html",
                str(bn_special_html),
                "--benchmark-names",
                bn_special + ",second",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_special_html_run.returncode == 0, (
            bn_special_html_run.stderr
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

        bn_one = run_plot(
            binary,
            [
                "--comparison",
                "--benchmark-names",
                "only",
                "named.json",
            ],
            cwd=root,
        )
        assert bn_one.returncode == 0, bn_one.stderr
        _, bn_one_comp, bn_one_section = split_comparison_output(
            bn_one.stdout
        )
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
        bn_title_svg_run = run_plot(
            binary,
            [
                "--comparison",
                "--svg",
                str(bn_title_svg),
                "--title",
                "Named Title",
                "--benchmark-names",
                "baseline,candidate",
                "named.json",
                "named-other.json",
            ],
            cwd=root,
        )
        assert bn_title_svg_run.returncode == 0, bn_title_svg_run.stderr
        bn_title_text = bn_title_svg.read_text(encoding="utf-8")
        assert "<title>Named Title</title>" in bn_title_text
        assert "1: baseline" in bn_title_text
        assert "2: candidate" in bn_title_text
        assert "Command 1: alpha task" in bn_title_text
        assert "Command 2: beta task" in bn_title_text
        assert "files=2 metric=time_wall_clock" in bn_title_text
        assert "named.json" not in bn_title_text

        bn_ind_plain = run_plot(
            binary,
            ["--histogram", "--progression", "--comparison", "named.json"],
            cwd=root,
        )
        bn_ind_labeled = run_plot(
            binary,
            [
                "--histogram",
                "--progression",
                "--comparison",
                "--labels",
                "A,B",
                "--benchmark-names",
                "solo",
                "named.json",
            ],
            cwd=root,
        )
        assert bn_ind_plain.returncode == 0, bn_ind_plain.stderr
        assert bn_ind_labeled.returncode == 0, bn_ind_labeled.stderr
        assert bn_ind_labeled.stderr == "", bn_ind_labeled.stderr
        assert (
            "  Histogram for Command 1: A (bins=10, samples=2):\n"
            in bn_ind_labeled.stdout
        )
        assert (
            "  Histogram for Command 2: B (bins=10, samples=2):\n"
            in bn_ind_labeled.stdout
        )
        assert "  Command 1: alpha task\n" in bn_ind_labeled.stdout
        assert "  Command 2: beta task\n" in bn_ind_labeled.stdout
        assert "  Progression for Command 1:\n" in bn_ind_labeled.stdout
        bn_ind_file_part, bn_ind_comp, bn_ind_section = (
            split_comparison_output(bn_ind_labeled.stdout)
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
        bn_ind_expected = bn_ind_plain.stdout.replace(
            "  Histogram for Command 1 (bins=",
            "  Histogram for Command 1: A (bins=",
        ).replace(
            "  Histogram for Command 2 (bins=",
            "  Histogram for Command 2: B (bins=",
        ).replace(
            "    named.json  ",
            "    solo  ",
        )
        assert bn_ind_labeled.stdout == bn_ind_expected
        print(
            "ok: --benchmark-names combines with --title, --labels, "
            "--histogram, --progression, and single-file comparison"
        )

        bn_error_cases = (
            (
                ["--comparison", "named.json", "named-other.json",
                 "--benchmark-names"],
                "benchmark names missing value",
                "error: option '--benchmark-names' requires a value",
                None,
            ),
            (
                ["--comparison", "--benchmark-names", "", "named.json"],
                "benchmark names empty value",
                "error: option '--benchmark-names' requires a non-empty value",
                None,
            ),
            (
                ["--comparison", "--benchmark-names=", "named.json"],
                "benchmark names equals empty value",
                "error: option '--benchmark-names' requires a non-empty value",
                None,
            ),
            (
                ["--comparison", "--benchmark-names", "A,,B",
                 "named.json", "named-other.json"],
                "benchmark names empty middle element",
                "error: option '--benchmark-names' requires non-empty "
                "comma-separated labels",
                None,
            ),
            (
                ["--comparison", "--benchmark-names", "A,",
                 "named.json", "named-other.json"],
                "benchmark names trailing comma",
                "error: option '--benchmark-names' requires non-empty "
                "comma-separated labels",
                None,
            ),
            (
                ["--comparison", "--benchmark-names", ",A",
                 "named.json", "named-other.json"],
                "benchmark names leading comma",
                "error: option '--benchmark-names' requires non-empty "
                "comma-separated labels",
                None,
            ),
            (
                ["--comparison", "--benchmark-names", "A,A",
                 "named.json", "named-other.json"],
                "benchmark names duplicate label",
                "error: option '--benchmark-names' contains duplicate label 'A'",
                None,
            ),
            (
                ["--comparison", "--benchmark-names", "a,b",
                 "--benchmark-names", "a,b", "named.json",
                 "named-other.json"],
                "benchmark names duplicate option",
                "error: option '--benchmark-names' specified more than once",
                None,
            ),
            (
                ["--comparison", "--benchmark-names", "a,b",
                 "--benchmark-names=a,b", "named.json", "named-other.json"],
                "benchmark names duplicate mixed option",
                "error: option '--benchmark-names' specified more than once",
                None,
            ),
            (
                ["--comparison", "--benchmark-names", "a",
                 "named.json", "named-other.json"],
                "benchmark names count too small",
                "error: option '--benchmark-names' count does not match input "
                "file count",
                None,
            ),
            (
                ["--comparison", "--benchmark-names", "a,b,c",
                 "named.json", "named-other.json"],
                "benchmark names count too large",
                "error: option '--benchmark-names' count does not match input "
                "file count",
                None,
            ),
            (
                ["--comparison", "--benchmark-names", "a"],
                "benchmark names zero input files",
                "error: option '--benchmark-names' count does not match input "
                "file count",
                None,
            ),
            (
                ["--comparison", "--svg", "bn-count.svg", "--benchmark-names",
                 "a", "named.json", "named-other.json"],
                "benchmark names count mismatch svg",
                "error: option '--benchmark-names' count does not match input "
                "file count",
                root / "bn-count.svg",
            ),
            (
                ["--comparison", "--html", "bn-count.html",
                 "--benchmark-names", "a,b,c", "named.json",
                 "named-other.json"],
                "benchmark names count mismatch html",
                "error: option '--benchmark-names' count does not match input "
                "file count",
                root / "bn-count.html",
            ),
            (
                ["--benchmark-names", "a", "named.json"],
                "benchmark names alone",
                "error: option '--benchmark-names' requires '--comparison'",
                None,
            ),
            (
                ["--histogram", "--benchmark-names", "a", "named.json"],
                "benchmark names with histogram",
                "error: option '--benchmark-names' requires '--comparison'",
                None,
            ),
            (
                ["--progression", "--benchmark-names", "a", "named.json"],
                "benchmark names with progression",
                "error: option '--benchmark-names' requires '--comparison'",
                None,
            ),
            (
                ["--whisker", "--benchmark-names", "a", "named.json"],
                "benchmark names with whisker",
                "error: option '--benchmark-names' requires '--comparison'",
                None,
            ),
            (
                ["--parametrized", "--benchmark-names", "a", "named.json"],
                "benchmark names with parametrized",
                "error: option '--benchmark-names' requires '--comparison'",
                None,
            ),
            (
                ["--labels", "A,B", "--benchmark-names", "a", "named.json"],
                "benchmark names with labels",
                "error: option '--benchmark-names' requires '--comparison'",
                None,
            ),
            (
                ["--log-count", "--benchmark-names", "a", "named.json"],
                "benchmark names with log count",
                "error: option '--benchmark-names' requires '--comparison'",
                None,
            ),
            (
                ["--log-x", "--benchmark-names", "a", "named.json"],
                "benchmark names with log x",
                "error: option '--benchmark-names' requires '--comparison'",
                None,
            ),
            (
                ["--log-y", "--benchmark-names", "a", "named.json"],
                "benchmark names with log y",
                "error: option '--benchmark-names' requires '--comparison'",
                None,
            ),
            (
                ["--log-time", "--benchmark-names", "a", "named.json"],
                "benchmark names with log time",
                "error: option '--benchmark-names' requires '--comparison'",
                None,
            ),
            (
                ["--svg", "bn-noncomp.svg", "--benchmark-names", "a",
                 "named.json"],
                "benchmark names with svg without comparison",
                "error: option '--benchmark-names' requires '--comparison'",
                root / "bn-noncomp.svg",
            ),
            (
                ["--html", "bn-noncomp.html", "--benchmark-names", "a",
                 "named.json"],
                "benchmark names with html without comparison",
                "error: option '--benchmark-names' requires '--comparison'",
                root / "bn-noncomp.html",
            ),
            (
                ["--histogram", "--svg", "bn-noncomp-sel.svg",
                 "--benchmark-names", "a", "named.json"],
                "benchmark names with histogram svg without comparison",
                "error: option '--benchmark-names' requires '--comparison'",
                root / "bn-noncomp-sel.svg",
            ),
        )
        for args, label, message, target in bn_error_cases:
            failed = run_plot(binary, args, cwd=root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert message in failed.stderr, (label, failed.stderr)
            assert "Usage: hyperfart-plot " in failed.stderr, (
                label,
                failed.stderr,
            )
            if target is not None:
                assert not target.exists(), (label, target)
        print(
            "ok: --benchmark-names validation exits 2 with empty stdout, "
            "usage, and no chart files"
        )
        print(
            "ok: --benchmark-names requires comparison across listed option "
            "combinations"
        )

        pt_named_a_doc = make_param_document([
            dict(
                make_param_result(
                    "raw-a-one", [9.0, 10.0, 11.0], "p", "1"
                ),
                name="alpha task",
            ),
            dict(
                make_param_result(
                    "raw-a-two", [18.0, 20.0, 22.0], "p", "2"
                ),
                name="beta task",
            ),
        ])
        pt_named_b_doc = make_param_document([
            dict(
                make_param_result(
                    "raw-b-one", [27.0, 30.0, 33.0], "p", 2
                ),
                name="alpha task",
            ),
            dict(
                make_param_result(
                    "raw-b-two", [36.0, 40.0, 44.0], "p", 4
                ),
                name="beta task",
            ),
        ])
        (root / "pt-named-a.json").write_text(
            json.dumps(pt_named_a_doc), encoding="utf-8"
        )
        (root / "pt-named-b.json").write_text(
            json.dumps(pt_named_b_doc), encoding="utf-8"
        )
        pt_third_doc = make_param_document([
            make_param_result("c-one", [9.0, 10.0, 11.0], "p", "1"),
            make_param_result("c-two", [18.0, 20.0, 22.0], "p", "2"),
        ])
        (root / "pt-third.json").write_text(
            json.dumps(pt_third_doc), encoding="utf-8"
        )

        t_default_term = run_plot(
            binary, ["--parametrized", "pa.json", "pb.json"], cwd=root
        )
        assert t_default_term.returncode == 0, t_default_term.stderr
        t_default_term_bytes = t_default_term.stdout.encode("utf-8")
        t_default_term_normalized = TERMINAL_FLOAT_RE.sub(
            b"<FLOAT>", t_default_term_bytes
        )
        assert len(t_default_term_normalized) == 1594, (
            len(t_default_term_normalized)
        )
        assert hashlib.sha256(t_default_term_normalized).hexdigest() == (
            "4ba3ab574fe0ddbd6b9fb4db20fceb72d2e42398040517724df9112b65ccb85b"
        )
        t_default_svg = root / "titles-default.svg"
        t_default_svg_run = run_plot(
            binary,
            [
                "--parametrized",
                "--svg",
                str(t_default_svg),
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_default_svg_run.returncode == 0, t_default_svg_run.stderr
        assert t_default_svg_run.stdout == t_default_term.stdout
        assert t_default_svg.stat().st_size == 2726, t_default_svg.stat().st_size
        assert hashlib.sha256(t_default_svg.read_bytes()).hexdigest() == (
            "2cb3643380e9188f7e2d16debecfb2e53068adb0e705de90e28b99e5d4ee0156"
        )
        t_default_html = root / "titles-default.html"
        t_default_html_run = run_plot(
            binary,
            [
                "--parametrized",
                "--html",
                str(t_default_html),
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_default_html_run.returncode == 0, t_default_html_run.stderr
        assert t_default_html_run.stdout == t_default_term.stdout
        assert t_default_html.stat().st_size == 2846, (
            t_default_html.stat().st_size
        )
        assert hashlib.sha256(t_default_html.read_bytes()).hexdigest() == (
            "7cc405d3ca8a01988307d700ed3225210b544f1005474037b356901140d9107b"
        )

        t_term = run_plot(
            binary,
            [
                "--parametrized",
                "--titles",
                "baseline,candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_term.returncode == 0, t_term.stderr
        assert t_term.stderr == "", t_term.stderr
        t_file_part, t_param_text = split_parametrized_output(t_term.stdout)
        t_titled_files = [
            {"path": "baseline", "points": param_a_points},
            {"path": "candidate", "points": param_b_points},
        ]
        assert t_param_text == expected_parametrized_text(
            "p", "time_wall_clock", t_titled_files
        )
        _, t_default_param = split_parametrized_output(t_default_term.stdout)
        assert t_param_text.count("\n") == t_default_param.count("\n")
        t_sections = parse_output(t_file_part)
        assert len(t_sections) == 2, len(t_sections)
        assert t_sections[0]["file"] == "pa.json"
        assert t_sections[1]["file"] == "pb.json"
        assert "File: pa.json\n" in t_file_part
        assert "File: pb.json\n" in t_file_part
        assert "Command 1: a-one\n" in t_file_part
        assert "Command 2: b-two\n" in t_file_part
        assert "  File: pa.json" not in t_param_text
        assert "  File: baseline\n" in t_param_text
        assert "  File: candidate\n" in t_param_text
        t_term_repeat = run_plot(
            binary,
            [
                "--parametrized",
                "--titles",
                "baseline,candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_term_repeat.returncode == 0, t_term_repeat.stderr
        assert t_term_repeat.stdout == t_term.stdout
        t_term_eq = run_plot(
            binary,
            [
                "--parametrized",
                "--titles=baseline,candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_term_eq.returncode == 0, t_term_eq.stderr
        assert t_term_eq.stdout == t_term.stdout

        t_space = run_plot(
            binary,
            [
                "--parametrized",
                "--titles",
                "baseline, candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_space.returncode == 0, t_space.stderr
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

        t_one = run_plot(
            binary,
            [
                "--parametrized",
                "--titles",
                "only",
                "pa.json",
            ],
            cwd=root,
        )
        assert t_one.returncode == 0, t_one.stderr
        t_one_file_part, t_one_param = split_parametrized_output(t_one.stdout)
        assert t_one_param == expected_parametrized_text(
            "p",
            "time_wall_clock",
            [{"path": "only", "points": param_a_points}],
        )
        t_one_sections = parse_output(t_one_file_part)
        assert len(t_one_sections) == 1
        assert t_one_sections[0]["file"] == "pa.json"

        t_three = run_plot(
            binary,
            [
                "--parametrized",
                "--titles",
                "A,B,C",
                "pa.json",
                "pb.json",
                "pt-third.json",
            ],
            cwd=root,
        )
        assert t_three.returncode == 0, t_three.stderr
        t_three_file_part, t_three_param = split_parametrized_output(
            t_three.stdout
        )
        t_third_points = [
            ("c-one", 1.0, 10.0, 1.0),
            ("c-two", 2.0, 20.0, 2.0),
        ]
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
        t_svg_run = run_plot(
            binary,
            [
                "--parametrized",
                "--svg",
                str(t_svg),
                "--titles",
                "baseline,candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_svg_run.returncode == 0, t_svg_run.stderr
        assert t_svg_run.stderr == "", t_svg_run.stderr
        assert t_svg_run.stdout == t_term.stdout
        t_svg_text = check_parametrized_svg_file(
            t_svg,
            "p",
            "time_wall_clock",
            t_titled_files,
            "titles parametrized svg",
        )
        assert "File: pa.json" not in t_svg_text
        assert "File: pb.json" not in t_svg_text
        t_svg_repeat = root / "titles-repeat.svg"
        t_svg_repeat_run = run_plot(
            binary,
            [
                "--parametrized",
                "--svg",
                str(t_svg_repeat),
                "--titles",
                "baseline,candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_svg_repeat_run.returncode == 0, t_svg_repeat_run.stderr
        assert t_svg_repeat.read_bytes() == t_svg.read_bytes()
        t_svg_eq = root / "titles-eq.svg"
        t_svg_eq_run = run_plot(
            binary,
            [
                "--parametrized",
                "--svg",
                str(t_svg_eq),
                "--titles=baseline,candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_svg_eq_run.returncode == 0, t_svg_eq_run.stderr
        assert t_svg_eq.read_bytes() == t_svg.read_bytes()

        t_html = root / "titles.html"
        t_html_run = run_plot(
            binary,
            [
                "--parametrized",
                "--html",
                str(t_html),
                "--titles",
                "baseline,candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_html_run.returncode == 0, t_html_run.stderr
        assert t_html_run.stderr == "", t_html_run.stderr
        assert t_html_run.stdout == t_svg_run.stdout
        t_html_inline = check_html_file(
            t_html,
            t_svg,
            "hyperfart-plot parametrized: p vs time_wall_clock",
            "titles parametrized html",
        )
        assert "File: baseline" in t_html_inline
        assert "File: candidate" in t_html_inline
        t_html_repeat = root / "titles-repeat.html"
        t_html_repeat_run = run_plot(
            binary,
            [
                "--parametrized",
                "--html",
                str(t_html_repeat),
                "--titles",
                "baseline,candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_html_repeat_run.returncode == 0, t_html_repeat_run.stderr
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
        t_named_svg = root / "titles-named.svg"
        t_named_svg_run = run_plot(
            binary,
            [
                "--parametrized",
                "--svg",
                str(t_named_svg),
                "--titles",
                "T1,T2",
                "pt-named-a.json",
                "pt-named-b.json",
            ],
            cwd=root,
        )
        assert t_named_svg_run.returncode == 0, t_named_svg_run.stderr
        t_named_svg_text = check_parametrized_svg_file(
            t_named_svg,
            "p",
            "time_wall_clock",
            t_named_files,
            "titles named parametrized svg",
        )
        assert "command=alpha task" in t_named_svg_text
        assert "command=beta task" in t_named_svg_text
        assert "raw-a-one" not in t_named_svg_text
        assert "File: pt-named-a.json" not in t_named_svg_text
        t_named_html = root / "titles-named.html"
        t_named_html_run = run_plot(
            binary,
            [
                "--parametrized",
                "--html",
                str(t_named_html),
                "--titles",
                "T1,T2",
                "pt-named-a.json",
                "pt-named-b.json",
            ],
            cwd=root,
        )
        assert t_named_html_run.returncode == 0, t_named_html_run.stderr
        t_named_inline = check_html_file(
            t_named_html,
            t_named_svg,
            "hyperfart-plot parametrized: p vs time_wall_clock",
            "titles named parametrized html",
        )
        assert "command=alpha task" in t_named_inline
        assert "command=beta task" in t_named_inline

        t_special = "a & <b> \"c\" 'd'\u0001"
        t_special_escaped = (
            "a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;\ufffd"
        )
        t_special_term = run_plot(
            binary,
            [
                "--parametrized",
                "--titles",
                t_special + ",second",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_special_term.returncode == 0, t_special_term.stderr
        assert "  File: " + t_special + "\n" in t_special_term.stdout
        assert "  File: second\n" in t_special_term.stdout
        assert "\u0001" in t_special_term.stdout
        t_special_svg = root / "titles-special.svg"
        t_special_svg_run = run_plot(
            binary,
            [
                "--parametrized",
                "--svg",
                str(t_special_svg),
                "--titles",
                t_special + ",second",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_special_svg_run.returncode == 0, t_special_svg_run.stderr
        t_special_data = t_special_svg.read_bytes()
        assert_xml_without_control_bytes(t_special_data, "titles special svg")
        t_special_raw = t_special_data.decode("utf-8")
        assert "File: " + t_special_escaped in t_special_raw
        assert "File: second" in t_special_raw
        t_special_html = root / "titles-special.html"
        t_special_html_run = run_plot(
            binary,
            [
                "--parametrized",
                "--html",
                str(t_special_html),
                "--titles",
                t_special + ",second",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_special_html_run.returncode == 0, (
            t_special_html_run.stderr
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
        t_logx_base_run = run_plot(
            binary,
            [
                "--parametrized",
                "--log-x",
                "--svg",
                str(t_logx_base),
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_logx_base_run.returncode == 0, t_logx_base_run.stderr
        t_logx = root / "titles-logx.svg"
        t_logx_run = run_plot(
            binary,
            [
                "--parametrized",
                "--log-x",
                "--svg",
                str(t_logx),
                "--titles",
                "baseline,candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_logx_run.returncode == 0, t_logx_run.stderr
        t_logx_base_text = t_logx_base.read_text(encoding="utf-8")
        t_logx_text = t_logx.read_text(encoding="utf-8")
        assert t_logx_text.replace(
            "File: baseline</text>", "File: pa.json</text>"
        ).replace(
            "File: candidate</text>", "File: pb.json</text>"
        ) == t_logx_base_text
        check_parametrized_svg_file(
            t_logx,
            "p",
            "time_wall_clock",
            t_titled_files,
            "titles log x parametrized svg",
            log_x=True,
        )
        t_logx_term = run_plot(
            binary,
            [
                "--parametrized",
                "--log-x",
                "--titles",
                "baseline,candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_logx_term.returncode == 0, t_logx_term.stderr
        assert t_logx_term.stdout == t_term.stdout

        for flag in ("--log-y", "--log-time"):
            flag_name = flag[2:]
            t_logy_base = root / ("titles-%s-base.svg" % flag_name)
            t_logy_base_run = run_plot(
                binary,
                [
                    "--parametrized",
                    flag,
                    "--svg",
                    str(t_logy_base),
                    "pa.json",
                    "pb.json",
                ],
                cwd=root,
            )
            assert t_logy_base_run.returncode == 0, t_logy_base_run.stderr
            t_logy = root / ("titles-%s.svg" % flag_name)
            t_logy_run = run_plot(
                binary,
                [
                    "--parametrized",
                    flag,
                    "--svg",
                    str(t_logy),
                    "--titles",
                    "baseline,candidate",
                    "pa.json",
                    "pb.json",
                ],
                cwd=root,
            )
            assert t_logy_run.returncode == 0, t_logy_run.stderr
            t_logy_base_text = t_logy_base.read_text(encoding="utf-8")
            t_logy_text = t_logy.read_text(encoding="utf-8")
            assert t_logy_text.replace(
                "File: baseline</text>", "File: pa.json</text>"
            ).replace(
                "File: candidate</text>", "File: pb.json</text>"
            ) == t_logy_base_text
            check_parametrized_svg_file(
                t_logy,
                "p",
                "time_wall_clock",
                t_titled_files,
                "titles %s parametrized svg" % flag,
                log_y=True,
            )
            t_logy_term_base = run_plot(
                binary,
                ["--parametrized", flag, "pa.json", "pb.json"],
                cwd=root,
            )
            assert t_logy_term_base.returncode == 0, (
                t_logy_term_base.stderr
            )
            t_logy_term = run_plot(
                binary,
                [
                    "--parametrized",
                    flag,
                    "--titles",
                    "baseline,candidate",
                    "pa.json",
                    "pb.json",
                ],
                cwd=root,
            )
            assert t_logy_term.returncode == 0, t_logy_term.stderr
            _, t_logy_param_base = split_parametrized_output(
                t_logy_term_base.stdout
            )
            _, t_logy_param = split_parametrized_output(t_logy_term.stdout)
            assert t_logy_param.replace(
                "  File: baseline\n", "  File: pa.json\n"
            ).replace(
                "  File: candidate\n", "  File: pb.json\n"
            ) == t_logy_param_base

        t_combo = run_plot(
            binary,
            [
                "--comparison",
                "--parametrized",
                "--benchmark-names",
                "A,B",
                "--titles",
                "T1,T2",
                "pt-named-a.json",
                "pt-named-b.json",
            ],
            cwd=root,
        )
        assert t_combo.returncode == 0, t_combo.stderr
        assert t_combo.stderr == "", t_combo.stderr
        t_combo_prefix, t_combo_param = split_parametrized_output(
            t_combo.stdout
        )
        t_combo_file_part, t_combo_comp_text, t_combo_section = (
            split_comparison_output(t_combo_prefix)
        )
        check_comparison_section(
            t_combo_section,
            "time_wall_clock",
            ["alpha task", "beta task"],
            ["A", "B"],
            [[10.0, 30.0], [20.0, 40.0]],
            "titles comparison independence",
        )
        assert t_combo_param == expected_parametrized_text(
            "p", "time_wall_clock", t_named_files
        )
        assert "T1" not in t_combo_comp_text, t_combo_comp_text
        assert "T2" not in t_combo_comp_text, t_combo_comp_text
        assert "alpha task" in t_combo_comp_text
        assert "beta task" in t_combo_comp_text
        t_combo_sections = parse_output(t_combo_file_part)
        assert len(t_combo_sections) == 2, len(t_combo_sections)
        assert t_combo_sections[0]["file"] == "pt-named-a.json"
        assert t_combo_sections[1]["file"] == "pt-named-b.json"
        assert "Command 1: alpha task\n" in t_combo_file_part
        assert "Command 2: beta task\n" in t_combo_file_part

        t_comb_base = run_plot(
            binary,
            [
                "--parametrized",
                "--histogram",
                "--progression",
                "--labels",
                "A,B",
                "pa.json",
            ],
            cwd=root,
        )
        t_comb_titled = run_plot(
            binary,
            [
                "--parametrized",
                "--histogram",
                "--progression",
                "--labels",
                "A,B",
                "--titles",
                "only",
                "pa.json",
            ],
            cwd=root,
        )
        assert t_comb_base.returncode == 0, t_comb_base.stderr
        assert t_comb_titled.returncode == 0, t_comb_titled.stderr
        assert t_comb_titled.stdout.replace(
            "  File: only\n", "  File: pa.json\n"
        ) == t_comb_base.stdout
        assert "  Histogram for Command 1: A " in t_comb_titled.stdout
        assert "  Histogram for Command 2: B " in t_comb_titled.stdout
        assert "  Progression for Command 1:\n" in t_comb_titled.stdout
        t_prog_base = run_plot(
            binary,
            ["--parametrized", "--progression", "pa.json", "pb.json"],
            cwd=root,
        )
        t_prog_titled = run_plot(
            binary,
            [
                "--parametrized",
                "--progression",
                "--titles",
                "baseline,candidate",
                "pa.json",
                "pb.json",
            ],
            cwd=root,
        )
        assert t_prog_base.returncode == 0, t_prog_base.stderr
        assert t_prog_titled.returncode == 0, t_prog_titled.stderr
        assert t_prog_titled.stdout.replace(
            "  File: baseline\n", "  File: pa.json\n"
        ).replace(
            "  File: candidate\n", "  File: pb.json\n"
        ) == t_prog_base.stdout
        print(
            "ok: --titles labels parametrized terminal, SVG, and HTML File "
            "panels with raw and escaped titles"
        )

        t_title_failures = (
            (
                [
                    "--parametrized",
                    "--titles",
                    "a",
                    "--title",
                    "x",
                    "pa.json",
                ],
                "titles with title terminal",
                None,
            ),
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
        for args, label, target in t_title_failures:
            failed = run_plot(binary, args, cwd=root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert (
                "error: option '--title' cannot be combined with "
                "'--parametrized'" in failed.stderr
            ), (label, failed.stderr)
            assert "Usage: hyperfart-plot " in failed.stderr, (
                label,
                failed.stderr,
            )
            if target is not None:
                assert not target.exists(), (label, target)
        print(
            "ok: --titles combines with log axes, comparison benchmark "
            "names, labels, progression, and rejects --title"
        )

        t_error_cases = (
            (
                ["--parametrized", "--titles"],
                "titles missing value without file",
                "error: option '--titles' requires a value",
                None,
            ),
            (
                ["--parametrized", "pa.json", "pb.json", "--titles"],
                "titles missing value",
                "error: option '--titles' requires a value",
                None,
            ),
            (
                ["--parametrized", "--titles", "", "pa.json",
                 "pb.json"],
                "titles empty value",
                "error: option '--titles' requires a non-empty value",
                None,
            ),
            (
                ["--parametrized", "--titles=", "pa.json", "pb.json"],
                "titles equals empty value",
                "error: option '--titles' requires a non-empty value",
                None,
            ),
            (
                ["--parametrized", "--titles", "A,,B", "pa.json",
                 "pb.json"],
                "titles empty middle element",
                "error: option '--titles' requires non-empty "
                "comma-separated labels",
                None,
            ),
            (
                ["--parametrized", "--titles", "A,", "pa.json",
                 "pb.json"],
                "titles trailing comma",
                "error: option '--titles' requires non-empty "
                "comma-separated labels",
                None,
            ),
            (
                ["--parametrized", "--titles", ",A", "pa.json",
                 "pb.json"],
                "titles leading comma",
                "error: option '--titles' requires non-empty "
                "comma-separated labels",
                None,
            ),
            (
                ["--parametrized", "--titles", "A,A", "pa.json",
                 "pb.json"],
                "titles duplicate label",
                "error: option '--titles' contains duplicate label 'A'",
                None,
            ),
            (
                ["--parametrized", "--titles", "a,b", "--titles",
                 "a,b", "pa.json", "pb.json"],
                "titles duplicate option",
                "error: option '--titles' specified more than once",
                None,
            ),
            (
                ["--parametrized", "--titles", "a,b", "--titles=a,b",
                 "pa.json", "pb.json"],
                "titles duplicate mixed option",
                "error: option '--titles' specified more than once",
                None,
            ),
            (
                ["--parametrized", "--titles", "a", "pa.json",
                 "pb.json"],
                "titles count too small",
                "error: option '--titles' count does not match input file "
                "count",
                None,
            ),
            (
                ["--parametrized", "--titles", "a,b,c", "pa.json",
                 "pb.json"],
                "titles count too large",
                "error: option '--titles' count does not match input file "
                "count",
                None,
            ),
            (
                ["--parametrized", "--titles", "a"],
                "titles zero input files",
                "error: option '--titles' count does not match input file "
                "count",
                None,
            ),
            (
                ["--parametrized", "--svg", "titles-count.svg",
                 "--titles", "a", "pa.json", "pb.json"],
                "titles count mismatch svg",
                "error: option '--titles' count does not match input file "
                "count",
                root / "titles-count.svg",
            ),
            (
                ["--parametrized", "--html", "titles-count.html",
                 "--titles", "a,b,c", "pa.json", "pb.json"],
                "titles count mismatch html",
                "error: option '--titles' count does not match input file "
                "count",
                root / "titles-count.html",
            ),
            (
                ["--titles", "a", "pa.json"],
                "titles alone",
                "error: option '--titles' requires '--parametrized'",
                None,
            ),
            (
                ["--histogram", "--titles", "a", "pa.json"],
                "titles with histogram",
                "error: option '--titles' requires '--parametrized'",
                None,
            ),
            (
                ["--comparison", "--titles", "a", "pa.json"],
                "titles with comparison",
                "error: option '--titles' requires '--parametrized'",
                None,
            ),
            (
                ["--progression", "--titles", "a", "pa.json"],
                "titles with progression",
                "error: option '--titles' requires '--parametrized'",
                None,
            ),
            (
                ["--whisker", "--titles", "a", "pa.json"],
                "titles with whisker",
                "error: option '--titles' requires '--parametrized'",
                None,
            ),
            (
                ["--labels", "A,B", "--titles", "T1", "pa.json"],
                "titles with labels",
                "error: option '--titles' requires '--parametrized'",
                None,
            ),
            (
                ["--comparison", "--benchmark-names", "a", "--titles",
                 "T1", "pa.json"],
                "titles with benchmark names",
                "error: option '--titles' requires '--parametrized'",
                None,
            ),
            (
                ["--log-count", "--titles", "a", "pa.json"],
                "titles with log count",
                "error: option '--titles' requires '--parametrized'",
                None,
            ),
            (
                ["--log-x", "--titles", "a", "pa.json"],
                "titles with log x",
                "error: option '--titles' requires '--parametrized'",
                None,
            ),
            (
                ["--log-y", "--titles", "a", "pa.json"],
                "titles with log y",
                "error: option '--titles' requires '--parametrized'",
                None,
            ),
            (
                ["--log-time", "--titles", "a", "pa.json"],
                "titles with log time",
                "error: option '--titles' requires '--parametrized'",
                None,
            ),
            (
                ["--svg", "titles-nonparam.svg", "--titles", "a",
                 "pa.json"],
                "titles with svg without parametrized",
                "error: option '--titles' requires '--parametrized'",
                root / "titles-nonparam.svg",
            ),
            (
                ["--html", "titles-nonparam.html", "--titles", "a",
                 "pa.json"],
                "titles with html without parametrized",
                "error: option '--titles' requires '--parametrized'",
                root / "titles-nonparam.html",
            ),
            (
                ["--histogram", "--svg", "titles-nonparam-hist.svg",
                 "--titles", "a", "pa.json"],
                "titles with histogram svg without parametrized",
                "error: option '--titles' requires '--parametrized'",
                root / "titles-nonparam-hist.svg",
            ),
            (
                ["--progression", "--html", "titles-nonparam-prog.html",
                 "--titles", "a", "pa.json"],
                "titles with progression html without parametrized",
                "error: option '--titles' requires '--parametrized'",
                root / "titles-nonparam-prog.html",
            ),
        )
        for args, label, message, target in t_error_cases:
            failed = run_plot(binary, args, cwd=root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert message in failed.stderr, (label, failed.stderr)
            assert "Usage: hyperfart-plot " in failed.stderr, (
                label,
                failed.stderr,
            )
            if target is not None:
                assert not target.exists(), (label, target)
        print(
            "ok: --titles validation exits 2 with empty stdout, usage, and "
            "no chart files"
        )

        bad_name_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "raw-bad-name",
                    "name": 7,
                    "measurements": [
                        {"time_wall_clock": {"value": 1.0, "unit": "second"}},
                        {"time_wall_clock": {"value": 3.0, "unit": "second"}},
                    ],
                }
            ],
        }
        (root / "bad-name.json").write_text(
            json.dumps(bad_name_doc), encoding="utf-8"
        )
        bad_name_cases = (
            (["bad-name.json"], None, "bad name default"),
            (
                ["--svg", "bad-name.svg", "bad-name.json"],
                root / "bad-name.svg",
                "bad name svg",
            ),
            (
                ["--html", "bad-name.html", "bad-name.json"],
                root / "bad-name.html",
                "bad name html",
            ),
        )
        for args, target, label in bad_name_cases:
            failed = run_plot(binary, args, cwd=root)
            assert failed.returncode == 1, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert "Error:" in failed.stderr, (label, failed.stderr)
            assert "field 'name' must be a string" in failed.stderr, (
                label,
                failed.stderr,
            )
            if target is not None:
                assert not target.exists(), (label, target)
        print("ok: non-string result name exits 1 without stdout or chart files")

        edge_values = {
            "raw-displayed": [1.0],
            "raw-fallback": [2.0],
            "raw-empty": [3.0],
        }
        edge_commands = list(edge_values)
        edge_display = ["shown name", "raw-fallback", ""]
        edge_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "raw-displayed",
                    "name": "shown name",
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in edge_values["raw-displayed"]
                    ],
                },
                {
                    "command": "raw-fallback",
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in edge_values["raw-fallback"]
                    ],
                },
                {
                    "command": "raw-empty",
                    "name": "",
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in edge_values["raw-empty"]
                    ],
                },
            ],
        }
        (root / "display-edge.json").write_text(
            json.dumps(edge_doc), encoding="utf-8"
        )
        edge_run = run_plot(binary, ["display-edge.json"], cwd=root)
        assert edge_run.returncode == 0, edge_run.stderr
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
        assert [
            command["command"] for command in edge_sections[0]["commands"]
        ] == edge_display
        edge_svg = root / "display-edge.svg"
        edge_svg_run = run_plot(
            binary,
            ["--svg", str(edge_svg), "display-edge.json"],
            cwd=root,
        )
        assert edge_svg_run.returncode == 0, edge_svg_run.stderr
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
        escape_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "raw-escape",
                    "name": escape_name,
                    "measurements": [
                        {"time_wall_clock": {"value": 1.0, "unit": "second"}},
                        {"time_wall_clock": {"value": 2.0, "unit": "second"}},
                    ],
                }
            ],
        }
        (root / "escape-name.json").write_text(
            json.dumps(escape_doc), encoding="utf-8"
        )
        escape_svg = root / "escape-name.svg"
        escape_svg_run = run_plot(
            binary,
            ["--svg", str(escape_svg), "escape-name.json"],
            cwd=root,
        )
        assert escape_svg_run.returncode == 0, escape_svg_run.stderr
        escape_data = escape_svg.read_bytes()
        escape_root = assert_xml_without_control_bytes(
            escape_data, "escaped name svg"
        )
        escape_text = escape_data.decode("utf-8")
        for escaped in ("&amp;", "&lt;", "&gt;", "&quot;", "&apos;"):
            assert escaped in escape_text, escaped
        escape_joined = "\n".join(
            element.text or ""
            for element in escape_root.iter(
                "{http://www.w3.org/2000/svg}text"
            )
        )
        assert "Command 1: esc & <x> \"q\" 's'\ufffd" in escape_joined, (
            escape_joined
        )
        escape_html = root / "escape-name.html"
        escape_html_run = run_plot(
            binary,
            ["--html", str(escape_html), "escape-name.json"],
            cwd=root,
        )
        assert escape_html_run.returncode == 0, escape_html_run.stderr
        escape_inline = check_html_file(
            escape_html,
            escape_svg,
            "hyperfart-plot histogram: time_wall_clock",
            "escaped name html",
        )
        assert "Command 1: esc &amp; &lt;x&gt;" in escape_inline
        assert "\ufffd" in escape_inline
        print("ok: named display values are escaped and filtered in SVG and HTML")

        default_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "echo one",
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (1.0, 3.0)
                    ],
                },
                {
                    "command": "echo two",
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (2.0, 4.0)
                    ],
                },
            ],
        }
        (root / "default-invariance.json").write_text(
            json.dumps(default_doc), encoding="utf-8"
        )
        default_inv_terminal = run_plot(
            binary, ["default-invariance.json"], cwd=root
        )
        assert default_inv_terminal.returncode == 0, (
            default_inv_terminal.stderr
        )
        default_inv_terminal_bytes = default_inv_terminal.stdout.encode("utf-8")
        assert len(default_inv_terminal_bytes) == 791
        assert hashlib.sha256(default_inv_terminal_bytes).hexdigest() == (
            "34b74e453d182c5a2f8fc641e3e2e0a6856dd30c944d86f3f95a083bbab98726"
        )
        default_inv_svg = root / "default-invariance.svg"
        default_inv_svg_run = run_plot(
            binary,
            ["--svg", str(default_inv_svg), "default-invariance.json"],
            cwd=root,
        )
        assert default_inv_svg_run.returncode == 0, default_inv_svg_run.stderr
        default_inv_svg_bytes = default_inv_svg.read_bytes()
        assert len(default_inv_svg_bytes) == 3905
        assert hashlib.sha256(default_inv_svg_bytes).hexdigest() == (
            "df488106af4261c654121532618f90963538a235324fbb8aa63a3763a74ba369"
        )
        default_inv_html = root / "default-invariance.html"
        default_inv_html_run = run_plot(
            binary,
            ["--html", str(default_inv_html), "default-invariance.json"],
            cwd=root,
        )
        assert default_inv_html_run.returncode == 0, (
            default_inv_html_run.stderr
        )
        default_inv_html_bytes = default_inv_html.read_bytes()
        assert len(default_inv_html_bytes) == 4017
        assert hashlib.sha256(default_inv_html_bytes).hexdigest() == (
            "21e3662aa1bc20ca7c5e428e4fcb40632fa69afc39a66ac156727d627d2306a4"
        )
        print("ok: unnamed terminal, SVG, and HTML bytes match pre-change output")

        time_unit_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "echo alpha",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in (1.0, 3.0)
                    ],
                },
                {
                    "command": "echo beta",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in (2.0, 4.0)
                    ],
                },
                {
                    "command": "echo single",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": 0.5,
                                "unit": "second",
                            }
                        }
                    ],
                },
            ],
        }
        time_unit_path = root / "time-unnamed.json"
        time_unit_path.write_text(
            json.dumps(time_unit_doc), encoding="utf-8"
        )
        time_unit_commands = ["echo alpha", "echo beta", "echo single"]
        time_unit_values = {
            "echo alpha": [1.0, 3.0],
            "echo beta": [2.0, 4.0],
            "echo single": [0.5],
        }
        time_unit_default = run_plot(
            binary, ["time-unnamed.json"], cwd=root
        )
        assert time_unit_default.returncode == 0, time_unit_default.stderr
        assert time_unit_default.stderr == "", time_unit_default.stderr
        time_unit_default_bytes = time_unit_default.stdout.encode("utf-8")
        assert len(time_unit_default_bytes) == 1090
        assert hashlib.sha256(time_unit_default_bytes).hexdigest() == (
            "ac1fa6d9b20d79d47e46e9a76d699ea71bffbfdbce3db6c29aa49f910b4c38b1"
        )
        time_unit_default_svg = root / "tu-default.svg"
        time_unit_default_svg_run = run_plot(
            binary,
            ["--svg", "tu-default.svg", "time-unnamed.json"],
            cwd=root,
        )
        assert time_unit_default_svg_run.returncode == 0, (
            time_unit_default_svg_run.stderr
        )
        time_unit_default_svg_bytes = time_unit_default_svg.read_bytes()
        assert len(time_unit_default_svg_bytes) == 4301
        assert hashlib.sha256(time_unit_default_svg_bytes).hexdigest() == (
            "05e9dffc702fd6cc39f80aeb807933089480053d20b3b16588e8d3a8feec33b3"
        )
        time_unit_default_html = root / "tu-default.html"
        time_unit_default_html_run = run_plot(
            binary,
            ["--html", "tu-default.html", "time-unnamed.json"],
            cwd=root,
        )
        assert time_unit_default_html_run.returncode == 0, (
            time_unit_default_html_run.stderr
        )
        time_unit_default_html_bytes = time_unit_default_html.read_bytes()
        assert len(time_unit_default_html_bytes) == 4413
        assert hashlib.sha256(time_unit_default_html_bytes).hexdigest() == (
            "94e1bcf6e9fae266556ea5a5c0a662e6ec9f2ce7d30728ce1852db4993dc7dcb"
        )
        time_unit_default_sections = parse_output(time_unit_default.stdout)

        for option_args, milliseconds, label in (
            (["--time-unit", "second"], False, "time-unit second separate"),
            (["--time-unit=second"], False, "time-unit second equals"),
            (
                ["--time-unit", "millisecond"],
                True,
                "time-unit millisecond separate",
            ),
            (
                ["--time-unit=millisecond"],
                True,
                "time-unit millisecond equals",
            ),
        ):
            converted = run_plot(
                binary,
                [*option_args, "time-unnamed.json"],
                cwd=root,
            )
            assert converted.returncode == 0, (label, converted.stderr)
            assert converted.stderr == "", (label, converted.stderr)
            suffix = " ms" if milliseconds else " s"
            scale = 1000.0 if milliseconds else 1.0
            sections_conv = parse_output(converted.stdout)
            assert len(sections_conv) == 1, label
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
                default_command = time_unit_default_sections[0]["commands"][
                    index
                ]
                for field in ("Count", "Outliers"):
                    assert command["fields"][field] == (
                        default_command["fields"][field]
                    ), (label, field)
                for field in WELCH_FIELD_ORDER:
                    if field in default_command["fields"]:
                        assert command["fields"][field] == (
                            default_command["fields"][field]
                        ), (label, field)
                assert (
                    command["fields"]["Ci95Lower"] == "N/A"
                ) == (default_command["fields"]["Ci95Lower"] == "N/A"), (
                    label,
                    "Ci95Lower N/A",
                )
            first_fields = sections_conv[0]["commands"][0]["fields"]
            for field, base_value in (
                ("Mean", 2.0),
                ("Median", 2.0),
                ("Min", 1.0),
                ("Max", 3.0),
            ):
                expected_text = (
                    _format_comparison_float(base_value * scale) + suffix
                )
                assert first_fields[field] == expected_text, (
                    label,
                    field,
                    first_fields[field],
                    expected_text,
                )
            assert (
                strip_time_summary_lines(converted.stdout)
                == strip_time_summary_lines(time_unit_default.stdout)
            ), label
            repeat = run_plot(
                binary,
                [*option_args, "time-unnamed.json"],
                cwd=root,
            )
            assert repeat.returncode == 0, (label, repeat.stderr)
            assert repeat.stdout == converted.stdout, label
        print("ok: --time-unit converts time_* summary fields and is deterministic")

        pct_default_run = run_plot(
            binary, ["--percentiles", "time-unnamed.json"], cwd=root
        )
        assert pct_default_run.returncode == 0, pct_default_run.stderr
        for option_args, milliseconds, label in (
            (
                ["--time-unit", "second", "--percentiles"],
                False,
                "second percentiles",
            ),
            (
                ["--time-unit=millisecond", "--percentiles"],
                True,
                "millisecond percentiles",
            ),
        ):
            pct_run = run_plot(
                binary,
                [*option_args, "time-unnamed.json"],
                cwd=root,
            )
            assert pct_run.returncode == 0, (label, pct_run.stderr)
            assert pct_run.stderr == "", (label, pct_run.stderr)
            pct_sections = parse_output(pct_run.stdout)
            assert len(pct_sections) == 1, label
            for index, command_text in enumerate(time_unit_commands):
                command = pct_sections[0]["commands"][index]
                check_time_unit_command(
                    command,
                    time_unit_values[command_text],
                    milliseconds,
                    "%s command %d" % (label, index + 1),
                    percentiles=True,
                )
                default_command = parse_output(
                    pct_default_run.stdout
                )[0]["commands"][index]
                for field in ("Count", "Outliers"):
                    assert command["fields"][field] == (
                        default_command["fields"][field]
                    ), (label, field)
                for field in WELCH_FIELD_ORDER:
                    if field in default_command["fields"]:
                        assert command["fields"][field] == (
                            default_command["fields"][field]
                        ), (label, field)
            assert (
                strip_time_summary_lines(pct_run.stdout)
                == strip_time_summary_lines(pct_default_run.stdout)
            ), label
        print("ok: --time-unit converts optional percentile fields")

        invalid_time_unit_cases = (
            (["--time-unit"], "missing at end"),
            (["--time-unit=", "time-unnamed.json"], "empty equals"),
            (["--time-unit", "minutes", "time-unnamed.json"], "invalid separate"),
            (["--time-unit=nanosecond", "time-unnamed.json"], "invalid equals"),
            (["--time-unit", "Second", "time-unnamed.json"], "case Second"),
            (
                ["--time-unit=MILLISECOND", "time-unnamed.json"],
                "case MILLISECOND",
            ),
            (
                [
                    "--time-unit",
                    "second",
                    "--time-unit",
                    "millisecond",
                    "time-unnamed.json",
                ],
                "duplicate separate",
            ),
            (
                [
                    "--time-unit=second",
                    "--time-unit=millisecond",
                    "time-unnamed.json",
                ],
                "duplicate equals",
            ),
            (
                [
                    "--time-unit",
                    "second",
                    "--time-unit",
                    "time-unnamed.json",
                ],
                "duplicate with trailing file",
            ),
        )
        for args, label in invalid_time_unit_cases:
            failed = run_plot(binary, args, cwd=root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert failed.stderr.startswith("error: "), (label, failed.stderr)
            assert "Usage: hyperfart-plot " in failed.stderr, (
                label,
                failed.stderr,
            )
        print("ok: --time-unit invalid, missing, empty, duplicate, and case errors exit 2")

        instructions_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "instructions",
            "results": [
                {
                    "command": "echo instructions",
                    "measurements": [
                        {"instructions": {"value": 100.0}},
                        {"instructions": {"value": 200.0}},
                    ],
                }
            ],
        }
        (root / "time-unit-instructions.json").write_text(
            json.dumps(instructions_doc), encoding="utf-8"
        )
        non_time_cases = (
            (
                ["--time-unit", "second", "time-unnamed.json", "hyperfart.json"],
                "multi-file one non-time",
                None,
            ),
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
            (
                ["--time-unit", "second", "time-unit-instructions.json"],
                "instructions metric",
                None,
            ),
            (
                [
                    "--time-unit",
                    "second",
                    "--svg",
                    "tu-non-time.svg",
                    "hyperfart.json",
                ],
                "non-time svg",
                root / "tu-non-time.svg",
            ),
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
        for args, label, target in non_time_cases:
            failed = run_plot(binary, args, cwd=root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert failed.stderr.startswith("error: "), (label, failed.stderr)
            assert "Usage: hyperfart-plot " in failed.stderr, (
                label,
                failed.stderr,
            )
            if target is not None:
                assert not target.exists(), (label, target)
        explicit_time = run_plot(
            binary,
            [
                "--time-unit",
                "millisecond",
                "--metric",
                "time_wall_clock",
                "hyperfart.json",
            ],
            cwd=root,
        )
        assert explicit_time.returncode == 0, explicit_time.stderr
        explicit_time_sections = parse_output(explicit_time.stdout)
        assert explicit_time_sections[0]["metric"] == "time_wall_clock"
        check_time_unit_command(
            explicit_time_sections[0]["commands"][0],
            hyperfart_values["time_wall_clock"][hyperfart_commands[0]],
            True,
            "explicit time metric override",
        )
        print("ok: --time-unit rejects non-time metrics with exit 2 and no chart file")

        time_unit_b_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_cpu",
            "results": [
                {
                    "command": "echo gamma",
                    "measurements": [
                        {"time_cpu": {"value": value, "unit": "second"}}
                        for value in (0.2, 0.6)
                    ],
                }
            ],
        }
        (root / "time-unit-b.json").write_text(
            json.dumps(time_unit_b_doc), encoding="utf-8"
        )
        multi_unit_default = run_plot(
            binary,
            ["time-unnamed.json", "time-unit-b.json"],
            cwd=root,
        )
        assert multi_unit_default.returncode == 0, multi_unit_default.stderr
        multi_unit = run_plot(
            binary,
            [
                "--time-unit",
                "millisecond",
                "time-unnamed.json",
                "time-unit-b.json",
            ],
            cwd=root,
        )
        assert multi_unit.returncode == 0, multi_unit.stderr
        multi_unit_sections = parse_output(multi_unit.stdout)
        assert len(multi_unit_sections) == 2, multi_unit_sections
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
        assert (
            strip_time_summary_lines(multi_unit.stdout)
            == strip_time_summary_lines(multi_unit_default.stdout)
        )
        print("ok: --time-unit converts each time-metric input file")

        charts_default = run_plot(
            binary,
            [
                "--histogram",
                "--progression",
                "--whisker",
                "--percentiles",
                "time-unnamed.json",
            ],
            cwd=root,
        )
        assert charts_default.returncode == 0, charts_default.stderr
        charts_unit = run_plot(
            binary,
            [
                "--time-unit",
                "millisecond",
                "--histogram",
                "--progression",
                "--whisker",
                "--percentiles",
                "time-unnamed.json",
            ],
            cwd=root,
        )
        assert charts_unit.returncode == 0, charts_unit.stderr
        for marker in (
            "  Histogram for Command ",
            "  Progression for Command ",
            "  Whisker for Command ",
        ):
            assert marker in charts_default.stdout, marker
            assert marker in charts_unit.stdout, marker
        assert (
            strip_time_summary_lines(charts_unit.stdout)
            == strip_time_summary_lines(charts_default.stdout)
        )
        comparison_default_run = run_plot(
            binary,
            ["--comparison", "time-unnamed.json", "time-unnamed.json"],
            cwd=root,
        )
        assert comparison_default_run.returncode == 0, (
            comparison_default_run.stderr
        )
        comparison_unit_run = run_plot(
            binary,
            [
                "--time-unit",
                "second",
                "--comparison",
                "time-unnamed.json",
                "time-unnamed.json",
            ],
            cwd=root,
        )
        assert comparison_unit_run.returncode == 0, comparison_unit_run.stderr
        comparison_default_file, comparison_default_text, _ = (
            split_comparison_output(comparison_default_run.stdout)
        )
        comparison_unit_file, comparison_unit_text, _ = split_comparison_output(
            comparison_unit_run.stdout
        )
        assert comparison_unit_text == comparison_default_text
        assert strip_time_summary_lines(comparison_unit_file) == (
            strip_time_summary_lines(comparison_default_file)
        )
        param_unit_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "echo alpha",
                    "parameters": {"mode": {"value": 1.0}},
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (1.0, 3.0)
                    ],
                },
                {
                    "command": "echo beta",
                    "parameters": {"mode": {"value": 2.0}},
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (2.0, 4.0)
                    ],
                },
            ],
        }
        (root / "time-unit-param.json").write_text(
            json.dumps(param_unit_doc), encoding="utf-8"
        )
        param_default_run = run_plot(
            binary, ["--parametrized", "time-unit-param.json"], cwd=root
        )
        assert param_default_run.returncode == 0, param_default_run.stderr
        param_unit_run = run_plot(
            binary,
            [
                "--time-unit",
                "millisecond",
                "--parametrized",
                "time-unit-param.json",
            ],
            cwd=root,
        )
        assert param_unit_run.returncode == 0, param_unit_run.stderr
        param_default_file, param_default_text = split_parametrized_output(
            param_default_run.stdout
        )
        param_unit_file, param_unit_text = split_parametrized_output(
            param_unit_run.stdout
        )
        assert param_unit_text == param_default_text
        assert strip_time_summary_lines(param_unit_file) == (
            strip_time_summary_lines(param_default_file)
        )
        print("ok: terminal charts, comparison, and parametrized sections stay "
              "identical with --time-unit")

        chart_cases = (
            ("histogram", [], ["time-unnamed.json"]),
            ("progression", ["--progression"], ["time-unnamed.json"]),
            ("whisker", ["--whisker"], ["time-unnamed.json"]),
            (
                "comparison",
                ["--comparison"],
                ["time-unnamed.json", "time-unnamed.json"],
            ),
            (
                "parametrized",
                ["--parametrized"],
                ["time-unit-param.json"],
            ),
        )
        for chart_name, selectors, inputs in chart_cases:
            for format_flag, extension in (("--svg", "svg"), ("--html", "html")):
                default_path = root / (
                    "tu-%s-default.%s" % (chart_name, extension)
                )
                unit_path = root / ("tu-%s-unit.%s" % (chart_name, extension))
                default_run = run_plot(
                    binary,
                    [
                        *selectors,
                        format_flag,
                        default_path.name,
                        *inputs,
                    ],
                    cwd=root,
                )
                assert default_run.returncode == 0, (
                    chart_name,
                    format_flag,
                    default_run.stderr,
                )
                unit_run = run_plot(
                    binary,
                    [
                        *selectors,
                        format_flag,
                        unit_path.name,
                        "--time-unit",
                        "millisecond",
                        *inputs,
                    ],
                    cwd=root,
                )
                assert unit_run.returncode == 0, (
                    chart_name,
                    format_flag,
                    unit_run.stderr,
                )
                assert default_path.read_bytes() == unit_path.read_bytes(), (
                    chart_name,
                    format_flag,
                )
                assert strip_time_summary_lines(unit_run.stdout) == (
                    strip_time_summary_lines(default_run.stdout)
                ), (chart_name, format_flag)
                unit_sections = parse_output(
                    file_summary_part(unit_run.stdout)
                )
                assert " ms" in unit_sections[0]["commands"][0]["fields"][
                    "Mean"
                ], (chart_name, format_flag)
                default_sections = parse_output(
                    file_summary_part(default_run.stdout)
                )
                assert " ms" not in default_sections[0]["commands"][0][
                    "fields"
                ]["Mean"], (chart_name, format_flag)
        print("ok: SVG and HTML chart bytes and terminal charts match with and "
              "without --time-unit")

    with tempfile.TemporaryDirectory() as min_temp_dir:
        min_root = Path(min_temp_dir)
        min_commands = ["min-a", "min-b", "min-c"]
        min_values = {
            "min-a": [-2.0, 0.0, 1.0, 2.0, 3.0, 4.0],
            "min-b": [5.0, 5.0, 5.0, 5.0],
            "min-c": [-1.0, 0.0, 2.0, 4.0, 8.0],
        }
        min_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": command,
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in min_values[command]
                    ],
                }
                for command in min_commands
            ],
        }
        min_invariance_path = min_root / "min-invariance.json"
        min_invariance_path.write_text(
            json.dumps(min_doc, indent=2), encoding="utf-8"
        )
        min_second_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "min-d",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in (-3.0, 0.0, 5.0, 10.0)
                    ],
                }
            ],
        }
        (min_root / "min-second.json").write_text(
            json.dumps(min_second_doc, indent=2), encoding="utf-8"
        )
        min_high_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "min-high",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in (10.0, 20.0)
                    ],
                }
            ],
        }
        (min_root / "min-high.json").write_text(
            json.dumps(min_high_doc, indent=2), encoding="utf-8"
        )
        min_low_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "min-low",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in (1.0, 2.0)
                    ],
                }
            ],
        }
        (min_root / "min-low.json").write_text(
            json.dumps(min_low_doc, indent=2), encoding="utf-8"
        )

        min_form_outputs = []
        for alias in (
            ["--min", "0"],
            ["--min=0"],
            ["--t-min", "0"],
            ["--t-min=0"],
        ):
            min_form_run = run_plot(
                binary,
                [
                    "--histogram",
                    "--bins",
                    "4",
                    *alias,
                    "min-invariance.json",
                ],
                cwd=min_root,
            )
            assert min_form_run.returncode == 0, (alias, min_form_run.stderr)
            assert min_form_run.stderr == "", (alias, min_form_run.stderr)
            min_form_outputs.append(min_form_run.stdout)
            min_form_sections = parse_output(min_form_run.stdout)
            assert len(min_form_sections) == 1
            for command_index, command_text in enumerate(min_commands):
                min_command = min_form_sections[0]["commands"][command_index]
                check_histogram(
                    min_command,
                    min_values[command_text],
                    4,
                    "min form %s command %d" % (alias, command_index + 1),
                    lower=0.0,
                )
                expected = expected_histogram(
                    min_values[command_text], 4, 0.0
                )
                assert min_command["histogram"]["samples"] == len(
                    min_values[command_text]
                )
                assert sum(
                    row["count"] for row in min_command["histogram"]["rows"]
                ) == sum(expected)
            assert min_form_sections[0]["commands"][0]["histogram"][
                "rows"
            ][0]["range"] == "[0.000000E+000, 1.000000E+000)"
            assert min_form_sections[0]["commands"][0]["histogram"][
                "rows"
            ][-1]["range"] == "[3.000000E+000, 4.000000E+000]"
            assert [
                row["count"]
                for row in min_form_sections[0]["commands"][1]["histogram"][
                    "rows"
                ]
            ] == [0, 0, 0, 4]
            assert min_form_sections[0]["commands"][2]["histogram"]["rows"][
                -1
            ]["range"] == "[6.000000E+000, 8.000000E+000]"
        for min_output in min_form_outputs[1:]:
            assert min_output == min_form_outputs[0]
        print(
            "ok: --min/--t-min forms span [lower, data maximum], exclude below, "
            "include endpoints, and keep total sample headers"
        )

        min_inside_run = run_plot(
            binary,
            [
                "--histogram",
                "--bins",
                "2",
                "--min",
                "2",
                "min-invariance.json",
            ],
            cwd=min_root,
        )
        assert min_inside_run.returncode == 0, min_inside_run.stderr
        assert min_inside_run.stderr == "", min_inside_run.stderr
        min_inside_sections = parse_output(min_inside_run.stdout)
        for command_index, command_text in enumerate(min_commands):
            check_histogram(
                min_inside_sections[0]["commands"][command_index],
                min_values[command_text],
                2,
                "min inside command %d" % (command_index + 1),
                lower=2.0,
            )
        assert min_inside_sections[0]["commands"][0]["histogram"]["rows"][0][
            "range"
        ] == "[2.000000E+000, 3.000000E+000)"
        assert min_inside_sections[0]["commands"][0]["histogram"]["rows"][-1][
            "range"
        ] == "[3.000000E+000, 4.000000E+000]"

        min_below_run = run_plot(
            binary,
            [
                "--histogram",
                "--bins",
                "5",
                "--min",
                "-6",
                "min-invariance.json",
            ],
            cwd=min_root,
        )
        assert min_below_run.returncode == 0, min_below_run.stderr
        min_below_sections = parse_output(min_below_run.stdout)
        for command_index, command_text in enumerate(min_commands):
            check_histogram(
                min_below_sections[0]["commands"][command_index],
                min_values[command_text],
                5,
                "min below minimum command %d" % (command_index + 1),
                lower=-6.0,
            )
        assert min_below_sections[0]["commands"][0]["histogram"]["rows"][0][
            "range"
        ] == "[-6.000000E+000, -4.000000E+000)"
        assert min_below_sections[0]["commands"][0]["histogram"]["rows"][-1][
            "range"
        ] == "[2.000000E+000, 4.000000E+000]"

        min_multi_run = run_plot(
            binary,
            [
                "--histogram",
                "--bins",
                "2",
                "--min",
                "0",
                "min-invariance.json",
                "min-second.json",
            ],
            cwd=min_root,
        )
        assert min_multi_run.returncode == 0, min_multi_run.stderr
        min_multi_sections = parse_output(min_multi_run.stdout)
        assert len(min_multi_sections) == 2
        min_multi_values = dict(min_values)
        min_multi_values["min-d"] = [-3.0, 0.0, 5.0, 10.0]
        min_multi_commands = [*min_commands, "min-d"]
        for file_index, section in enumerate(min_multi_sections):
            commands_for_file = (
                min_commands if file_index == 0 else ["min-d"]
            )
            for command_index, command_text in enumerate(commands_for_file):
                check_histogram(
                    section["commands"][command_index],
                    min_multi_values[command_text],
                    2,
                    "min multi file %d command %d"
                    % (file_index + 1, command_index + 1),
                    lower=0.0,
                )
        print(
            "ok: --min combines with --bins, below-data minima, inside ranges, "
            "and multiple files using each command maximum"
        )

        min_progression_default = run_plot(
            binary,
            ["--histogram", "--progression", "min-invariance.json"],
            cwd=min_root,
        )
        assert min_progression_default.returncode == 0, (
            min_progression_default.stderr
        )
        min_progression_run = run_plot(
            binary,
            [
                "--histogram",
                "--progression",
                "--min",
                "0",
                "min-invariance.json",
            ],
            cwd=min_root,
        )
        assert min_progression_run.returncode == 0, min_progression_run.stderr
        min_progression_default_sections = parse_output(
            min_progression_default.stdout
        )
        min_progression_sections = parse_output(min_progression_run.stdout)
        for command_index in range(len(min_commands)):
            assert min_progression_sections[0]["commands"][command_index][
                "progression"
            ] == min_progression_default_sections[0]["commands"][command_index][
                "progression"
            ]
            assert min_progression_sections[0]["commands"][command_index][
                "histogram"
            ] != min_progression_default_sections[0]["commands"][command_index][
                "histogram"
            ]

        min_comp_default = run_plot(
            binary,
            [
                "--histogram",
                "--comparison",
                "min-invariance.json",
                "min-invariance.json",
            ],
            cwd=min_root,
        )
        assert min_comp_default.returncode == 0, min_comp_default.stderr
        min_comp_run = run_plot(
            binary,
            [
                "--histogram",
                "--comparison",
                "--min",
                "0",
                "min-invariance.json",
                "min-invariance.json",
            ],
            cwd=min_root,
        )
        assert min_comp_run.returncode == 0, min_comp_run.stderr
        _, min_comp_default_text, _ = split_comparison_output(
            min_comp_default.stdout
        )
        _, min_comp_text, _ = split_comparison_output(min_comp_run.stdout)
        assert min_comp_text == min_comp_default_text
        print(
            "ok: progression and comparison sections stay unchanged with --min"
        )

        min_svg_path = min_root / "min-lower.svg"
        min_svg_repeat_path = min_root / "min-lower-repeat.svg"
        min_svg_run = run_plot(
            binary,
            [
                "--min",
                "0",
                "--bins",
                "4",
                "--svg",
                min_svg_path.name,
                "min-invariance.json",
            ],
            cwd=min_root,
        )
        assert min_svg_run.returncode == 0, min_svg_run.stderr
        assert min_svg_run.stderr == "", min_svg_run.stderr
        min_svg_repeat_run = run_plot(
            binary,
            [
                "--min",
                "0",
                "--bins",
                "4",
                "--svg",
                min_svg_repeat_path.name,
                "min-invariance.json",
            ],
            cwd=min_root,
        )
        assert min_svg_repeat_run.returncode == 0, min_svg_repeat_run.stderr
        assert min_svg_path.read_bytes() == min_svg_repeat_path.read_bytes()
        min_svg_text = check_svg(
            min_svg_path,
            "time_wall_clock",
            min_commands,
            min_values,
            4,
            "min lower svg",
            lower=0.0,
        )
        assert "[0.000000E+000, 1.000000E+000)" in min_svg_text
        assert "[6.000000E+000, 8.000000E+000]" in min_svg_text

        min_html_path = min_root / "min-lower.html"
        min_html_repeat_path = min_root / "min-lower-repeat.html"
        min_html_run = run_plot(
            binary,
            [
                "--min",
                "0",
                "--bins",
                "4",
                "--html",
                min_html_path.name,
                "min-invariance.json",
            ],
            cwd=min_root,
        )
        assert min_html_run.returncode == 0, min_html_run.stderr
        assert min_html_run.stderr == "", min_html_run.stderr
        min_html_repeat_run = run_plot(
            binary,
            [
                "--min",
                "0",
                "--bins",
                "4",
                "--html",
                min_html_repeat_path.name,
                "min-invariance.json",
            ],
            cwd=min_root,
        )
        assert min_html_repeat_run.returncode == 0, min_html_repeat_run.stderr
        assert min_html_path.read_bytes() == min_html_repeat_path.read_bytes()
        min_html_text = check_html_file(
            min_html_path,
            min_svg_path,
            "hyperfart-plot histogram: time_wall_clock",
            "min lower html",
        )
        assert "[0.000000E+000, 1.000000E+000)" in min_html_text
        assert "[6.000000E+000, 8.000000E+000]" in min_html_text
        print(
            "ok: terminal, SVG, and HTML histogram output applies lower bound "
            "deterministically"
        )

        min_default_terminal = run_plot(
            binary, ["--histogram", "min-invariance.json"], cwd=min_root
        )
        assert min_default_terminal.returncode == 0, min_default_terminal.stderr
        assert min_default_terminal.stderr == "", min_default_terminal.stderr
        min_default_terminal_bytes = min_default_terminal.stdout.encode("utf-8")
        assert len(min_default_terminal_bytes) == 2890, len(
            min_default_terminal_bytes
        )
        assert hashlib.sha256(min_default_terminal_bytes).hexdigest() == (
            "e3aa943cd0ce623714eb9d332400a88ec36f3f5caed5216bd44d54e0b35037b9"
        )

        min_default_svg_path = min_root / "min-default.svg"
        min_default_svg_run = run_plot(
            binary,
            [
                "--svg",
                min_default_svg_path.name,
                "min-invariance.json",
            ],
            cwd=min_root,
        )
        assert min_default_svg_run.returncode == 0, min_default_svg_run.stderr
        min_default_svg_bytes = min_default_svg_path.read_bytes()
        assert len(min_default_svg_bytes) == 4310, len(min_default_svg_bytes)
        assert hashlib.sha256(min_default_svg_bytes).hexdigest() == (
            "68a6dd4eeffb43fa8074b66172cc0a048b347888ab1e314920009456a874e080"
        )

        min_default_html_path = min_root / "min-default.html"
        min_default_html_run = run_plot(
            binary,
            [
                "--html",
                min_default_html_path.name,
                "min-invariance.json",
            ],
            cwd=min_root,
        )
        assert min_default_html_run.returncode == 0, min_default_html_run.stderr
        min_default_html_bytes = min_default_html_path.read_bytes()
        assert len(min_default_html_bytes) == 4422, len(min_default_html_bytes)
        assert hashlib.sha256(min_default_html_bytes).hexdigest() == (
            "b8781d36b64461a6dcb491af6bb3a07afa0e923963dee7c85b961405a27262fc"
        )
        print(
            "ok: default histogram terminal, SVG, and HTML bytes match "
            "pre-change output"
        )

        min_validation_cases = [
            (["--histogram", "--min"], "missing --min value", []),
            (["--histogram", "--t-min"], "missing --t-min value", []),
            (["--histogram", "--min="], "empty --min= value", []),
            (["--histogram", "--t-min="], "empty --t-min= value", []),
            (["--histogram", "--min", ""], "empty separate --min value", []),
            (
                ["--histogram", "--min", "abc", "min-invariance.json"],
                "invalid --min text",
                [],
            ),
            (
                ["--histogram", "--min=1x", "min-invariance.json"],
                "invalid --min= text",
                [],
            ),
            (
                ["--histogram", "--min", "1.", "min-invariance.json"],
                "invalid trailing decimal point",
                [],
            ),
            (
                ["--histogram", "--min", ".5", "min-invariance.json"],
                "invalid leading decimal point",
                [],
            ),
            (
                ["--histogram", "--min", "nan", "min-invariance.json"],
                "nan --min",
                [],
            ),
            (
                ["--histogram", "--min=inf", "min-invariance.json"],
                "inf --min",
                [],
            ),
            (
                ["--histogram", "--t-min", "-inf", "min-invariance.json"],
                "-inf --t-min",
                [],
            ),
            (
                ["--histogram", "--min", "1e999", "min-invariance.json"],
                "overflow non-finite --min",
                [],
            ),
            (
                [
                    "--histogram",
                    "--min",
                    "0",
                    "--min",
                    "1",
                    "min-invariance.json",
                ],
                "duplicate --min",
                [],
            ),
            (
                [
                    "--histogram",
                    "--min=0",
                    "--min=1",
                    "min-invariance.json",
                ],
                "duplicate --min equals",
                [],
            ),
            (
                [
                    "--histogram",
                    "--t-min",
                    "0",
                    "--t-min",
                    "1",
                    "min-invariance.json",
                ],
                "duplicate --t-min",
                [],
            ),
            (
                [
                    "--histogram",
                    "--min",
                    "0",
                    "--t-min",
                    "0",
                    "min-invariance.json",
                ],
                "duplicate mixed aliases",
                [],
            ),
            (
                [
                    "--histogram",
                    "--min=0",
                    "--t-min=0",
                    "min-invariance.json",
                ],
                "duplicate mixed alias equals",
                [],
            ),
            (
                ["--histogram", "--min", "4", "min-invariance.json"],
                "lower equal offending command maximum",
                [],
            ),
            (
                ["--histogram", "--min", "10", "min-second.json"],
                "lower equal single command maximum",
                [],
            ),
            (
                ["--histogram", "--min", "11", "min-second.json"],
                "lower above single command maximum",
                [],
            ),
            (
                [
                    "--histogram",
                    "--min",
                    "5",
                    "min-high.json",
                    "min-low.json",
                ],
                "later input file lower too high",
                [],
            ),
            (
                [
                    "--min",
                    "2",
                    "--svg",
                    "min-invalid-lower.svg",
                    "min-low.json",
                ],
                "svg lower equal maximum writes no file",
                [min_root / "min-invalid-lower.svg"],
            ),
            (
                [
                    "--min",
                    "2",
                    "--html",
                    "min-invalid-lower.html",
                    "min-low.json",
                ],
                "html lower equal maximum writes no file",
                [min_root / "min-invalid-lower.html"],
            ),
            (
                ["--min", "0", "min-invariance.json"],
                "--min without histogram",
                [],
            ),
            (
                ["--min=0", "min-invariance.json"],
                "--min= without histogram",
                [],
            ),
            (
                ["--t-min", "0", "min-invariance.json"],
                "--t-min without histogram",
                [],
            ),
            (
                ["--progression", "--min", "0", "min-invariance.json"],
                "--min with progression",
                [],
            ),
            (
                ["--whisker", "--min", "0", "min-invariance.json"],
                "--min with whisker",
                [],
            ),
            (
                [
                    "--comparison",
                    "--min",
                    "0",
                    "min-invariance.json",
                    "min-second.json",
                ],
                "--min with comparison",
                [],
            ),
            (
                ["--parametrized", "--min", "0", "min-invariance.json"],
                "--min with parametrized",
                [],
            ),
            (
                [
                    "--progression",
                    "--svg",
                    "min-invalid-prog.svg",
                    "--min",
                    "0",
                    "min-invariance.json",
                ],
                "--min with progression svg",
                [min_root / "min-invalid-prog.svg"],
            ),
            (
                [
                    "--whisker",
                    "--svg",
                    "min-invalid-whisk.svg",
                    "--min",
                    "0",
                    "min-invariance.json",
                ],
                "--min with whisker svg",
                [min_root / "min-invalid-whisk.svg"],
            ),
            (
                [
                    "--comparison",
                    "--svg",
                    "min-invalid-comp.svg",
                    "--min",
                    "0",
                    "min-invariance.json",
                    "min-second.json",
                ],
                "--min with comparison svg",
                [min_root / "min-invalid-comp.svg"],
            ),
            (
                [
                    "--parametrized",
                    "--svg",
                    "min-invalid-param.svg",
                    "--min",
                    "0",
                    "min-invariance.json",
                ],
                "--min with parametrized svg",
                [min_root / "min-invalid-param.svg"],
            ),
            (
                [
                    "--histogram",
                    "--progression",
                    "--svg",
                    "min-invalid-conflict-a.svg",
                    "--min",
                    "0",
                    "min-invariance.json",
                ],
                "--min with conflicting histogram progression svg",
                [min_root / "min-invalid-conflict-a.svg"],
            ),
            (
                [
                    "--svg",
                    "min-invalid-conflict-b.svg",
                    "--html",
                    "min-invalid-conflict-c.html",
                    "--min",
                    "0",
                    "min-invariance.json",
                ],
                "--min with conflicting svg html",
                [
                    min_root / "min-invalid-conflict-b.svg",
                    min_root / "min-invalid-conflict-c.html",
                ],
            ),
            (
                [
                    "--histogram",
                    "--whisker",
                    "--html",
                    "min-invalid-conflict-d.html",
                    "--min",
                    "0",
                    "min-invariance.json",
                ],
                "--min with conflicting histogram whisker html",
                [min_root / "min-invalid-conflict-d.html"],
            ),
        ]
        for validation_args, validation_label, chart_paths in min_validation_cases:
            validation_run = run_plot(binary, validation_args, cwd=min_root)
            assert validation_run.returncode == 2, (
                validation_label,
                validation_run.returncode,
                validation_run.stderr,
            )
            assert validation_run.stdout == "", (
                validation_label,
                validation_run.stdout,
            )
            assert validation_run.stderr.startswith("error:"), (
                validation_label,
                validation_run.stderr,
            )
            assert "Usage: hyperfart-plot " in validation_run.stderr, (
                validation_label,
                validation_run.stderr,
            )
            for chart_path in chart_paths:
                assert not chart_path.exists(), (validation_label, chart_path)
        print(
            "ok: --min/--t-min validation errors exit 2 without stdout or chart files"
        )

    with tempfile.TemporaryDirectory() as max_temp_dir:
        max_root = Path(max_temp_dir)
        max_commands = ["max-a", "max-b", "max-c", "max-d"]
        max_values = {
            "max-a": [-2.0, 0.0, 1.0, 2.0, 3.0, 4.0],
            "max-b": [5.0, 5.0, 5.0, 5.0],
            "max-c": [-1.0, 0.0, 2.0, 4.0, 8.0],
            "max-d": [-3.0, 0.0, 5.0, 10.0],
        }
        max_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": command,
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in max_values[command]
                    ],
                }
                for command in max_commands
            ],
        }
        (max_root / "invariance.json").write_text(
            json.dumps(max_doc, indent=2), encoding="utf-8"
        )
        max_second_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "max-e",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in (-4.0, 0.0, 5.0, 12.0)
                    ],
                }
            ],
        }
        (max_root / "max-second.json").write_text(
            json.dumps(max_second_doc, indent=2), encoding="utf-8"
        )
        max_high_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "max-high",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in (10.0, 20.0)
                    ],
                }
            ],
        }
        (max_root / "max-high.json").write_text(
            json.dumps(max_high_doc, indent=2), encoding="utf-8"
        )
        max_low_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "max-low",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": value,
                                "unit": "second",
                            }
                        }
                        for value in (1.0, 2.0)
                    ],
                }
            ],
        }
        (max_root / "max-low.json").write_text(
            json.dumps(max_low_doc, indent=2), encoding="utf-8"
        )
        max_param_doc = make_param_document([
            make_param_result("max-param-a", [1.0, 2.0, 3.0], "p", 1),
            make_param_result("max-param-b", [4.0, 5.0, 6.0], "p", 2),
        ])
        (max_root / "max-param.json").write_text(
            json.dumps(max_param_doc, indent=2), encoding="utf-8"
        )

        max_form_outputs = []
        for alias in (
            ["--max", "6"],
            ["--max=6"],
            ["--t-max", "6"],
            ["--t-max=6"],
        ):
            max_form_run = run_plot(
                binary,
                [
                    "--histogram",
                    "--bins",
                    "4",
                    *alias,
                    "invariance.json",
                ],
                cwd=max_root,
            )
            assert max_form_run.returncode == 0, (alias, max_form_run.stderr)
            assert max_form_run.stderr == "", (alias, max_form_run.stderr)
            max_form_outputs.append(max_form_run.stdout)
            max_form_sections = parse_output(max_form_run.stdout)
            assert len(max_form_sections) == 1
            for command_index, command_text in enumerate(max_commands):
                max_command = max_form_sections[0]["commands"][command_index]
                check_histogram(
                    max_command,
                    max_values[command_text],
                    4,
                    "max form %s command %d" % (alias, command_index + 1),
                    upper=6.0,
                )
                expected = expected_histogram(
                    max_values[command_text], 4, upper=6.0
                )
                assert max_command["histogram"]["samples"] == len(
                    max_values[command_text]
                )
                assert sum(
                    row["count"] for row in max_command["histogram"]["rows"]
                ) == sum(expected)
            max_rows = max_form_sections[0]["commands"][0]["histogram"][
                "rows"
            ]
            assert [row["count"] for row in max_rows] == [1, 2, 2, 1]
            assert max_rows[0]["range"] == (
                "[-2.000000E+000, 0.000000E+000)"
            )
            assert max_rows[-1]["range"] == (
                "[4.000000E+000, 6.000000E+000]"
            )
            max_b_rows = max_form_sections[0]["commands"][1]["histogram"][
                "rows"
            ]
            assert [row["count"] for row in max_b_rows] == [4, 0, 0, 0]
            assert max_b_rows[0]["range"] == (
                "[5.000000E+000, 5.250000E+000)"
            )
            assert max_b_rows[-1]["range"] == (
                "[5.750000E+000, 6.000000E+000]"
            )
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
            combined_form_run = run_plot(
                binary,
                [
                    "--histogram",
                    "--bins",
                    "4",
                    *alias,
                    "invariance.json",
                ],
                cwd=max_root,
            )
            assert combined_form_run.returncode == 0, (
                alias,
                combined_form_run.stderr,
            )
            assert combined_form_run.stderr == "", (
                alias,
                combined_form_run.stderr,
            )
            combined_form_outputs.append(combined_form_run.stdout)
            combined_sections = parse_output(combined_form_run.stdout)
            assert len(combined_sections) == 1
            for command_index, command_text in enumerate(max_commands):
                combined_command = combined_sections[0]["commands"][
                    command_index
                ]
                check_histogram(
                    combined_command,
                    max_values[command_text],
                    4,
                    "combined form %s command %d"
                    % (alias, command_index + 1),
                    lower=0.0,
                    upper=4.0,
                )
            combined_a_rows = combined_sections[0]["commands"][0]["histogram"][
                "rows"
            ]
            assert [row["count"] for row in combined_a_rows] == [1, 1, 1, 2]
            assert combined_a_rows[0]["range"] == (
                "[0.000000E+000, 1.000000E+000)"
            )
            assert combined_a_rows[-1]["range"] == (
                "[3.000000E+000, 4.000000E+000]"
            )
            combined_b_rows = combined_sections[0]["commands"][1]["histogram"][
                "rows"
            ]
            assert [row["count"] for row in combined_b_rows] == [0, 0, 0, 0]
            assert combined_sections[0]["commands"][1]["histogram"][
                "samples"
            ] == 4
        for combined_output in combined_form_outputs[1:]:
            assert combined_output == combined_form_outputs[0]
        print(
            "ok: combined --min/--max bounds exclude outside, include endpoints, "
            "and allow empty in-range bins"
        )

        max_outside_run = run_plot(
            binary,
            [
                "--histogram",
                "--bins",
                "3",
                "--min",
                "11",
                "--max",
                "20",
                "invariance.json",
            ],
            cwd=max_root,
        )
        assert max_outside_run.returncode == 0, max_outside_run.stderr
        assert max_outside_run.stderr == "", max_outside_run.stderr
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
            assert outside_command["histogram"]["samples"] == len(
                max_values[command_text]
            )
            assert [
                row["count"] for row in outside_command["histogram"]["rows"]
            ] == [0, 0, 0]
            assert outside_command["histogram"]["rows"][0]["range"] == (
                "[1.100000E+001, 1.400000E+001)"
            )
            assert outside_command["histogram"]["rows"][-1]["range"] == (
                "[1.700000E+001, 2.000000E+001]"
            )
        print(
            "ok: range containing no samples yields all-zero bins with retained headers"
        )

        max_multi_run = run_plot(
            binary,
            [
                "--histogram",
                "--bins",
                "4",
                "--max",
                "6",
                "invariance.json",
                "max-second.json",
            ],
            cwd=max_root,
        )
        assert max_multi_run.returncode == 0, max_multi_run.stderr
        max_multi_sections = parse_output(max_multi_run.stdout)
        assert len(max_multi_sections) == 2
        max_multi_values = dict(max_values)
        max_multi_values["max-e"] = [-4.0, 0.0, 5.0, 12.0]
        for file_index, section in enumerate(max_multi_sections):
            commands_for_file = (
                max_commands if file_index == 0 else ["max-e"]
            )
            for command_index, command_text in enumerate(commands_for_file):
                check_histogram(
                    section["commands"][command_index],
                    max_multi_values[command_text],
                    4,
                    "max multi file %d command %d"
                    % (file_index + 1, command_index + 1),
                    upper=6.0,
                )
        max_e_rows = max_multi_sections[1]["commands"][0]["histogram"][
            "rows"
        ]
        assert [row["count"] for row in max_e_rows] == [1, 1, 0, 1]
        assert max_e_rows[0]["range"] == (
            "[-4.000000E+000, -1.500000E+000)"
        )
        assert max_e_rows[-1]["range"] == (
            "[3.500000E+000, 6.000000E+000]"
        )
        print(
            "ok: --max combines with --bins and multiple files using each "
            "command data minimum"
        )

        max_progression_default = run_plot(
            binary,
            ["--histogram", "--progression", "invariance.json"],
            cwd=max_root,
        )
        assert max_progression_default.returncode == 0, (
            max_progression_default.stderr
        )
        max_progression_run = run_plot(
            binary,
            [
                "--histogram",
                "--progression",
                "--max",
                "6",
                "invariance.json",
            ],
            cwd=max_root,
        )
        assert max_progression_run.returncode == 0, max_progression_run.stderr
        max_progression_default_sections = parse_output(
            max_progression_default.stdout
        )
        max_progression_sections = parse_output(max_progression_run.stdout)
        for command_index in range(len(max_commands)):
            assert max_progression_sections[0]["commands"][command_index][
                "progression"
            ] == max_progression_default_sections[0]["commands"][
                command_index
            ]["progression"]
            assert max_progression_sections[0]["commands"][command_index][
                "histogram"
            ] != max_progression_default_sections[0]["commands"][
                command_index
            ]["histogram"]

        max_comp_default = run_plot(
            binary,
            [
                "--histogram",
                "--comparison",
                "invariance.json",
                "invariance.json",
            ],
            cwd=max_root,
        )
        assert max_comp_default.returncode == 0, max_comp_default.stderr
        max_comp_run = run_plot(
            binary,
            [
                "--histogram",
                "--comparison",
                "--min",
                "0",
                "--max",
                "4",
                "invariance.json",
                "invariance.json",
            ],
            cwd=max_root,
        )
        assert max_comp_run.returncode == 0, max_comp_run.stderr
        _, max_comp_default_text, _ = split_comparison_output(
            max_comp_default.stdout
        )
        _, max_comp_text, _ = split_comparison_output(max_comp_run.stdout)
        assert max_comp_text == max_comp_default_text

        max_param_default = run_plot(
            binary,
            ["--histogram", "--parametrized", "max-param.json"],
            cwd=max_root,
        )
        assert max_param_default.returncode == 0, max_param_default.stderr
        max_param_run = run_plot(
            binary,
            [
                "--histogram",
                "--parametrized",
                "--max",
                "5",
                "max-param.json",
            ],
            cwd=max_root,
        )
        assert max_param_run.returncode == 0, max_param_run.stderr
        _, max_param_default_text = split_parametrized_output(
            max_param_default.stdout
        )
        _, max_param_text = split_parametrized_output(max_param_run.stdout)
        assert max_param_text == max_param_default_text
        print(
            "ok: progression, comparison, and parametrized sections stay "
            "unchanged with --max and combined bounds"
        )

        max_svg_path = max_root / "max-upper.svg"
        max_svg_repeat_path = max_root / "max-upper-repeat.svg"
        for svg_target in (max_svg_path, max_svg_repeat_path):
            max_svg_run = run_plot(
                binary,
                [
                    "--max",
                    "6",
                    "--bins",
                    "4",
                    "--svg",
                    svg_target.name,
                    "invariance.json",
                ],
                cwd=max_root,
            )
            assert max_svg_run.returncode == 0, max_svg_run.stderr
            assert max_svg_run.stderr == "", max_svg_run.stderr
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
        assert "[5.000000E+000, 5.250000E+000)" in max_svg_text
        assert "[5.750000E+000, 6.000000E+000]" in max_svg_text

        max_combined_svg_path = max_root / "max-combined.svg"
        max_combined_svg_repeat_path = max_root / "max-combined-repeat.svg"
        for svg_target in (max_combined_svg_path, max_combined_svg_repeat_path):
            max_combined_svg_run = run_plot(
                binary,
                [
                    "--min",
                    "0",
                    "--max",
                    "4",
                    "--bins",
                    "4",
                    "--svg",
                    svg_target.name,
                    "invariance.json",
                ],
                cwd=max_root,
            )
            assert max_combined_svg_run.returncode == 0, (
                max_combined_svg_run.stderr
            )
            assert max_combined_svg_run.stderr == "", (
                max_combined_svg_run.stderr
            )
        assert max_combined_svg_path.read_bytes() == (
            max_combined_svg_repeat_path.read_bytes()
        )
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
        assert "[0.000000E+000, 1.000000E+000)" in max_combined_svg_text
        assert "[3.000000E+000, 4.000000E+000]" in max_combined_svg_text

        max_html_path = max_root / "max-upper.html"
        max_html_repeat_path = max_root / "max-upper-repeat.html"
        for html_target in (max_html_path, max_html_repeat_path):
            max_html_run = run_plot(
                binary,
                [
                    "--max",
                    "6",
                    "--bins",
                    "4",
                    "--html",
                    html_target.name,
                    "invariance.json",
                ],
                cwd=max_root,
            )
            assert max_html_run.returncode == 0, max_html_run.stderr
            assert max_html_run.stderr == "", max_html_run.stderr
        assert max_html_path.read_bytes() == max_html_repeat_path.read_bytes()
        max_html_text = check_html_file(
            max_html_path,
            max_svg_path,
            "hyperfart-plot histogram: time_wall_clock",
            "max upper html",
        )
        assert "[5.000000E+000, 5.250000E+000)" in max_html_text
        assert "[5.750000E+000, 6.000000E+000]" in max_html_text

        max_combined_html_path = max_root / "max-combined.html"
        max_combined_html_repeat_path = max_root / "max-combined-repeat.html"
        for html_target in (
            max_combined_html_path,
            max_combined_html_repeat_path,
        ):
            max_combined_html_run = run_plot(
                binary,
                [
                    "--min",
                    "0",
                    "--max",
                    "4",
                    "--bins",
                    "4",
                    "--html",
                    html_target.name,
                    "invariance.json",
                ],
                cwd=max_root,
            )
            assert max_combined_html_run.returncode == 0, (
                max_combined_html_run.stderr
            )
            assert max_combined_html_run.stderr == "", (
                max_combined_html_run.stderr
            )
        assert max_combined_html_path.read_bytes() == (
            max_combined_html_repeat_path.read_bytes()
        )
        max_combined_html_text = check_html_file(
            max_combined_html_path,
            max_combined_svg_path,
            "hyperfart-plot histogram: time_wall_clock",
            "max combined html",
        )
        assert "[0.000000E+000, 1.000000E+000)" in max_combined_html_text
        assert "[3.000000E+000, 4.000000E+000]" in max_combined_html_text
        print(
            "ok: terminal, SVG, and HTML histogram output applies upper and "
            "combined bounds deterministically"
        )

        max_default_terminal = run_plot(
            binary, ["--histogram", "invariance.json"], cwd=max_root
        )
        assert max_default_terminal.returncode == 0, max_default_terminal.stderr
        assert max_default_terminal.stderr == "", max_default_terminal.stderr
        max_default_terminal_bytes = max_default_terminal.stdout.encode("utf-8")
        assert len(max_default_terminal_bytes) == 4028, len(
            max_default_terminal_bytes
        )
        assert hashlib.sha256(max_default_terminal_bytes).hexdigest() == (
            "d708bd3d2d455444854e1451aa064c89f313eebdbd7f652525267bcb3d044866"
        )

        max_default_svg_path = max_root / "max-default.svg"
        max_default_svg_run = run_plot(
            binary,
            ["--svg", max_default_svg_path.name, "invariance.json"],
            cwd=max_root,
        )
        assert max_default_svg_run.returncode == 0, max_default_svg_run.stderr
        max_default_svg_bytes = max_default_svg_path.read_bytes()
        assert len(max_default_svg_bytes) == 6144, len(max_default_svg_bytes)
        assert hashlib.sha256(max_default_svg_bytes).hexdigest() == (
            "3b8aa41e6f0322da869d8b81f8d31165fb96a0988b885d081a662c1a3316069a"
        )

        max_default_html_path = max_root / "max-default.html"
        max_default_html_run = run_plot(
            binary,
            ["--html", max_default_html_path.name, "invariance.json"],
            cwd=max_root,
        )
        assert max_default_html_run.returncode == 0, max_default_html_run.stderr
        max_default_html_bytes = max_default_html_path.read_bytes()
        assert len(max_default_html_bytes) == 6256, len(max_default_html_bytes)
        assert hashlib.sha256(max_default_html_bytes).hexdigest() == (
            "529ace670abf93bc3954976578964e3d86d16c0ca00e776e49b28320086705ab"
        )

        max_min_terminal = run_plot(
            binary,
            ["--histogram", "--bins", "4", "--min", "0", "invariance.json"],
            cwd=max_root,
        )
        assert max_min_terminal.returncode == 0, max_min_terminal.stderr
        max_min_terminal_bytes = max_min_terminal.stdout.encode("utf-8")
        assert len(max_min_terminal_bytes) == 3037, len(
            max_min_terminal_bytes
        )
        assert hashlib.sha256(max_min_terminal_bytes).hexdigest() == (
            "1eb109d5d7018131dcdfd343a7568920c6b3d79c7685ab031f03b3d3b327f77c"
        )

        max_min_svg_path = max_root / "max-min.svg"
        max_min_svg_run = run_plot(
            binary,
            [
                "--min",
                "0",
                "--bins",
                "4",
                "--svg",
                max_min_svg_path.name,
                "invariance.json",
            ],
            cwd=max_root,
        )
        assert max_min_svg_run.returncode == 0, max_min_svg_run.stderr
        max_min_svg_bytes = max_min_svg_path.read_bytes()
        assert len(max_min_svg_bytes) == 3778, len(max_min_svg_bytes)
        assert hashlib.sha256(max_min_svg_bytes).hexdigest() == (
            "8969a699a8fb7553b7091bfa9b36248c2f91ce0e49150c590167681d09727416"
        )

        max_min_html_path = max_root / "max-min.html"
        max_min_html_run = run_plot(
            binary,
            [
                "--min",
                "0",
                "--bins",
                "4",
                "--html",
                max_min_html_path.name,
                "invariance.json",
            ],
            cwd=max_root,
        )
        assert max_min_html_run.returncode == 0, max_min_html_run.stderr
        max_min_html_bytes = max_min_html_path.read_bytes()
        assert len(max_min_html_bytes) == 3890, len(max_min_html_bytes)
        assert hashlib.sha256(max_min_html_bytes).hexdigest() == (
            "d8683d97a6aa4a89b3af7a295bad6558460f7222ad9a5bd48df34593ff29bc5b"
        )
        print(
            "ok: default and --min lower-bound histogram bytes match pre-change "
            "pinned hashes"
        )

        max_validation_cases = [
            (["--histogram", "--max"], "missing --max value", []),
            (["--histogram", "--t-max"], "missing --t-max value", []),
            (["--histogram", "--max="], "empty --max= value", []),
            (["--histogram", "--t-max="], "empty --t-max= value", []),
            (["--histogram", "--max", ""], "empty separate --max value", []),
            (
                ["--histogram", "--max", "abc", "invariance.json"],
                "invalid --max text",
                [],
            ),
            (
                ["--histogram", "--max=1x", "invariance.json"],
                "invalid --max= text",
                [],
            ),
            (
                ["--histogram", "--max", "1.", "invariance.json"],
                "invalid trailing decimal point",
                [],
            ),
            (
                ["--histogram", "--max", ".5", "invariance.json"],
                "invalid leading decimal point",
                [],
            ),
            (
                ["--histogram", "--max", "nan", "invariance.json"],
                "nan --max",
                [],
            ),
            (
                ["--histogram", "--max=inf", "invariance.json"],
                "inf --max",
                [],
            ),
            (
                ["--histogram", "--t-max", "-inf", "invariance.json"],
                "-inf --t-max",
                [],
            ),
            (
                ["--histogram", "--max", "1e999", "invariance.json"],
                "overflow non-finite --max",
                [],
            ),
            (
                [
                    "--histogram",
                    "--max",
                    "0",
                    "--max",
                    "1",
                    "invariance.json",
                ],
                "duplicate --max",
                [],
            ),
            (
                [
                    "--histogram",
                    "--max=0",
                    "--max=1",
                    "invariance.json",
                ],
                "duplicate --max equals",
                [],
            ),
            (
                [
                    "--histogram",
                    "--t-max",
                    "0",
                    "--t-max",
                    "1",
                    "invariance.json",
                ],
                "duplicate --t-max",
                [],
            ),
            (
                [
                    "--histogram",
                    "--max",
                    "0",
                    "--t-max",
                    "1",
                    "invariance.json",
                ],
                "duplicate mixed max aliases",
                [],
            ),
            (
                [
                    "--histogram",
                    "--max=0",
                    "--t-max=1",
                    "invariance.json",
                ],
                "duplicate mixed max alias equals",
                [],
            ),
            (
                ["--histogram", "--max", "1", "max-low.json"],
                "upper equal data minimum",
                [],
            ),
            (
                ["--histogram", "--max", "0", "max-low.json"],
                "upper below data minimum",
                [],
            ),
            (
                ["--histogram", "--max", "10", "max-high.json"],
                "upper equal single command minimum",
                [],
            ),
            (
                [
                    "--histogram",
                    "--max",
                    "5",
                    "max-low.json",
                    "max-high.json",
                ],
                "later input file upper too low",
                [],
            ),
            (
                [
                    "--max",
                    "1",
                    "--svg",
                    "max-invalid-upper.svg",
                    "max-low.json",
                ],
                "svg upper equal minimum writes no file",
                [max_root / "max-invalid-upper.svg"],
            ),
            (
                [
                    "--max",
                    "1",
                    "--html",
                    "max-invalid-upper.html",
                    "max-low.json",
                ],
                "html upper equal minimum writes no file",
                [max_root / "max-invalid-upper.html"],
            ),
            (
                [
                    "--histogram",
                    "--min",
                    "4",
                    "--max",
                    "4",
                    "invariance.json",
                ],
                "min equal max",
                [],
            ),
            (
                [
                    "--histogram",
                    "--min",
                    "5",
                    "--max",
                    "4",
                    "invariance.json",
                ],
                "min above max",
                [],
            ),
            (
                [
                    "--histogram",
                    "--t-min=2",
                    "--t-max=1",
                    "invariance.json",
                ],
                "t-min above t-max",
                [],
            ),
            (
                ["--max", "6", "invariance.json"],
                "--max without histogram",
                [],
            ),
            (
                ["--max=6", "invariance.json"],
                "--max= without histogram",
                [],
            ),
            (
                ["--t-max", "6", "invariance.json"],
                "--t-max without histogram",
                [],
            ),
            (
                ["--progression", "--max", "6", "invariance.json"],
                "--max with progression",
                [],
            ),
            (
                ["--whisker", "--max", "6", "invariance.json"],
                "--max with whisker",
                [],
            ),
            (
                [
                    "--comparison",
                    "--max",
                    "6",
                    "invariance.json",
                    "max-second.json",
                ],
                "--max with comparison",
                [],
            ),
            (
                ["--parametrized", "--max", "6", "max-param.json"],
                "--max with parametrized",
                [],
            ),
            (
                [
                    "--progression",
                    "--svg",
                    "max-invalid-prog.svg",
                    "--max",
                    "6",
                    "invariance.json",
                ],
                "--max with progression svg",
                [max_root / "max-invalid-prog.svg"],
            ),
            (
                [
                    "--whisker",
                    "--svg",
                    "max-invalid-whisk.svg",
                    "--max",
                    "6",
                    "invariance.json",
                ],
                "--max with whisker svg",
                [max_root / "max-invalid-whisk.svg"],
            ),
            (
                [
                    "--comparison",
                    "--svg",
                    "max-invalid-comp.svg",
                    "--max",
                    "6",
                    "invariance.json",
                    "max-second.json",
                ],
                "--max with comparison svg",
                [max_root / "max-invalid-comp.svg"],
            ),
            (
                [
                    "--parametrized",
                    "--svg",
                    "max-invalid-param.svg",
                    "--max",
                    "6",
                    "max-param.json",
                ],
                "--max with parametrized svg",
                [max_root / "max-invalid-param.svg"],
            ),
            (
                [
                    "--histogram",
                    "--progression",
                    "--svg",
                    "max-invalid-conflict-a.svg",
                    "--max",
                    "6",
                    "invariance.json",
                ],
                "--max with conflicting histogram progression svg",
                [max_root / "max-invalid-conflict-a.svg"],
            ),
            (
                [
                    "--svg",
                    "max-invalid-conflict-b.svg",
                    "--html",
                    "max-invalid-conflict-c.html",
                    "--max",
                    "6",
                    "invariance.json",
                ],
                "--max with conflicting svg html",
                [
                    max_root / "max-invalid-conflict-b.svg",
                    max_root / "max-invalid-conflict-c.html",
                ],
            ),
            (
                [
                    "--histogram",
                    "--whisker",
                    "--html",
                    "max-invalid-conflict-d.html",
                    "--max",
                    "6",
                    "invariance.json",
                ],
                "--max with conflicting histogram whisker html",
                [max_root / "max-invalid-conflict-d.html"],
            ),
        ]
        for validation_args, validation_label, chart_paths in max_validation_cases:
            validation_run = run_plot(binary, validation_args, cwd=max_root)
            assert validation_run.returncode == 2, (
                validation_label,
                validation_run.returncode,
                validation_run.stderr,
            )
            assert validation_run.stdout == "", (
                validation_label,
                validation_run.stdout,
            )
            assert validation_run.stderr.startswith("error:"), (
                validation_label,
                validation_run.stderr,
            )
            assert "Usage: hyperfart-plot " in validation_run.stderr, (
                validation_label,
                validation_run.stderr,
            )
            for chart_path in chart_paths:
                assert not chart_path.exists(), (validation_label, chart_path)
        print(
            "ok: --max/--t-max validation errors exit 2 without stdout or chart files"
        )

    with tempfile.TemporaryDirectory() as title_temp_dir:
        title_root = Path(title_temp_dir)
        (title_root / "hyperfine.json").write_text(
            json.dumps(hyperfine_doc, indent=2), encoding="utf-8"
        )
        (title_root / "progression.json").write_text(
            json.dumps(progression_doc, indent=2), encoding="utf-8"
        )
        (title_root / "whisker.json").write_text(
            json.dumps(whisker_doc, indent=2), encoding="utf-8"
        )
        (title_root / "c1.json").write_text(
            json.dumps(comp1_doc), encoding="utf-8"
        )
        (title_root / "c2.json").write_text(
            json.dumps(comp2_doc), encoding="utf-8"
        )
        (title_root / "pa.json").write_text(
            json.dumps(param_a_doc, indent=2), encoding="utf-8"
        )
        (title_root / "pb.json").write_text(
            json.dumps(param_b_doc, indent=2), encoding="utf-8"
        )
        title_special = "a & b < c > d \" e ' f\u0001"
        title_special_escaped = (
            "a &amp; b &lt; c &gt; d &quot; e &apos; f\ufffd"
        )
        title_special_parsed = title_special.replace("\u0001", "\ufffd")
        title_plain = "baseline vs candidate"
        default_chart_cases = (
            (
                "histogram",
                [],
                ["--histogram"],
                ["hyperfine.json"],
                "<title>hyperfart-plot histogram: time_wall_clock</title>",
                2482,
                "d45ecba267eab0f4a77832f8e9542b71e843d3f48227daa4b90f2e71512d0538",
                4689,
                "409af0eb0c365003d8f144ae389efe42774b234cce67b06ced60578662151ef0",
                4801,
                "023ed1e61bf00d5c4b5b3f125dff90955f71fd1b7bb5fc7a410f6983cf89ad41",
            ),
            (
                "progression",
                ["--progression"],
                ["--progression"],
                ["progression.json"],
                "<title>hyperfart-plot progression: time_wall_clock</title>",
                4172,
                "c066507f54ddeb434950a4cad3e1574e2c1b85936843c30c9c4fbf5b28d4a2df",
                4133,
                "230ca16e83c3ef738409b2b17f9fb916def3fafd6737b0d8fd5a92aada2780c9",
                4247,
                "6ec0925dca634073c99ff599ea37270cb21b15f17023de5d2bf7c7c399451080",
            ),
            (
                "whisker",
                ["--whisker"],
                ["--whisker"],
                ["whisker.json"],
                "<title>hyperfart-plot whisker: time_wall_clock</title>",
                3779,
                "966540c95bb524e5b18feba830d99899d2f598ae9f03c3015e3f80040ca576ac",
                7491,
                "72529abf29955d41c0b9b6ca98b2cb516331f4da6e421624cd9d1f8382bd6c2e",
                7601,
                "51a9af0bcb0ece7e33ab6118f3cb94969d1d263206caf8a4e7782246dc8a2ccb",
            ),
            (
                "comparison",
                ["--comparison"],
                ["--comparison"],
                ["c1.json", "c2.json"],
                "<title>hyperfart-plot comparison: time_wall_clock</title>",
                1306,
                "03ab5f8fcfe4c3f6b4fe3d9a2e8cb3c32677b146504f1a539cb0721fd0bb0255",
                1784,
                "7365a04d9e89692d0667a1719eba163b7acf99a1bb76e090c3b9f63ac9229a72",
                1897,
                "db5fbda30f39cd09607844d73086b72411e08645959ea748af28533216fabd26",
            ),
            (
                "parametrized",
                ["--parametrized"],
                ["--parametrized"],
                ["pa.json", "pb.json"],
                "<title>hyperfart-plot parametrized: p vs time_wall_clock</title>",
                1594,
                "4ba3ab574fe0ddbd6b9fb4db20fceb72d2e42398040517724df9112b65ccb85b",
                2726,
                "2cb3643380e9188f7e2d16debecfb2e53068adb0e705de90e28b99e5d4ee0156",
                2846,
                "7cc405d3ca8a01988307d700ed3225210b544f1005474037b356901140d9107b",
            ),
        )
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
            terminal_run = run_plot(
                binary, terminal_chart_opts + chart_inputs, cwd=title_root
            )
            assert terminal_run.returncode == 0, (
                chart_name,
                terminal_run.stderr,
            )
            assert terminal_run.stderr == "", (chart_name, terminal_run.stderr)
            terminal_bytes = terminal_run.stdout.encode("utf-8")
            normalized_terminal = TERMINAL_FLOAT_RE.sub(
                b"<FLOAT>", terminal_bytes
            )
            assert len(normalized_terminal) == term_size, (
                chart_name,
                len(normalized_terminal),
            )
            assert (
                hashlib.sha256(normalized_terminal).hexdigest() == term_sha
            ), chart_name
            default_svg = title_root / ("title-default-" + chart_name + ".svg")
            svg_run = run_plot(
                binary,
                chart_opts + ["--svg", str(default_svg)] + chart_inputs,
                cwd=title_root,
            )
            assert svg_run.returncode == 0, (chart_name, svg_run.stderr)
            assert svg_run.stderr == "", (chart_name, svg_run.stderr)
            svg_bytes = default_svg.read_bytes()
            assert len(svg_bytes) == svg_size, (chart_name, len(svg_bytes))
            assert hashlib.sha256(svg_bytes).hexdigest() == svg_sha, chart_name
            assert default_title.encode("utf-8") in svg_bytes, chart_name
            default_html = title_root / ("title-default-" + chart_name + ".html")
            html_run = run_plot(
                binary,
                chart_opts + ["--html", str(default_html)] + chart_inputs,
                cwd=title_root,
            )
            assert html_run.returncode == 0, (chart_name, html_run.stderr)
            assert html_run.stderr == "", (chart_name, html_run.stderr)
            html_bytes = default_html.read_bytes()
            assert len(html_bytes) == html_size, (chart_name, len(html_bytes))
            assert hashlib.sha256(html_bytes).hexdigest() == html_sha, chart_name
            assert html_bytes.count(default_title.encode("utf-8")) == 2, (
                chart_name
            )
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
            terminal_bytes, default_svg_bytes, default_html_bytes, _ = (
                default_outputs[chart_name]
            )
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
                expected_title_line = (
                    "<title>" + expected_escaped + "</title>"
                )
                svg_path = title_root / ("title-%s-%s.svg" % (
                    chart_name, title_form
                ))
                svg_run = run_plot(
                    binary,
                    chart_opts + ["--svg", str(svg_path)] + title_args
                    + chart_inputs,
                    cwd=title_root,
                )
                assert svg_run.returncode == 0, (label, svg_run.stderr)
                assert svg_run.stderr == "", (label, svg_run.stderr)
                svg_bytes = svg_path.read_bytes()
                assert svg_bytes.count(b"<title>") == 1, label
                assert (
                    expected_title_line.encode("utf-8") + b"\n"
                ) in svg_bytes, label
                assert (
                    "hyperfart-plot " + chart_name + ":"
                ).encode("utf-8") not in svg_bytes, label
                assert b"\x01" not in svg_bytes, label
                svg_root = ET.fromstring(svg_bytes.decode("utf-8"))
                svg_titles = svg_root.findall(ns + "title")
                assert len(svg_titles) == 1, label
                assert (svg_titles[0].text or "") == title_parsed, label
                assert default_svg_bytes.replace(
                    default_title.encode("utf-8"),
                    expected_title_line.encode("utf-8"),
                ) == svg_bytes, label

                svg_repeat = title_root / ("title-%s-%s-repeat.svg" % (
                    chart_name, title_form
                ))
                svg_repeat_run = run_plot(
                    binary,
                    chart_opts + ["--svg", str(svg_repeat)] + title_args
                    + chart_inputs,
                    cwd=title_root,
                )
                assert svg_repeat_run.returncode == 0, (
                    label,
                    svg_repeat_run.stderr,
                )
                assert svg_repeat.read_bytes() == svg_bytes, label
                assert svg_repeat_run.stdout == svg_run.stdout, label

                html_path = title_root / ("title-%s-%s.html" % (
                    chart_name, title_form
                ))
                html_run = run_plot(
                    binary,
                    chart_opts + ["--html", str(html_path)] + title_args
                    + chart_inputs,
                    cwd=title_root,
                )
                assert html_run.returncode == 0, (label, html_run.stderr)
                assert html_run.stderr == "", (label, html_run.stderr)
                check_html_file(
                    html_path,
                    svg_path,
                    expected_escaped,
                    label + " html",
                )
                html_bytes = html_path.read_bytes()
                assert html_bytes.count(b"<title>") == 2, label
                assert default_html_bytes.replace(
                    default_title.encode("utf-8"),
                    expected_title_line.encode("utf-8"),
                ) == html_bytes, label
                html_repeat = title_root / ("title-%s-%s-repeat.html" % (
                    chart_name, title_form
                ))
                html_repeat_run = run_plot(
                    binary,
                    chart_opts + ["--html", str(html_repeat)] + title_args
                    + chart_inputs,
                    cwd=title_root,
                )
                assert html_repeat_run.returncode == 0, (
                    label,
                    html_repeat_run.stderr,
                )
                assert html_repeat.read_bytes() == html_bytes, label
                assert html_repeat_run.stdout == html_run.stdout, label

                terminal_svg = title_root / ("title-%s-%s-terminal.svg" % (
                    chart_name, title_form
                ))
                terminal_title_run = run_plot(
                    binary,
                    terminal_chart_opts
                    + ["--svg", str(terminal_svg)]
                    + title_args
                    + chart_inputs,
                    cwd=title_root,
                )
                assert terminal_title_run.returncode == 0, (
                    label,
                    terminal_title_run.stderr,
                )
                assert terminal_title_run.stderr == "", (
                    label,
                    terminal_title_run.stderr,
                )
                assert terminal_title_run.stdout.encode("utf-8") == (
                    terminal_bytes
                ), label
        print(
            "ok: --title sets escaped SVG and HTML titles for all four chart "
            "types with unchanged terminal output"
        )

        title_error_cases = [
            (
                ["--svg", "title-invalid-missing.svg", "hyperfine.json",
                 "--title"],
                "missing --title value",
                title_root / "title-invalid-missing.svg",
            ),
            (
                ["--svg", "title-invalid-empty.svg", "--title", "",
                 "hyperfine.json"],
                "empty separate --title value",
                title_root / "title-invalid-empty.svg",
            ),
            (
                ["--svg", "title-invalid-empty-eq.svg", "--title=",
                 "hyperfine.json"],
                "empty equals --title value",
                title_root / "title-invalid-empty-eq.svg",
            ),
            (
                ["--svg", "title-invalid-dup.svg", "--title", "a",
                 "--title", "b", "hyperfine.json"],
                "duplicate separate --title",
                title_root / "title-invalid-dup.svg",
            ),
            (
                ["--svg", "title-invalid-dup-eq.svg", "--title=a",
                 "--title=b", "hyperfine.json"],
                "duplicate equals --title",
                title_root / "title-invalid-dup-eq.svg",
            ),
            (
                ["--svg", "title-invalid-dup-mixed.svg", "--title", "a",
                 "--title=b", "hyperfine.json"],
                "duplicate mixed --title",
                title_root / "title-invalid-dup-mixed.svg",
            ),
            (
                ["--svg", "title-invalid-dup-mixed2.svg", "--title=a",
                 "--title", "b", "hyperfine.json"],
                "duplicate mixed --title equals first",
                title_root / "title-invalid-dup-mixed2.svg",
            ),
            (
                ["--title", "x", "hyperfine.json"],
                "--title without svg or html",
                None,
            ),
            (
                ["--histogram", "--title=x", "hyperfine.json"],
                "--title equals without svg or html",
                None,
            ),
            (
                ["--parametrized", "--svg", "title-invalid-param.svg",
                 "--title", "x", "pa.json"],
                "--title with parametrized svg",
                title_root / "title-invalid-param.svg",
            ),
            (
                ["--parametrized", "--html", "title-invalid-param.html",
                 "--title=x", "pa.json"],
                "--title with parametrized html",
                title_root / "title-invalid-param.html",
            ),
            (
                ["--parametrized", "--title", "x", "pa.json"],
                "--title with parametrized terminal",
                None,
            ),
        ]
        for args, label, target in title_error_cases:
            failed = run_plot(binary, args, cwd=title_root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert failed.stderr.startswith("error:"), (label, failed.stderr)
            assert "Usage: hyperfart-plot " in failed.stderr, (
                label,
                failed.stderr,
            )
            assert not (title_root / "title-invalid-param.svg").exists(), label
            assert not (title_root / "title-invalid-param.html").exists(), label
            if target is not None:
                assert not target.exists(), (label, target)
        print(
            "ok: --title validation errors exit 2 without stdout or chart files"
        )

    with tempfile.TemporaryDirectory() as log_temp_dir:
        log_root = Path(log_temp_dir)
        log_values = {
            "log-a": [0.0] * 15 + [1.0] * 3 + [2.0],
            "log-b": [0.0] * 7 + [1.0] * 3 + [2.0],
            "log-equal": [5.0, 5.0, 5.0],
        }
        log_commands = ["log-a", "log-b"]

        def write_log_doc(path: Path, commands: list[str]) -> None:
            document = {
                "schema_version": 2,
                "metadata": {"hyperfine_version": "2.0.0"},
                "primary_metric": "time_wall_clock",
                "results": [
                    {
                        "command": command,
                        "measurements": [
                            {
                                "time_wall_clock": {
                                    "value": value,
                                    "unit": "second",
                                }
                            }
                            for value in log_values[command]
                        ],
                    }
                    for command in commands
                ],
            }
            path.write_text(
                json.dumps(document, indent=2), encoding="utf-8"
            )

        write_log_doc(log_root / "log_a.json", ["log-a"])
        write_log_doc(log_root / "log_b.json", ["log-b"])
        write_log_doc(log_root / "log_multi.json", log_commands)
        write_log_doc(log_root / "log_equal.json", ["log-equal"])

        log_hist_run = run_plot(
            binary,
            ["--histogram", "--log-count", "--bins", "4", "--max", "4",
             "log_a.json"],
            cwd=log_root,
        )
        assert log_hist_run.returncode == 0, log_hist_run.stderr
        assert log_hist_run.stderr == "", log_hist_run.stderr
        log_hist_sections = parse_output(log_hist_run.stdout)
        assert len(log_hist_sections) == 1
        check_log_histogram(
            log_hist_sections[0]["commands"][0],
            log_values["log-a"],
            4,
            "log terminal single file",
            upper=4.0,
        )
        log_hist_repeat = run_plot(
            binary,
            ["--histogram", "--log-count", "--bins", "4", "--max", "4",
             "log_a.json"],
            cwd=log_root,
        )
        assert log_hist_repeat.returncode == 0, log_hist_repeat.stderr
        assert log_hist_repeat.stdout == log_hist_run.stdout

        default_hist_run = run_plot(
            binary,
            ["--histogram", "--bins", "4", "--max", "4", "log_a.json"],
            cwd=log_root,
        )
        assert default_hist_run.returncode == 0, default_hist_run.stderr
        assert default_hist_run.stderr == "", default_hist_run.stderr
        default_hist_bytes = default_hist_run.stdout.encode("utf-8")
        assert len(default_hist_bytes) == 659, len(default_hist_bytes)
        assert hashlib.sha256(default_hist_bytes).hexdigest() == (
            "6c2a2d5e1fc4dd3c22fc8abded54b8cd9f7b11253fbae8ab919570260afa15ea"
        )
        default_hist_sections = parse_output(default_hist_run.stdout)
        default_rows = (
            default_hist_sections[0]["commands"][0]["histogram"]["rows"]
        )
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

        multi_log_run = run_plot(
            binary,
            ["--histogram", "--log-count", "--bins", "4", "--max", "4",
             "log_a.json", "log_b.json"],
            cwd=log_root,
        )
        assert multi_log_run.returncode == 0, multi_log_run.stderr
        assert multi_log_run.stderr == "", multi_log_run.stderr
        multi_log_sections = parse_output(multi_log_run.stdout)
        assert len(multi_log_sections) == 2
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
        multi_default_run = run_plot(
            binary,
            ["--histogram", "--bins", "4", "--max", "4",
             "log_a.json", "log_b.json"],
            cwd=log_root,
        )
        assert multi_default_run.returncode == 0, multi_default_run.stderr
        multi_default_sections = parse_output(multi_default_run.stdout)
        for default_section, log_section in zip(
            multi_default_sections, multi_log_sections
        ):
            default_rows = default_section["commands"][0]["histogram"][
                "rows"
            ]
            log_rows = log_section["commands"][0]["histogram"]["rows"]
            assert [
                (row["range"], row["count"]) for row in default_rows
            ] == [(row["range"], row["count"]) for row in log_rows]

        bounded_run = run_plot(
            binary,
            ["--histogram", "--log-count", "--bins", "4", "--min", "0",
             "--max", "4", "log_a.json"],
            cwd=log_root,
        )
        assert bounded_run.returncode == 0, bounded_run.stderr
        bounded_sections = parse_output(bounded_run.stdout)
        check_log_histogram(
            bounded_sections[0]["commands"][0],
            log_values["log-a"],
            4,
            "log terminal bounded",
            lower=0.0,
            upper=4.0,
        )
        bounded_plain_run = run_plot(
            binary,
            ["--histogram", "--bins", "4", "--min", "0", "--max", "4",
             "log_a.json"],
            cwd=log_root,
        )
        assert bounded_plain_run.returncode == 0, bounded_plain_run.stderr
        bounded_plain_sections = parse_output(bounded_plain_run.stdout)
        plain_rows = bounded_plain_sections[0]["commands"][0][
            "histogram"
        ]["rows"]
        log_rows = bounded_sections[0]["commands"][0]["histogram"]["rows"]
        assert [(row["range"], row["count"]) for row in plain_rows] == [
            (row["range"], row["count"]) for row in log_rows
        ]

        zero_run = run_plot(
            binary,
            ["--histogram", "--log-count", "--bins", "2", "--min", "10",
             "--max", "20", "log_a.json"],
            cwd=log_root,
        )
        assert zero_run.returncode == 0, zero_run.stderr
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

        equal_run = run_plot(
            binary,
            ["--histogram", "--log-count", "log_equal.json"],
            cwd=log_root,
        )
        assert equal_run.returncode == 0, equal_run.stderr
        equal_sections = parse_output(equal_run.stdout)
        equal_command = equal_sections[0]["commands"][0]
        assert equal_command["histogram"]["bins"] == 1
        assert equal_command["histogram"]["rows"][0]["count"] == 3
        assert len(equal_command["histogram"]["rows"][0]["bar"]) == 40
        check_log_histogram(
            equal_command,
            log_values["log-equal"],
            10,
            "log terminal all-equal",
        )

        log_svg_path = log_root / "log-multi.svg"
        log_svg_run = run_plot(
            binary,
            ["--svg", str(log_svg_path), "--log-count", "--bins", "4",
             "--max", "4", "log_multi.json"],
            cwd=log_root,
        )
        assert log_svg_run.returncode == 0, log_svg_run.stderr
        assert log_svg_run.stderr == "", log_svg_run.stderr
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
        default_svg_run = run_plot(
            binary,
            ["--svg", str(default_svg_path), "--bins", "4", "--max", "4",
             "log_multi.json"],
            cwd=log_root,
        )
        assert default_svg_run.returncode == 0, default_svg_run.stderr
        assert default_svg_run.stderr == "", default_svg_run.stderr
        default_svg_text = default_svg_path.read_text(encoding="utf-8")
        assert log_svg_text != default_svg_text
        assert normalized_log_svg(log_svg_text) == normalized_log_svg(
            default_svg_text
        )
        log_svg_repeat = log_root / "log-multi-repeat.svg"
        log_svg_repeat_run = run_plot(
            binary,
            ["--svg", str(log_svg_repeat), "--log-count", "--bins", "4",
             "--max", "4", "log_multi.json"],
            cwd=log_root,
        )
        assert log_svg_repeat_run.returncode == 0, (
            log_svg_repeat_run.stderr
        )
        assert log_svg_repeat.read_bytes() == log_svg_path.read_bytes()

        log_html_path = log_root / "log-multi.html"
        log_html_run = run_plot(
            binary,
            ["--html", str(log_html_path), "--log-count", "--bins", "4",
             "--max", "4", "log_multi.json"],
            cwd=log_root,
        )
        assert log_html_run.returncode == 0, log_html_run.stderr
        assert log_html_run.stderr == "", log_html_run.stderr
        check_html_file(
            log_html_path,
            log_svg_path,
            "hyperfart-plot histogram: time_wall_clock",
            "log html multi command",
        )
        log_html_repeat = log_root / "log-multi-repeat.html"
        log_html_repeat_run = run_plot(
            binary,
            ["--html", str(log_html_repeat), "--log-count", "--bins", "4",
             "--max", "4", "log_multi.json"],
            cwd=log_root,
        )
        assert log_html_repeat_run.returncode == 0, (
            log_html_repeat_run.stderr
        )
        assert log_html_repeat.read_bytes() == log_html_path.read_bytes()

        log_a_svg_path = log_root / "log-a.svg"
        log_a_svg_run = run_plot(
            binary,
            ["--svg", str(log_a_svg_path), "--log-count", "--bins", "4",
             "--max", "4", "log_a.json"],
            cwd=log_root,
        )
        assert log_a_svg_run.returncode == 0, log_a_svg_run.stderr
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
        log_b_svg_run = run_plot(
            binary,
            ["--svg", str(log_b_svg_path), "--log-count", "--bins", "4",
             "--max", "4", "log_b.json"],
            cwd=log_root,
        )
        assert log_b_svg_run.returncode == 0, log_b_svg_run.stderr
        check_log_svg(
            log_b_svg_path,
            "time_wall_clock",
            ["log-b"],
            log_values,
            4,
            "log svg second file",
            upper=4.0,
        )
        log_b_html_run = run_plot(
            binary,
            ["--html", str(log_b_html_path), "--log-count", "--bins", "4",
             "--max", "4", "log_b.json"],
            cwd=log_root,
        )
        assert log_b_html_run.returncode == 0, log_b_html_run.stderr
        check_html_file(
            log_b_html_path,
            log_b_svg_path,
            "hyperfart-plot histogram: time_wall_clock",
            "log html second file",
        )

        equal_svg_path = log_root / "log-equal.svg"
        equal_svg_run = run_plot(
            binary,
            ["--svg", str(equal_svg_path), "--log-count",
             "log_equal.json"],
            cwd=log_root,
        )
        assert equal_svg_run.returncode == 0, equal_svg_run.stderr
        check_log_svg(
            equal_svg_path,
            "time_wall_clock",
            ["log-equal"],
            log_values,
            10,
            "log svg all-equal",
        )

        default_svg_single = log_root / "log-a-default.svg"
        default_svg_single_run = run_plot(
            binary,
            ["--svg", str(default_svg_single), "--bins", "4", "--max", "4",
             "log_a.json"],
            cwd=log_root,
        )
        assert default_svg_single_run.returncode == 0, (
            default_svg_single_run.stderr
        )
        assert default_svg_single.stat().st_size == 1130
        assert hashlib.sha256(default_svg_single.read_bytes()).hexdigest() == (
            "c14acf134a04b02ef1844c38ab29a53c32314d4eb48e4dbfe5aba78d0003b80c"
        )
        default_html_single = log_root / "log-a-default.html"
        default_html_single_run = run_plot(
            binary,
            ["--html", str(default_html_single), "--bins", "4", "--max",
             "4", "log_a.json"],
            cwd=log_root,
        )
        assert default_html_single_run.returncode == 0, (
            default_html_single_run.stderr
        )
        assert default_html_single.stat().st_size == 1242
        assert hashlib.sha256(default_html_single.read_bytes()).hexdigest() == (
            "429c5821e23cee76fd2399e9992a6d3ba6bd8b82f9ac00be00e37c280e05be39"
        )

        combo_plain_run = run_plot(
            binary,
            ["--histogram", "--progression", "--bins", "4", "--max", "4",
             "log_a.json"],
            cwd=log_root,
        )
        assert combo_plain_run.returncode == 0, combo_plain_run.stderr
        combo_log_run = run_plot(
            binary,
            ["--histogram", "--progression", "--log-count", "--bins", "4",
             "--max", "4", "log_a.json"],
            cwd=log_root,
        )
        assert combo_log_run.returncode == 0, combo_log_run.stderr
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
        title_log_run = run_plot(
            binary,
            ["--svg", str(title_log_svg), "--title", "a & b < c",
             "--log-count", "--bins", "4", "--max", "4", "log_multi.json"],
            cwd=log_root,
        )
        assert title_log_run.returncode == 0, title_log_run.stderr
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
        title_default_run = run_plot(
            binary,
            ["--svg", str(title_default_svg), "--title", "a & b < c",
             "--bins", "4", "--max", "4", "log_multi.json"],
            cwd=log_root,
        )
        assert title_default_run.returncode == 0, title_default_run.stderr
        assert normalized_log_svg(title_log_text) == normalized_log_svg(
            title_default_svg.read_text(encoding="utf-8")
        )
        title_log_html = log_root / "log-title.html"
        title_log_html_run = run_plot(
            binary,
            ["--html", str(title_log_html), "--title", "a & b < c",
             "--log-count", "--bins", "4", "--max", "4", "log_multi.json"],
            cwd=log_root,
        )
        assert title_log_html_run.returncode == 0, (
            title_log_html_run.stderr
        )
        check_html_file(
            title_log_html,
            title_log_svg,
            "a &amp; b &lt; c",
            "log html with title",
        )

        log_error_cases = [
            (
                ["--histogram", "--log-count", "--log-count", "log_a.json"],
                "duplicate --log-count",
                "error: option '--log-count' specified more than once",
                [],
            ),
            (
                ["--log-count=1", "log_a.json"],
                "--log-count equals",
                "error: unknown option '--log-count=1'",
                [],
            ),
            (
                ["--log-count", "log_a.json"],
                "--log-count without histogram",
                "error: option '--log-count' requires",
                [],
            ),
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
                ["--comparison", "--log-count", "log_a.json",
                 "log_b.json"],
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
                ["--progression", "--svg", "log-invalid-prog.svg",
                 "--log-count", "log_a.json"],
                "--log-count with progression svg",
                "error: option '--log-count' requires",
                [log_root / "log-invalid-prog.svg"],
            ),
            (
                ["--progression", "--html", "log-invalid-prog.html",
                 "--log-count", "log_a.json"],
                "--log-count with progression html",
                "error: option '--log-count' requires",
                [log_root / "log-invalid-prog.html"],
            ),
            (
                ["--parametrized", "--svg", "log-invalid-param.svg",
                 "--log-count", "log_a.json"],
                "--log-count with parametrized svg",
                "error: option '--log-count' requires",
                [log_root / "log-invalid-param.svg"],
            ),
            (
                ["--parametrized", "--html", "log-invalid-param.html",
                 "--log-count", "log_a.json"],
                "--log-count with parametrized html",
                "error: option '--log-count' requires",
                [log_root / "log-invalid-param.html"],
            ),
        ]
        for args, label, message, targets in log_error_cases:
            failed = run_plot(binary, args, cwd=log_root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert failed.stderr.startswith("error:"), (label, failed.stderr)
            assert message in failed.stderr, (label, failed.stderr)
            assert "Usage: hyperfart-plot " in failed.stderr, (
                label,
                failed.stderr,
            )
            for target in targets:
                assert not target.exists(), (label, target)

        print(
            "ok: --log-count scales terminal, SVG, and HTML histogram bars "
            "with unchanged counts, labels, titles, progression, and defaults"
        )
        print(
            "ok: --log-count validation errors exit 2 without stdout or "
            "chart files"
        )

    with tempfile.TemporaryDirectory() as log_x_temp_dir:
        lx_root = Path(log_x_temp_dir)
        lx_a_points = [
            ("la-one", 1.0, 10.0, 1.0),
            ("la-ten", 10.0, 20.0, 2.0),
        ]
        lx_b_points = [
            ("lb-ten", 10.0, 30.0, 3.0),
            ("lb-hundred", 100.0, 40.0, 4.0),
        ]
        lx_a_doc = make_param_document([
            make_param_result("la-one", [9.0, 10.0, 11.0], "p", "1"),
            make_param_result("la-ten", [18.0, 20.0, 22.0], "p", 10),
        ])
        lx_b_doc = make_param_document([
            make_param_result("lb-ten", [27.0, 30.0, 33.0], "p", 10),
            make_param_result("lb-hundred", [36.0, 40.0, 44.0], "p", 100),
        ])
        (lx_root / "lx_a.json").write_text(
            json.dumps(lx_a_doc, indent=2), encoding="utf-8"
        )
        (lx_root / "lx_b.json").write_text(
            json.dumps(lx_b_doc, indent=2), encoding="utf-8"
        )
        lx_single_doc = make_param_document([
            make_param_result("s-one", [9.0, 10.0, 11.0], "p", 1),
            make_param_result("s-ten", [18.0, 20.0, 22.0], "p", 10),
            make_param_result("s-hundred", [36.0, 40.0, 44.0], "p", 100),
        ])
        (lx_root / "lx_single.json").write_text(
            json.dumps(lx_single_doc, indent=2), encoding="utf-8"
        )
        lx_files = [
            {"path": "lx_a.json", "points": lx_a_points},
            {"path": "lx_b.json", "points": lx_b_points},
        ]
        lx_terminal_default = run_plot(
            binary,
            ["--parametrized", "lx_a.json", "lx_b.json"],
            cwd=lx_root,
        )
        assert lx_terminal_default.returncode == 0, (
            lx_terminal_default.stderr
        )
        assert lx_terminal_default.stderr == "", lx_terminal_default.stderr
        lx_terminal = run_plot(
            binary,
            ["--parametrized", "--log-x", "lx_a.json", "lx_b.json"],
            cwd=lx_root,
        )
        assert lx_terminal.returncode == 0, lx_terminal.stderr
        assert lx_terminal.stderr == "", lx_terminal.stderr
        assert lx_terminal.stdout == lx_terminal_default.stdout
        lx_terminal_repeat = run_plot(
            binary,
            ["--parametrized", "--log-x", "lx_a.json", "lx_b.json"],
            cwd=lx_root,
        )
        assert lx_terminal_repeat.returncode == 0, lx_terminal_repeat.stderr
        assert lx_terminal_repeat.stdout == lx_terminal.stdout

        lx_linear_svg = lx_root / "lx-linear.svg"
        lx_linear_run = run_plot(
            binary,
            ["--parametrized", "--svg", str(lx_linear_svg),
             "lx_a.json", "lx_b.json"],
            cwd=lx_root,
        )
        assert lx_linear_run.returncode == 0, lx_linear_run.stderr
        lx_linear_text = check_parametrized_svg_file(
            lx_linear_svg,
            "p",
            "time_wall_clock",
            lx_files,
            "log-x linear svg",
        )
        lx_svg = lx_root / "lx-log.svg"
        lx_svg_run = run_plot(
            binary,
            ["--parametrized", "--log-x", "--svg", str(lx_svg),
             "lx_a.json", "lx_b.json"],
            cwd=lx_root,
        )
        assert lx_svg_run.returncode == 0, lx_svg_run.stderr
        assert lx_svg_run.stderr == "", lx_svg_run.stderr
        assert lx_svg_run.stdout == lx_terminal_default.stdout
        lx_svg_text = check_parametrized_svg_file(
            lx_svg,
            "p",
            "time_wall_clock",
            lx_files,
            "log-x svg",
            log_x=True,
        )
        assert lx_svg_text != lx_linear_text
        lx_svg_repeat = lx_root / "lx-log-repeat.svg"
        lx_svg_repeat_run = run_plot(
            binary,
            ["--parametrized", "--log-x", "--svg", str(lx_svg_repeat),
             "lx_a.json", "lx_b.json"],
            cwd=lx_root,
        )
        assert lx_svg_repeat_run.returncode == 0, (
            lx_svg_repeat_run.stderr
        )
        assert lx_svg_repeat.read_bytes() == lx_svg.read_bytes()

        lx_svg_root = ET.fromstring(lx_svg_text)
        lx_linear_root = ET.fromstring(lx_linear_text)
        lx_ns = "{http://www.w3.org/2000/svg}"
        lx_groups = lx_svg_root.findall(lx_ns + "g")
        lx_linear_groups = lx_linear_root.findall(lx_ns + "g")
        assert len(lx_groups) == 2
        assert [circle.attrib["cx"] for circle in lx_groups[0].findall(
            lx_ns + "circle"
        )] == ["40", "400"]
        assert [circle.attrib["cx"] for circle in lx_groups[1].findall(
            lx_ns + "circle"
        )] == ["400", "760"]
        assert [circle.attrib["cy"] for circle in lx_groups[0].findall(
            lx_ns + "circle"
        )] == [
            circle.attrib["cy"]
            for circle in lx_linear_groups[0].findall(lx_ns + "circle")
        ]
        assert [circle.attrib["cy"] for circle in lx_groups[1].findall(
            lx_ns + "circle"
        )] == [
            circle.attrib["cy"]
            for circle in lx_linear_groups[1].findall(lx_ns + "circle")
        ]
        lx_panel_lines = lx_groups[0].findall(lx_ns + "line")[1:]
        assert [
            (line.attrib["x1"], line.attrib["x2"]) for line in lx_panel_lines
        ] == [
            ("40", "40"),
            ("40", "45"),
            ("40", "45"),
            ("400", "400"),
            ("395", "405"),
            ("395", "405"),
        ]
        lx_linear_lines = lx_linear_groups[0].findall(lx_ns + "line")[1:]
        assert [
            (line.attrib["y1"], line.attrib["y2"]) for line in lx_panel_lines
        ] == [
            (line.attrib["y1"], line.attrib["y2"]) for line in lx_linear_lines
        ]
        lx_title = "hyperfart-plot parametrized: p vs time_wall_clock"
        lx_html = lx_root / "lx-log.html"
        lx_html_run = run_plot(
            binary,
            ["--parametrized", "--log-x", "--html", str(lx_html),
             "lx_a.json", "lx_b.json"],
            cwd=lx_root,
        )
        assert lx_html_run.returncode == 0, lx_html_run.stderr
        assert lx_html_run.stderr == "", lx_html_run.stderr
        assert lx_html_run.stdout == lx_terminal_default.stdout
        lx_inline = check_html_file(
            lx_html, lx_svg, lx_title, "log-x html"
        )
        assert '<circle cx="400"' in lx_inline
        assert lx_html.read_bytes().endswith(b"</body>\n</html>\n")
        lx_html_repeat = lx_root / "lx-log-repeat.html"
        lx_html_repeat_run = run_plot(
            binary,
            ["--parametrized", "--log-x", "--html", str(lx_html_repeat),
             "lx_a.json", "lx_b.json"],
            cwd=lx_root,
        )
        assert lx_html_repeat_run.returncode == 0, (
            lx_html_repeat_run.stderr
        )
        assert lx_html_repeat.read_bytes() == lx_html.read_bytes()

        lx_single_svg = lx_root / "lx-single-log.svg"
        lx_single_run = run_plot(
            binary,
            ["--parametrized", "--log-x", "--svg", str(lx_single_svg),
             "lx_single.json"],
            cwd=lx_root,
        )
        assert lx_single_run.returncode == 0, lx_single_run.stderr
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
            circle.attrib["cx"]
            for circle in lx_single_root.findall(".//" + lx_ns + "circle")
        ] == ["40", "400", "760"]
        lx_single_errors = lx_single_root.findall(".//" + lx_ns + "line")[1:]
        assert [
            (line.attrib["x1"], line.attrib["x2"])
            for line in lx_single_errors
        ] == [
            ("40", "40"),
            ("40", "45"),
            ("40", "45"),
            ("400", "400"),
            ("395", "405"),
            ("395", "405"),
            ("760", "760"),
            ("755", "760"),
            ("755", "760"),
        ]

        (lx_root / "pa.json").write_text(
            json.dumps(param_a_doc, indent=2), encoding="utf-8"
        )
        (lx_root / "pb.json").write_text(
            json.dumps(param_b_doc, indent=2), encoding="utf-8"
        )
        lx_default_terminal = run_plot(
            binary, ["--parametrized", "pa.json", "pb.json"], cwd=lx_root
        )
        assert lx_default_terminal.returncode == 0, (
            lx_default_terminal.stderr
        )
        lx_default_terminal_bytes = TERMINAL_FLOAT_RE.sub(
            b"<FLOAT>", lx_default_terminal.stdout.encode("utf-8")
        )
        assert len(lx_default_terminal_bytes) == 1594, len(
            lx_default_terminal_bytes
        )
        assert hashlib.sha256(lx_default_terminal_bytes).hexdigest() == (
            "4ba3ab574fe0ddbd6b9fb4db20fceb72d2e42398040517724df9112b65ccb85b"
        )
        lx_default_svg = lx_root / "lx-default.svg"
        lx_default_svg_run = run_plot(
            binary,
            ["--parametrized", "--svg", str(lx_default_svg),
             "pa.json", "pb.json"],
            cwd=lx_root,
        )
        assert lx_default_svg_run.returncode == 0, (
            lx_default_svg_run.stderr
        )
        lx_default_svg_bytes = lx_default_svg.read_bytes()
        assert len(lx_default_svg_bytes) == 2726, len(lx_default_svg_bytes)
        assert hashlib.sha256(lx_default_svg_bytes).hexdigest() == (
            "2cb3643380e9188f7e2d16debecfb2e53068adb0e705de90e28b99e5d4ee0156"
        )
        lx_default_html = lx_root / "lx-default.html"
        lx_default_html_run = run_plot(
            binary,
            ["--parametrized", "--html", str(lx_default_html),
             "pa.json", "pb.json"],
            cwd=lx_root,
        )
        assert lx_default_html_run.returncode == 0, (
            lx_default_html_run.stderr
        )
        lx_default_html_bytes = lx_default_html.read_bytes()
        assert len(lx_default_html_bytes) == 2846, len(
            lx_default_html_bytes
        )
        assert hashlib.sha256(lx_default_html_bytes).hexdigest() == (
            "7cc405d3ca8a01988307d700ed3225210b544f1005474037b356901140d9107b"
        )

        lx_nonpositive_linear_doc = make_param_document([
            make_param_result("neg-two", [9.0, 10.0, 11.0], "p", -2),
            make_param_result("zero", [18.0, 20.0, 22.0], "p", 0),
        ])
        (lx_root / "lx_nonpositive_linear.json").write_text(
            json.dumps(lx_nonpositive_linear_doc), encoding="utf-8"
        )
        lx_nonpositive_svg = lx_root / "lx-nonpositive-linear.svg"
        lx_nonpositive_run = run_plot(
            binary,
            ["--parametrized", "--svg", str(lx_nonpositive_svg),
             "lx_nonpositive_linear.json"],
            cwd=lx_root,
        )
        assert lx_nonpositive_run.returncode == 0, (
            lx_nonpositive_run.stderr
        )
        lx_nonpositive_text = check_parametrized_svg_file(
            lx_nonpositive_svg,
            "p",
            "time_wall_clock",
            [
                {
                    "path": "lx_nonpositive_linear.json",
                    "points": [
                        ("neg-two", -2.0, 10.0, 1.0),
                        ("zero", 0.0, 20.0, 2.0),
                    ],
                }
            ],
            "linear non-positive svg",
        )
        lx_nonpositive_root = ET.fromstring(lx_nonpositive_text)
        assert [
            circle.attrib["cx"] for circle in lx_nonpositive_root.findall(
                ".//" + lx_ns + "circle"
            )
        ] == ["40", "760"]

        lx_later_nonpositive_doc = make_param_document([
            make_param_result("positive", [9.0, 10.0, 11.0], "p", 1),
            make_param_result("zero", [18.0, 20.0, 22.0], "p", 0),
        ])
        (lx_root / "lx_later_nonpositive.json").write_text(
            json.dumps(lx_later_nonpositive_doc), encoding="utf-8"
        )
        lx_file2_nonpositive_doc = make_param_document([
            make_param_result("negative", [9.0, 10.0, 11.0], "p", -1)
        ])
        (lx_root / "lx_file2_nonpositive.json").write_text(
            json.dumps(lx_file2_nonpositive_doc), encoding="utf-8"
        )

        lx_option_failures = [
            (
                ["--parametrized", "--log-x", "--log-x", "lx_a.json"],
                "duplicate --log-x",
                "error: option '--log-x' specified more than once",
                [],
            ),
            (
                ["--parametrized", "--log-x=1", "lx_a.json"],
                "--log-x equals",
                "error: unknown option '--log-x=1'",
                [],
            ),
            (
                ["--log-x"],
                "--log-x alone",
                "error: option '--log-x' requires '--parametrized'",
                [],
            ),
            (
                ["--log-x", "--histogram", "lx_a.json"],
                "--log-x with histogram",
                "error: option '--log-x' requires '--parametrized'",
                [],
            ),
            (
                ["--log-x", "--svg", "lx-invalid-svg.svg", "lx_a.json"],
                "--log-x with svg",
                "error: option '--log-x' requires '--parametrized'",
                [lx_root / "lx-invalid-svg.svg"],
            ),
            (
                ["--log-x", "--html", "lx-invalid-html.html", "lx_a.json"],
                "--log-x with html",
                "error: option '--log-x' requires '--parametrized'",
                [lx_root / "lx-invalid-html.html"],
            ),
            (
                ["--log-x", "--whisker", "lx_a.json"],
                "--log-x with whisker",
                "error: option '--log-x' requires '--parametrized'",
                [],
            ),
            (
                ["--log-x", "--progression", "lx_a.json"],
                "--log-x with progression",
                "error: option '--log-x' requires '--parametrized'",
                [],
            ),
            (
                ["--log-x", "--comparison", "lx_a.json", "lx_b.json"],
                "--log-x with comparison",
                "error: option '--log-x' requires '--parametrized'",
                [],
            ),
        ]
        for args, label, message, targets in lx_option_failures:
            failed = run_plot(binary, args, cwd=lx_root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert failed.stderr.startswith("error:"), (label, failed.stderr)
            assert message in failed.stderr, (label, failed.stderr)
            assert "Usage: hyperfart-plot " in failed.stderr, (
                label,
                failed.stderr,
            )
            for target in targets:
                assert not target.exists(), (label, target)

        lx_data_failures = [
            (
                ["--parametrized", "--log-x", "lx_later_nonpositive.json"],
                "log-x later result zero",
                "lx_later_nonpositive.json",
                None,
            ),
            (
                ["--parametrized", "--log-x", "--svg",
                 str(lx_root / "lx-invalid-data-svg.svg"),
                 "lx_later_nonpositive.json"],
                "log-x later result zero svg",
                "lx_later_nonpositive.json",
                lx_root / "lx-invalid-data-svg.svg",
            ),
            (
                ["--parametrized", "--log-x", "--html",
                 str(lx_root / "lx-invalid-data-html.html"),
                 "lx_a.json", "lx_file2_nonpositive.json"],
                "log-x second file negative html",
                "lx_file2_nonpositive.json",
                lx_root / "lx-invalid-data-html.html",
            ),
            (
                ["--parametrized", "--log-x", "--svg",
                 str(lx_root / "lx-invalid-data-file2.svg"),
                 "lx_a.json", "lx_file2_nonpositive.json"],
                "log-x second file negative svg",
                "lx_file2_nonpositive.json",
                lx_root / "lx-invalid-data-file2.svg",
            ),
        ]
        for args, label, expected_file, target in lx_data_failures:
            failed = run_plot(binary, args, cwd=lx_root)
            assert failed.returncode == 1, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert failed.stderr.startswith("Error:"), (label, failed.stderr)
            assert "non-positive parameter 'p'" in failed.stderr, (
                label,
                failed.stderr,
            )
            assert expected_file in failed.stderr, (label, failed.stderr)
            assert "for --log-x" in failed.stderr, (label, failed.stderr)
            if target is not None:
                assert not target.exists(), (label, target)

        print(
            "ok: --log-x maps parametrized SVG and HTML x logarithmically "
            "with unchanged terminal, y, labels, geometry, and defaults"
        )
        print(
            "ok: --log-x validation errors exit 2 without stdout or chart "
            "files and non-positive parameters exit 1"
        )

    with tempfile.TemporaryDirectory() as log_y_temp_dir:
        ly_root = Path(log_y_temp_dir)
        ly_a_points = [
            ("lya-one", 1.0, 1.0, 0.5),
            ("lya-ten", 10.0, 10.0, 5.0),
        ]
        ly_b_points = [
            ("lyb-ten", 10.0, 10.0, 5.0),
            ("lyb-hundred", 100.0, 100.0, 50.0),
        ]
        ly_a_doc = make_param_document([
            make_param_result("lya-one", [0.5, 1.0, 1.5], "p", 1),
            make_param_result("lya-ten", [5.0, 10.0, 15.0], "p", 10),
        ])
        ly_b_doc = make_param_document([
            make_param_result("lyb-ten", [5.0, 10.0, 15.0], "p", 10),
            make_param_result("lyb-hundred", [50.0, 100.0, 150.0], "p", 100),
        ])
        (ly_root / "ly_a.json").write_text(
            json.dumps(ly_a_doc, indent=2), encoding="utf-8"
        )
        (ly_root / "ly_b.json").write_text(
            json.dumps(ly_b_doc, indent=2), encoding="utf-8"
        )
        ly_files = [
            {"path": "ly_a.json", "points": ly_a_points},
            {"path": "ly_b.json", "points": ly_b_points},
        ]

        ly_default_terminal = run_plot(
            binary,
            ["--parametrized", "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_default_terminal.returncode == 0, (
            ly_default_terminal.stderr
        )
        assert ly_default_terminal.stderr == "", ly_default_terminal.stderr
        ly_default_text = expected_parametrized_text(
            "p", "time_wall_clock", ly_files
        )
        assert ly_default_terminal.stdout.endswith(ly_default_text), (
            ly_default_terminal.stdout
        )
        ly_default_svg_path = ly_root / "ly-default.svg"
        ly_default_svg_run = run_plot(
            binary,
            ["--parametrized", "--svg", str(ly_default_svg_path),
             "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_default_svg_run.returncode == 0, (
            ly_default_svg_run.stderr
        )
        ly_default_svg_text = check_parametrized_svg_file(
            ly_default_svg_path,
            "p",
            "time_wall_clock",
            ly_files,
            "log-y default svg",
        )

        ly_terminal = run_plot(
            binary,
            ["--parametrized", "--log-y", "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_terminal.returncode == 0, ly_terminal.stderr
        assert ly_terminal.stderr == "", ly_terminal.stderr
        assert ly_terminal.stdout != ly_default_terminal.stdout
        assert ly_terminal.stdout.endswith(
            expected_parametrized_text(
                "p", "time_wall_clock", ly_files, log_y=True
            )
        ), ly_terminal.stdout
        assert "plot [---*--..........................]" in (
            ly_terminal.stdout
        )
        assert "plot [............----*--.............]" in (
            ly_terminal.stdout
        )
        assert "plot [.........................---*---]" in (
            ly_terminal.stdout
        )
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
        ly_terminal_time = run_plot(
            binary,
            ["--parametrized", "--log-time", "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_terminal_time.returncode == 0, ly_terminal_time.stderr
        assert ly_terminal_time.stderr == "", ly_terminal_time.stderr
        assert ly_terminal_time.stdout == ly_terminal.stdout
        ly_terminal_repeat = run_plot(
            binary,
            ["--parametrized", "--log-y", "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_terminal_repeat.returncode == 0, (
            ly_terminal_repeat.stderr
        )
        assert ly_terminal_repeat.stdout == ly_terminal.stdout

        ly_svg = ly_root / "ly-log.svg"
        ly_svg_run = run_plot(
            binary,
            ["--parametrized", "--log-y", "--svg", str(ly_svg),
             "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_svg_run.returncode == 0, ly_svg_run.stderr
        assert ly_svg_run.stderr == "", ly_svg_run.stderr
        assert ly_svg_run.stdout == ly_terminal.stdout
        ly_svg_text = check_parametrized_svg_file(
            ly_svg,
            "p",
            "time_wall_clock",
            ly_files,
            "log-y svg",
            log_y=True,
        )
        assert ly_svg_text != ly_default_svg_text
        ly_svg_time = ly_root / "ly-log-time.svg"
        ly_svg_time_run = run_plot(
            binary,
            ["--parametrized", "--log-time", "--svg", str(ly_svg_time),
             "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_svg_time_run.returncode == 0, ly_svg_time_run.stderr
        assert ly_svg_time.read_bytes() == ly_svg.read_bytes()
        ly_svg_repeat = ly_root / "ly-log-repeat.svg"
        ly_svg_repeat_run = run_plot(
            binary,
            ["--parametrized", "--log-y", "--svg", str(ly_svg_repeat),
             "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_svg_repeat_run.returncode == 0, (
            ly_svg_repeat_run.stderr
        )
        assert ly_svg_repeat.read_bytes() == ly_svg.read_bytes()

        ly_ns = "{http://www.w3.org/2000/svg}"
        ly_svg_root = ET.fromstring(ly_svg_text)
        ly_linear_root = ET.fromstring(ly_default_svg_text)
        assert ly_svg_root.attrib == ly_linear_root.attrib
        assert (ly_svg_root.find(ly_ns + "title").text) == (
            ly_linear_root.find(ly_ns + "title").text
        )
        ly_groups = ly_svg_root.findall(ly_ns + "g")
        ly_linear_groups = ly_linear_root.findall(ly_ns + "g")
        assert len(ly_groups) == len(ly_linear_groups) == 2
        ly_expected_circles = [
            [("40", "208"), ("105", "168")],
            [("105", "388"), ("760", "348")],
        ]
        ly_expected_ys = [
            [
                ("220", "201", "208"),
                ("180", "161", "168"),
            ],
            [
                ("400", "381", "388"),
                ("360", "340", "348"),
            ],
        ]
        for panel_index, panel in enumerate(ly_groups):
            linear_panel = ly_linear_groups[panel_index]
            circles = panel.findall(ly_ns + "circle")
            linear_circles = linear_panel.findall(ly_ns + "circle")
            assert [
                (circle.attrib["cx"], circle.attrib["cy"])
                for circle in circles
            ] == ly_expected_circles[panel_index]
            assert [circle.attrib["cx"] for circle in circles] == [
                circle.attrib["cx"] for circle in linear_circles
            ]
            assert [circle.attrib["cy"] for circle in circles] != [
                circle.attrib["cy"] for circle in linear_circles
            ]
            lines = panel.findall(ly_ns + "line")[1:]
            linear_lines = linear_panel.findall(ly_ns + "line")[1:]
            assert [
                (line.attrib["x1"], line.attrib["x2"]) for line in lines
            ] == [
                (line.attrib["x1"], line.attrib["x2"])
                for line in linear_lines
            ]
            assert [
                (line.attrib["y1"], line.attrib["y2"]) for line in lines
            ] != [
                (line.attrib["y1"], line.attrib["y2"])
                for line in linear_lines
            ]
            for point_index in range(len(circles)):
                base = 3 * point_index
                low_y, high_y, mean_y = ly_expected_ys[panel_index][
                    point_index
                ]
                assert lines[base].attrib["y1"] == low_y
                assert lines[base].attrib["y2"] == high_y
                assert lines[base + 1].attrib["y1"] == low_y
                assert lines[base + 1].attrib["y2"] == low_y
                assert lines[base + 2].attrib["y1"] == high_y
                assert lines[base + 2].attrib["y2"] == high_y
                assert circles[point_index].attrib["cy"] == mean_y
            panel_texts = [
                element.text or ""
                for element in panel.iter(ly_ns + "text")
            ]
            linear_texts = [
                element.text or ""
                for element in linear_panel.iter(ly_ns + "text")
            ]
            assert panel_texts == linear_texts
        for tag in ("g", "line", "circle", "text", "rect"):
            assert len(ly_svg_root.findall(".//" + ly_ns + tag)) == len(
                ly_linear_root.findall(".//" + ly_ns + tag)
            )

        ly_title = "hyperfart-plot parametrized: p vs time_wall_clock"
        ly_html = ly_root / "ly-log.html"
        ly_html_run = run_plot(
            binary,
            ["--parametrized", "--log-y", "--html", str(ly_html),
             "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_html_run.returncode == 0, ly_html_run.stderr
        assert ly_html_run.stderr == "", ly_html_run.stderr
        assert ly_html_run.stdout == ly_terminal.stdout
        check_html_file(ly_html, ly_svg, ly_title, "log-y html")
        ly_html_time = ly_root / "ly-log-time.html"
        ly_html_time_run = run_plot(
            binary,
            ["--parametrized", "--log-time", "--html", str(ly_html_time),
             "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_html_time_run.returncode == 0, (
            ly_html_time_run.stderr
        )
        assert ly_html_time.read_bytes() == ly_html.read_bytes()
        ly_html_repeat = ly_root / "ly-log-repeat.html"
        ly_html_repeat_run = run_plot(
            binary,
            ["--parametrized", "--log-y", "--html", str(ly_html_repeat),
             "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_html_repeat_run.returncode == 0, (
            ly_html_repeat_run.stderr
        )
        assert ly_html_repeat.read_bytes() == ly_html.read_bytes()

        ly_log_x_svg = ly_root / "ly-log-x.svg"
        ly_log_x_run = run_plot(
            binary,
            ["--parametrized", "--log-x", "--svg", str(ly_log_x_svg),
             "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_log_x_run.returncode == 0, ly_log_x_run.stderr
        ly_log_x_text = check_parametrized_svg_file(
            ly_log_x_svg,
            "p",
            "time_wall_clock",
            ly_files,
            "log-x alone on log-y fixture",
            log_x=True,
        )
        assert ly_log_x_text != ly_default_svg_text
        assert ly_log_x_text != ly_svg_text
        ly_log_x_root = ET.fromstring(ly_log_x_text)
        ly_log_x_groups = ly_log_x_root.findall(ly_ns + "g")
        assert [
            (circle.attrib["cx"], circle.attrib["cy"])
            for circle in ly_log_x_groups[0].findall(ly_ns + "circle")
        ] == [("40", "220"), ("400", "214")]

        ly_combined_svg = ly_root / "ly-log-xy.svg"
        ly_combined_run = run_plot(
            binary,
            ["--parametrized", "--log-x", "--log-y", "--svg",
             str(ly_combined_svg), "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_combined_run.returncode == 0, ly_combined_run.stderr
        assert ly_combined_run.stderr == "", ly_combined_run.stderr
        assert ly_combined_run.stdout == ly_terminal.stdout
        ly_combined_text = check_parametrized_svg_file(
            ly_combined_svg,
            "p",
            "time_wall_clock",
            ly_files,
            "log-x log-y combined svg",
            log_x=True,
            log_y=True,
        )
        assert ly_combined_text != ly_log_x_text
        assert ly_combined_text != ly_svg_text
        ly_combined_time_svg = ly_root / "ly-log-x-time.svg"
        ly_combined_time_run = run_plot(
            binary,
            ["--parametrized", "--log-x", "--log-time", "--svg",
             str(ly_combined_time_svg), "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_combined_time_run.returncode == 0, (
            ly_combined_time_run.stderr
        )
        assert ly_combined_time_svg.read_bytes() == (
            ly_combined_svg.read_bytes()
        )
        ly_combined_root = ET.fromstring(ly_combined_text)
        ly_combined_groups = ly_combined_root.findall(ly_ns + "g")
        assert [
            (circle.attrib["cx"], circle.attrib["cy"])
            for circle in ly_combined_groups[0].findall(ly_ns + "circle")
        ] == [("40", "208"), ("400", "168")]
        assert [
            (circle.attrib["cx"], circle.attrib["cy"])
            for circle in ly_combined_groups[1].findall(ly_ns + "circle")
        ] == [("400", "388"), ("760", "348")]
        ly_combined_html = ly_root / "ly-log-xy.html"
        ly_combined_html_run = run_plot(
            binary,
            ["--parametrized", "--log-x", "--log-y", "--html",
             str(ly_combined_html), "ly_a.json", "ly_b.json"],
            cwd=ly_root,
        )
        assert ly_combined_html_run.returncode == 0, (
            ly_combined_html_run.stderr
        )
        check_html_file(
            ly_combined_html, ly_combined_svg, ly_title, "log-x log-y html"
        )

        ly_nonpositive_doc = make_param_document([
            make_param_result("zero-y", [0.0], "p", 1),
            make_param_result("neg-y", [-5.0], "p", 2),
        ])
        (ly_root / "ly_nonpositive_linear.json").write_text(
            json.dumps(ly_nonpositive_doc), encoding="utf-8"
        )
        ly_nonpositive_terminal = run_plot(
            binary,
            ["--parametrized", "ly_nonpositive_linear.json"],
            cwd=ly_root,
        )
        assert ly_nonpositive_terminal.returncode == 0, (
            ly_nonpositive_terminal.stderr
        )
        ly_nonpositive_svg = ly_root / "ly-nonpositive-linear.svg"
        ly_nonpositive_run = run_plot(
            binary,
            ["--parametrized", "--svg", str(ly_nonpositive_svg),
             "ly_nonpositive_linear.json"],
            cwd=ly_root,
        )
        assert ly_nonpositive_run.returncode == 0, (
            ly_nonpositive_run.stderr
        )
        ly_nonpositive_text = check_parametrized_svg_file(
            ly_nonpositive_svg,
            "p",
            "time_wall_clock",
            [
                {
                    "path": "ly_nonpositive_linear.json",
                    "points": [
                        ("zero-y", 1.0, 0.0, 0.0),
                        ("neg-y", 2.0, -5.0, 0.0),
                    ],
                }
            ],
            "linear non-positive y svg",
        )
        assert ly_nonpositive_text != ly_svg_text

        ly_lower_doc = make_param_document([
            make_param_result("lower-negative", [-5.0, 5.0, 15.0], "p", 1),
        ])
        (ly_root / "ly_lower_negative.json").write_text(
            json.dumps(ly_lower_doc), encoding="utf-8"
        )
        ly_later_doc = make_param_document([
            make_param_result("positive", [0.5, 1.0, 1.5], "p", 1),
            make_param_result("zero-later", [0.0], "p", 2),
        ])
        (ly_root / "ly_later_nonpositive.json").write_text(
            json.dumps(ly_later_doc), encoding="utf-8"
        )
        ly_file2_doc = make_param_document([
            make_param_result("negative-file2", [-5.0], "p", 1),
        ])
        (ly_root / "ly_file2_nonpositive.json").write_text(
            json.dumps(ly_file2_doc), encoding="utf-8"
        )
        ly_nonfinite_doc = make_param_document([
            make_param_result(
                "nonfinite-upper", [1.0e308, 0.0], "p", 1
            ),
        ])
        (ly_root / "ly_nonfinite.json").write_text(
            json.dumps(ly_nonfinite_doc), encoding="utf-8"
        )

        ly_option_failures = []
        for flag in ("--log-y", "--log-time"):
            ly_option_failures.extend([
                (
                    ["--parametrized", flag, flag, "ly_a.json"],
                    "duplicate %s" % flag,
                    "error: option '--log-y' or '--log-time' specified "
                    "more than once",
                    [],
                ),
                (
                    ["--parametrized", "%s=1" % flag, "ly_a.json"],
                    "%s equals" % flag,
                    "error: unknown option '%s=1'" % flag,
                    [],
                ),
                (
                    [flag],
                    "%s alone" % flag,
                    "error: option '--log-y' or '--log-time' requires "
                    "'--parametrized'",
                    [],
                ),
                (
                    [flag, "--histogram", "ly_a.json"],
                    "%s with histogram" % flag,
                    "error: option '--log-y' or '--log-time' requires "
                    "'--parametrized'",
                    [],
                ),
                (
                    [flag, "--log-count", "ly_a.json"],
                    "%s with log-count" % flag,
                    "error: option '--log-y' or '--log-time' requires "
                    "'--parametrized'",
                    [],
                ),
                (
                    [flag, "--svg", "ly-invalid-svg.svg", "ly_a.json"],
                    "%s with svg" % flag,
                    "error: option '--log-y' or '--log-time' requires "
                    "'--parametrized'",
                    [ly_root / "ly-invalid-svg.svg"],
                ),
                (
                    [flag, "--html", "ly-invalid-html.html", "ly_a.json"],
                    "%s with html" % flag,
                    "error: option '--log-y' or '--log-time' requires "
                    "'--parametrized'",
                    [ly_root / "ly-invalid-html.html"],
                ),
                (
                    [flag, "--whisker", "ly_a.json"],
                    "%s with whisker" % flag,
                    "error: option '--log-y' or '--log-time' requires "
                    "'--parametrized'",
                    [],
                ),
                (
                    [flag, "--progression", "ly_a.json"],
                    "%s with progression" % flag,
                    "error: option '--log-y' or '--log-time' requires "
                    "'--parametrized'",
                    [],
                ),
                (
                    [flag, "--comparison", "ly_a.json", "ly_b.json"],
                    "%s with comparison" % flag,
                    "error: option '--log-y' or '--log-time' requires "
                    "'--parametrized'",
                    [],
                ),
            ])
        ly_option_failures.extend([
            (
                ["--parametrized", "--log-y", "--log-time", "ly_a.json"],
                "mixed --log-y --log-time",
                "error: option '--log-y' or '--log-time' specified more "
                "than once",
                [],
            ),
            (
                ["--parametrized", "--log-time", "--log-y", "ly_a.json"],
                "mixed --log-time --log-y",
                "error: option '--log-y' or '--log-time' specified more "
                "than once",
                [],
            ),
        ])
        for args, label, message, targets in ly_option_failures:
            failed = run_plot(binary, args, cwd=ly_root)
            assert failed.returncode == 2, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert failed.stderr.startswith("error:"), (label, failed.stderr)
            assert message in failed.stderr, (label, failed.stderr)
            assert "Usage: hyperfart-plot " in failed.stderr, (
                label,
                failed.stderr,
            )
            for target in targets:
                assert not target.exists(), (label, target)

        ly_data_failures = []
        for flag in ("--log-y", "--log-time"):
            ly_data_failures.extend([
                (
                    ["--parametrized", flag, "ly_lower_negative.json"],
                    "%s negative lower bound" % flag,
                    "ly_lower_negative.json",
                    1,
                    None,
                ),
                (
                    ["--parametrized", flag, "ly_later_nonpositive.json"],
                    "%s later zero bound" % flag,
                    "ly_later_nonpositive.json",
                    2,
                    None,
                ),
                (
                    ["--parametrized", flag,
                     "ly_nonfinite.json"],
                    "%s non-finite bound" % flag,
                    "ly_nonfinite.json",
                    1,
                    None,
                ),
                (
                    ["--parametrized", flag, "--svg",
                     str(ly_root / "ly-invalid-data-svg.svg"),
                     "ly_later_nonpositive.json"],
                    "%s later zero bound svg" % flag,
                    "ly_later_nonpositive.json",
                    2,
                    ly_root / "ly-invalid-data-svg.svg",
                ),
                (
                    ["--parametrized", flag, "--html",
                     str(ly_root / "ly-invalid-data-html.html"),
                     "ly_a.json", "ly_file2_nonpositive.json"],
                    "%s second file negative html" % flag,
                    "ly_file2_nonpositive.json",
                    1,
                    ly_root / "ly-invalid-data-html.html",
                ),
                (
                    ["--parametrized", flag, "--svg",
                     str(ly_root / "ly-invalid-data-file2.svg"),
                     "ly_a.json", "ly_file2_nonpositive.json"],
                    "%s second file negative svg" % flag,
                    "ly_file2_nonpositive.json",
                    1,
                    ly_root / "ly-invalid-data-file2.svg",
                ),
            ])
        for args, label, expected_file, expected_result, target in (
            ly_data_failures
        ):
            failed = run_plot(binary, args, cwd=ly_root)
            assert failed.returncode == 1, (label, failed.returncode)
            assert failed.stdout == "", (label, failed.stdout)
            assert failed.stderr.startswith("Error:"), (label, failed.stderr)
            assert expected_file in failed.stderr, (label, failed.stderr)
            assert (
                "result %d in '%s' has non-positive or non-finite y bounds"
                % (expected_result, expected_file)
            ) in failed.stderr, (label, failed.stderr)
            assert "parameter 'p'" in failed.stderr, (label, failed.stderr)
            assert "metric 'time_wall_clock'" in failed.stderr, (
                label,
                failed.stderr,
            )
            assert "for --log-y/--log-time" in failed.stderr, (
                label,
                failed.stderr,
            )
            if target is not None:
                assert not target.exists(), (label, target)

        print(
            "ok: --log-y and --log-time map parametrized terminal, SVG, and "
            "HTML y logarithmically with unchanged x, labels, geometry, "
            "and defaults"
        )
        print(
            "ok: --log-x and --log-y/--log-time combine independently"
        )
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
            "instructions": (
                "Completed CPU instructions",
                [1000.0, 3000.0],
            ),
            "cache_references": ("Cache references", [10.0, 30.0]),
            "cache_misses": ("Cache misses", [1.0, 3.0]),
            "branch_misses": ("Mispredicted branches", [2.0, 6.0]),
        }
        ref_measurements = []
        for sample_index in range(2):
            ref_measurement = {}
            for metric_name, (_, raw_values) in ref_table.items():
                if metric_name.startswith("time_"):
                    ref_measurement[metric_name] = {
                        "value": raw_values[sample_index],
                        "unit": "second",
                    }
                elif metric_name == "memory_peak_resident":
                    ref_measurement[metric_name] = {
                        "value": raw_values[sample_index],
                        "unit": "byte",
                    }
                else:
                    ref_measurement[metric_name] = {
                        "value": raw_values[sample_index]
                    }
            ref_measurement["unknown_metric"] = {"value": 99.0}
            ref_measurement["exit_code"] = 0
            ref_measurements.append(ref_measurement)
        ref_all_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {"command": "ref-cmd", "measurements": ref_measurements}
            ],
        }
        ref_all_path = ref_root / "reference-all.json"
        ref_all_path.write_text(json.dumps(ref_all_doc), encoding="utf-8")

        for metric_name, (expected_axis, raw_values) in ref_table.items():
            scale = 1048576.0 if metric_name == "memory_peak_resident" else 1.0
            scaled_values = [value / scale for value in raw_values]
            ref_summary = run_plot(
                binary,
                [
                    "--reference-metrics",
                    "--metric",
                    metric_name,
                    str(ref_all_path),
                ],
            )
            assert ref_summary.returncode == 0, (
                metric_name,
                ref_summary.stderr,
            )
            assert ref_summary.stderr == "", (metric_name, ref_summary.stderr)
            ref_sections = parse_output(ref_summary.stdout)
            assert len(ref_sections) == 1, metric_name
            check_section(
                ref_sections[0],
                str(ref_all_path),
                "hyperfine 2.0.0",
                expected_axis,
                ["ref-cmd"],
                {"ref-cmd": scaled_values},
                "reference summary %s" % metric_name,
            )
            assert ref_sections[0]["metric"] == expected_axis, (
                metric_name,
                ref_sections[0]["metric"],
            )
            ref_svg_path = ref_root / ("reference-" + metric_name + ".svg")
            ref_svg_run = run_plot(
                binary,
                [
                    "--reference-metrics",
                    "--metric",
                    metric_name,
                    "--svg",
                    str(ref_svg_path),
                    str(ref_all_path),
                ],
            )
            assert ref_svg_run.returncode == 0, (
                metric_name,
                ref_svg_run.stderr,
            )
            assert ref_svg_run.stderr == "", (
                metric_name,
                ref_svg_run.stderr,
            )
            assert ref_svg_run.stdout == ref_summary.stdout, metric_name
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
            ref_html_path = ref_root / (
                "reference-" + metric_name + ".html"
            )
            ref_html_run = run_plot(
                binary,
                [
                    "--reference-metrics",
                    "--metric",
                    metric_name,
                    "--html",
                    str(ref_html_path),
                    str(ref_all_path),
                ],
            )
            assert ref_html_run.returncode == 0, (
                metric_name,
                ref_html_run.stderr,
            )
            assert ref_html_run.stderr == "", (
                metric_name,
                ref_html_run.stderr,
            )
            assert ref_html_run.stdout == ref_summary.stdout, metric_name
            check_html_file(
                ref_html_path,
                ref_svg_path,
                "hyperfart-plot histogram: %s" % expected_axis,
                "reference html %s" % metric_name,
            )

        ref_time_second = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "time_wall_clock",
                "--time-unit",
                "second",
                str(ref_all_path),
            ],
        )
        assert ref_time_second.returncode == 0, ref_time_second.stderr
        assert ref_time_second.stderr == "", ref_time_second.stderr
        ref_time_second_sections = parse_output(ref_time_second.stdout)
        assert ref_time_second_sections[0]["metric"] == "Wall-clock time [s]"
        check_time_unit_command(
            ref_time_second_sections[0]["commands"][0],
            [1.0, 2.0],
            False,
            "reference time unit second",
        )

        ref_time_ms = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "time_wall_clock",
                "--time-unit",
                "millisecond",
                str(ref_all_path),
            ],
        )
        assert ref_time_ms.returncode == 0, ref_time_ms.stderr
        assert ref_time_ms.stderr == "", ref_time_ms.stderr
        ref_time_ms_sections = parse_output(ref_time_ms.stdout)
        assert ref_time_ms_sections[0]["metric"] == "Wall-clock time [ms]"
        check_time_unit_command(
            ref_time_ms_sections[0]["commands"][0],
            [1.0, 2.0],
            True,
            "reference time unit millisecond",
        )
        ref_time_plain_svg = ref_root / "reference-time-plain.svg"
        ref_time_ms_svg = ref_root / "reference-time-ms.svg"
        ref_time_plain_svg_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "time_wall_clock",
                "--svg",
                str(ref_time_plain_svg),
                str(ref_all_path),
            ],
        )
        assert ref_time_plain_svg_run.returncode == 0, (
            ref_time_plain_svg_run.stderr
        )
        ref_time_ms_svg_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "time_wall_clock",
                "--time-unit",
                "millisecond",
                "--svg",
                str(ref_time_ms_svg),
                str(ref_all_path),
            ],
        )
        assert ref_time_ms_svg_run.returncode == 0, (
            ref_time_ms_svg_run.stderr
        )
        assert ref_time_ms_svg.read_bytes() == ref_time_plain_svg.read_bytes()
        ref_time_ms_svg_sections = parse_output(ref_time_ms_svg_run.stdout)
        assert (
            ref_time_ms_svg_sections[0]["metric"] == "Wall-clock time [ms]"
        )
        assert "Metric: Wall-clock time [s]" in ref_time_ms_svg.read_text(
            encoding="utf-8"
        )
        assert (
            "<title>hyperfart-plot histogram: Wall-clock time [s]</title>"
            in ref_time_ms_svg.read_text(encoding="utf-8")
        )

        ref_raw_memory = run_plot(
            binary,
            ["--metric", "memory_peak_resident", str(ref_all_path)],
        )
        assert ref_raw_memory.returncode == 0, ref_raw_memory.stderr
        ref_raw_sections = parse_output(ref_raw_memory.stdout)
        assert ref_raw_sections[0]["metric"] == "memory_peak_resident"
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
        ref_mem_mib = {
            "mem-a": [1.0, 2.0, 3.0, 4.0, 100.0],
            "mem-b": [4.0, 8.0],
        }
        ref_mem_bytes = {
            command: [value * 1048576.0 for value in values]
            for command, values in ref_mem_mib.items()
        }
        ref_mem_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "memory_peak_resident",
            "results": [
                {
                    "command": command,
                    "measurements": [
                        {
                            "memory_peak_resident": {
                                "value": value,
                                "unit": "byte",
                            }
                        }
                        for value in ref_mem_bytes[command]
                    ],
                }
                for command in ref_mem_commands
            ],
        }
        ref_mem_path = ref_root / "reference-memory.json"
        ref_mem_path.write_text(json.dumps(ref_mem_doc), encoding="utf-8")

        ref_mem_summary = run_plot(
            binary, ["--reference-metrics", str(ref_mem_path)]
        )
        assert ref_mem_summary.returncode == 0, ref_mem_summary.stderr
        assert ref_mem_summary.stderr == "", ref_mem_summary.stderr
        ref_mem_sections = parse_output(ref_mem_summary.stdout)
        assert len(ref_mem_sections) == 1
        assert ref_mem_sections[0]["metric"] == (
            "Peak resident memory [MiB]"
        )
        assert len(ref_mem_sections[0]["commands"]) == len(
            ref_mem_commands
        )
        for index, command in enumerate(ref_mem_commands):
            fields = ref_mem_sections[0]["commands"][index]["fields"]
            summary = expected_summary(ref_mem_mib[command])
            assert parse_int(fields, "Count") == summary["count"]
            for field_key in ("Mean", "StdDev", "Median", "Min", "Max"):
                assert_close(
                    parse_real(fields, field_key),
                    summary[field_key.lower()],
                    "reference memory summary %s %s"
                    % (command, field_key),
                )
            assert_close(
                parse_real(fields, "Ci95Lower"),
                summary["ci_lower"],
                "reference memory summary %s ci lower" % command,
            )
            assert_close(
                parse_real(fields, "Ci95Upper"),
                summary["ci_upper"],
                "reference memory summary %s ci upper" % command,
            )
            assert parse_int(fields, "Outliers") == summary["outliers"]
        ref_mem_default = run_plot(binary, [str(ref_mem_path)])
        assert ref_mem_default.returncode == 0, ref_mem_default.stderr
        assert ref_mem_default.stderr == "", ref_mem_default.stderr
        ref_mem_default_sections = parse_output(ref_mem_default.stdout)
        assert (
            ref_mem_default_sections[0]["metric"]
            == "memory_peak_resident"
        )
        for field_key in WELCH_FIELD_ORDER:
            assert_close(
                parse_real(
                    ref_mem_sections[0]["commands"][1]["fields"],
                    field_key,
                ),
                parse_real(
                    ref_mem_default_sections[0]["commands"][1]["fields"],
                    field_key,
                ),
                "reference memory scale invariant %s" % field_key,
            )
        ref_mem_repeat = run_plot(
            binary, ["--reference-metrics", str(ref_mem_path)]
        )
        assert ref_mem_repeat.returncode == 0, ref_mem_repeat.stderr
        assert ref_mem_repeat.stdout == ref_mem_summary.stdout

        ref_hist_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--histogram",
                "--bins",
                "4",
                "--min",
                "2",
                "--max",
                "6",
                str(ref_mem_path),
            ],
        )
        assert ref_hist_run.returncode == 0, ref_hist_run.stderr
        ref_hist_sections = parse_output(ref_hist_run.stdout)
        assert ref_hist_sections[0]["metric"] == (
            "Peak resident memory [MiB]"
        )
        for index, command in enumerate(ref_mem_commands):
            check_histogram(
                ref_hist_sections[0]["commands"][index],
                ref_mem_mib[command],
                4,
                "reference memory histogram %d" % (index + 1),
                lower=2.0,
                upper=6.0,
            )
        assert (
            ref_hist_sections[0]["commands"][0]["histogram"]["rows"][0][
                "range"
            ]
            == "[2.000000E+000, 3.000000E+000)"
        )
        assert (
            ref_hist_sections[0]["commands"][0]["histogram"]["rows"][-1][
                "range"
            ]
            == "[5.000000E+000, 6.000000E+000]"
        )
        ref_bounds_flag_ok = run_plot(
            binary,
            [
                "--reference-metrics",
                "--histogram",
                "--max",
                "6",
                str(ref_mem_path),
            ],
        )
        assert ref_bounds_flag_ok.returncode == 0, ref_bounds_flag_ok.stderr
        ref_bounds_bytes_fail = run_plot(
            binary,
            [
                "--histogram",
                "--max",
                "6",
                str(ref_mem_path),
            ],
        )
        assert ref_bounds_bytes_fail.returncode == 2, (
            ref_bounds_bytes_fail.returncode,
            ref_bounds_bytes_fail.stderr,
        )
        assert ref_bounds_bytes_fail.stdout == ""
        assert "error:" in ref_bounds_bytes_fail.stderr

        ref_prog_run = run_plot(
            binary, ["--reference-metrics", "--progression", str(ref_mem_path)]
        )
        assert ref_prog_run.returncode == 0, ref_prog_run.stderr
        ref_prog_sections = parse_output(ref_prog_run.stdout)
        for index, command in enumerate(ref_mem_commands):
            check_progression(
                ref_prog_sections[0]["commands"][index],
                ref_mem_mib[command],
                default_moving_average_width(len(ref_mem_mib[command])),
                "reference memory progression %d" % (index + 1),
            )

        ref_whisk_run = run_plot(
            binary, ["--reference-metrics", "--whisker", str(ref_mem_path)]
        )
        assert ref_whisk_run.returncode == 0, ref_whisk_run.stderr
        ref_whisk_sections = parse_output(ref_whisk_run.stdout)
        for index, command in enumerate(ref_mem_commands):
            check_whisker(
                ref_whisk_sections[0]["commands"][index],
                ref_mem_mib[command],
                "reference memory whisker %d" % (index + 1),
            )
        ref_whisk_sorted = run_plot(
            binary,
            [
                "--reference-metrics",
                "--whisker",
                "--sort-by",
                "median",
                str(ref_mem_path),
            ],
        )
        assert ref_whisk_sorted.returncode == 0, ref_whisk_sorted.stderr
        ref_whisk_sorted_sections = parse_output(ref_whisk_sorted.stdout)
        check_whisker(
            ref_whisk_sorted_sections[0]["commands"][0],
            ref_mem_mib["mem-a"],
            "reference memory sorted whisker first",
        )

        ref_pct_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--percentiles",
                str(ref_mem_path),
            ],
        )
        assert ref_pct_run.returncode == 0, ref_pct_run.stderr
        ref_pct_sections = parse_output(ref_pct_run.stdout)
        for index, command in enumerate(ref_mem_commands):
            check_percentiles(
                ref_pct_sections[0]["commands"][index],
                ref_mem_mib[command],
                "reference memory percentiles %d" % (index + 1),
            )

        ref_log_count_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--histogram",
                "--log-count",
                str(ref_mem_path),
            ],
        )
        assert ref_log_count_run.returncode == 0, ref_log_count_run.stderr
        ref_log_count_sections = parse_output(ref_log_count_run.stdout)
        for index, command in enumerate(ref_mem_commands):
            check_log_histogram(
                ref_log_count_sections[0]["commands"][index],
                ref_mem_mib[command],
                10,
                "reference memory log histogram %d" % (index + 1),
            )

        ref_labels_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--histogram",
                "--labels",
                "A,B",
                str(ref_mem_path),
            ],
        )
        assert ref_labels_run.returncode == 0, ref_labels_run.stderr
        ref_labels_sections = parse_output(ref_labels_run.stdout)
        assert (
            ref_labels_sections[0]["commands"][0]["histogram"]["label"]
            == "A"
        )
        assert (
            ref_labels_sections[0]["commands"][1]["histogram"]["label"]
            == "B"
        )

        ref_title_svg = ref_root / "reference-title.svg"
        ref_title_html = ref_root / "reference-title.html"
        ref_title_svg_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--histogram",
                "--log-count",
                "--svg",
                str(ref_title_svg),
                "--title",
                "custom <title>",
                str(ref_mem_path),
            ],
        )
        assert ref_title_svg_run.returncode == 0, ref_title_svg_run.stderr
        ref_title_svg_text = ref_root.joinpath("reference-title.svg").read_text(
            encoding="utf-8"
        )
        assert "<title>custom &lt;title&gt;</title>" in ref_title_svg_text
        assert "Metric: Peak resident memory [MiB]" in ref_title_svg_text
        ref_title_html_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--histogram",
                "--log-count",
                "--html",
                str(ref_title_html),
                "--title",
                "custom <title>",
                str(ref_mem_path),
            ],
        )
        assert ref_title_html_run.returncode == 0, ref_title_html_run.stderr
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
            ref_comp_doc = {
                "schema_version": 2,
                "metadata": {"hyperfine_version": "2.0.0"},
                "primary_metric": "memory_peak_resident",
                "results": [
                    {
                        "command": command,
                        "measurements": [
                            {
                                "memory_peak_resident": {
                                    "value": value * 1048576.0,
                                    "unit": "byte",
                                }
                            }
                            for value in ref_comp_mib[command][
                                file_index
                            ]
                        ],
                    }
                    for command in ref_comp_commands
                ],
            }
            ref_comp_path = ref_root / ("reference-comp-%d.json" % file_index)
            ref_comp_path.write_text(json.dumps(ref_comp_doc), encoding="utf-8")
            ref_comp_paths.append(ref_comp_path)
        ref_comp_means = [
            [
                sum(ref_comp_mib[command][file_index])
                / len(ref_comp_mib[command][file_index])
                for file_index in range(2)
            ]
            for command in ref_comp_commands
        ]
        ref_comp_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--comparison",
                "--benchmark-names",
                "A,B",
                str(ref_comp_paths[0]),
                str(ref_comp_paths[1]),
            ],
        )
        assert ref_comp_run.returncode == 0, ref_comp_run.stderr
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
        ref_comp_svg_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--comparison",
                "--benchmark-names",
                "A,B",
                "--svg",
                str(ref_comp_svg),
                str(ref_comp_paths[0]),
                str(ref_comp_paths[1]),
            ],
        )
        assert ref_comp_svg_run.returncode == 0, ref_comp_svg_run.stderr
        check_comparison_svg_file(
            ref_comp_svg,
            "Peak resident memory [MiB]",
            ref_comp_commands,
            ["A", "B"],
            ref_comp_means,
            "reference memory comparison svg",
        )
        ref_comp_html = ref_root / "reference-comparison.html"
        ref_comp_html_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--comparison",
                "--benchmark-names",
                "A,B",
                "--html",
                str(ref_comp_html),
                str(ref_comp_paths[0]),
                str(ref_comp_paths[1]),
            ],
        )
        assert ref_comp_html_run.returncode == 0, ref_comp_html_run.stderr
        check_html_file(
            ref_comp_html,
            ref_comp_svg,
            "hyperfart-plot comparison: Peak resident memory [MiB]",
            "reference memory comparison html",
        )
        ref_comp_repeat = run_plot(
            binary,
            [
                "--reference-metrics",
                "--comparison",
                "--benchmark-names",
                "A,B",
                "--svg",
                str(ref_root / "reference-comparison-repeat.svg"),
                str(ref_comp_paths[0]),
                str(ref_comp_paths[1]),
            ],
        )
        assert ref_comp_repeat.returncode == 0, ref_comp_repeat.stderr
        assert (
            (ref_root / "reference-comparison-repeat.svg").read_bytes()
            == ref_comp_svg.read_bytes()
        )

        ref_param_specs = [
            (
                "A",
                [("p-one", 1.0, [2.0, 4.0]), ("p-two", 2.0, [6.0, 8.0])],
            ),
            (
                "B",
                [
                    ("p-one", 3.0, [10.0, 14.0]),
                    ("p-two", 4.0, [16.0, 20.0]),
                ],
            ),
        ]
        ref_param_paths = []
        ref_param_files_info = []
        for file_index, (file_title, points) in enumerate(ref_param_specs):
            ref_param_results = []
            ref_param_point_info = []
            for command, parameter, mib_values in points:
                ref_param_results.append(
                    {
                        "command": command,
                        "parameters": {"p": {"value": parameter}},
                        "measurements": [
                            {
                                "memory_peak_resident": {
                                    "value": value * 1048576.0,
                                    "unit": "byte",
                                }
                            }
                            for value in mib_values
                        ],
                    }
                )
                mean = sum(mib_values) / len(mib_values)
                variance = sum(
                    (value - mean) ** 2 for value in mib_values
                ) / (len(mib_values) - 1)
                ref_param_point_info.append(
                    (command, parameter, mean, math.sqrt(variance))
                )
            ref_param_doc = {
                "schema_version": 2,
                "metadata": {"hyperfine_version": "2.0.0"},
                "primary_metric": "memory_peak_resident",
                "results": ref_param_results,
            }
            ref_param_path = ref_root / ("reference-param-%d.json" % file_index)
            ref_param_path.write_text(json.dumps(ref_param_doc), encoding="utf-8")
            ref_param_paths.append(ref_param_path)
            ref_param_files_info.append(
                {"path": file_title, "points": ref_param_point_info}
            )
        ref_param_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--parametrized",
                "--titles",
                "A,B",
                "--log-x",
                "--log-y",
                str(ref_param_paths[0]),
                str(ref_param_paths[1]),
            ],
        )
        assert ref_param_run.returncode == 0, ref_param_run.stderr
        _, ref_param_text = split_parametrized_output(ref_param_run.stdout)
        assert ref_param_text == expected_parametrized_text(
            "p",
            "Peak resident memory [MiB]",
            ref_param_files_info,
            log_y=True,
        )
        ref_param_svg = ref_root / "reference-parametrized.svg"
        ref_param_svg_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--parametrized",
                "--titles",
                "A,B",
                "--log-x",
                "--log-y",
                "--svg",
                str(ref_param_svg),
                str(ref_param_paths[0]),
                str(ref_param_paths[1]),
            ],
        )
        assert ref_param_svg_run.returncode == 0, ref_param_svg_run.stderr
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
        ref_param_html_run = run_plot(
            binary,
            [
                "--reference-metrics",
                "--parametrized",
                "--titles",
                "A,B",
                "--log-x",
                "--log-y",
                "--html",
                str(ref_param_html),
                str(ref_param_paths[0]),
                str(ref_param_paths[1]),
            ],
        )
        assert ref_param_html_run.returncode == 0, ref_param_html_run.stderr
        check_html_file(
            ref_param_html,
            ref_param_svg,
            "hyperfart-plot parametrized: p vs Peak resident memory [MiB]",
            "reference memory parametrized html",
        )
        ref_param_log_time = run_plot(
            binary,
            [
                "--reference-metrics",
                "--parametrized",
                "--titles",
                "A,B",
                "--log-x",
                "--log-time",
                str(ref_param_paths[0]),
                str(ref_param_paths[1]),
            ],
        )
        assert ref_param_log_time.returncode == 0, (
            ref_param_log_time.stderr
        )
        assert ref_param_log_time.stdout == ref_param_run.stdout
        _, ref_param_log_time_text = split_parametrized_output(
            ref_param_log_time.stdout
        )
        assert ref_param_log_time_text == ref_param_text

        ref_zero_param_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "memory_peak_resident",
            "results": [
                {
                    "command": "zero",
                    "parameters": {"p": {"value": 1.0}},
                    "measurements": [
                        {
                            "memory_peak_resident": {
                                "value": 0.0,
                                "unit": "byte",
                            }
                        },
                        {
                            "memory_peak_resident": {
                                "value": 0.0,
                                "unit": "byte",
                            }
                        },
                    ],
                }
            ],
        }
        ref_zero_param_path = ref_root / "reference-param-zero.json"
        ref_zero_param_path.write_text(
            json.dumps(ref_zero_param_doc), encoding="utf-8"
        )
        ref_zero_log_y = run_plot(
            binary,
            [
                "--reference-metrics",
                "--parametrized",
                "--log-y",
                str(ref_zero_param_path),
            ],
        )
        assert ref_zero_log_y.returncode == 1, ref_zero_log_y.returncode
        assert ref_zero_log_y.stdout == ""
        assert ref_zero_log_y.stderr.startswith("Error:"), (
            ref_zero_log_y.stderr
        )
        assert "metric 'memory_peak_resident'" in ref_zero_log_y.stderr
        assert "[MiB]" not in ref_zero_log_y.stderr

        ref_unknown_metric = "metric&<m>"
        ref_unknown_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": ref_unknown_metric,
            "results": [
                {
                    "command": "cmd",
                    "measurements": [
                        {ref_unknown_metric: {"value": 1.0}},
                        {ref_unknown_metric: {"value": 2.0}},
                    ],
                }
            ],
        }
        ref_unknown_path = ref_root / "reference-unknown.json"
        ref_unknown_path.write_text(
            json.dumps(ref_unknown_doc), encoding="utf-8"
        )
        ref_unknown_with_time_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": ref_unknown_metric,
            "results": [
                {
                    "command": "cmd",
                    "measurements": [
                        {
                            ref_unknown_metric: {"value": 1.0},
                            "time_wall_clock": {
                                "value": 2.0,
                                "unit": "second",
                            },
                        },
                        {
                            ref_unknown_metric: {"value": 2.0},
                            "time_wall_clock": {
                                "value": 4.0,
                                "unit": "second",
                            },
                        },
                    ],
                }
            ],
        }
        ref_unknown_with_time_path = (
            ref_root / "reference-unknown-time.json"
        )
        ref_unknown_with_time_path.write_text(
            json.dumps(ref_unknown_with_time_doc), encoding="utf-8"
        )

        ref_raw_custom = run_plot(binary, [str(ref_unknown_path)])
        assert ref_raw_custom.returncode == 0, ref_raw_custom.stderr
        ref_raw_custom_sections = parse_output(ref_raw_custom.stdout)
        assert ref_raw_custom_sections[0]["metric"] == ref_unknown_metric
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
        ref_raw_custom_svg_run = run_plot(
            binary,
            ["--svg", str(ref_raw_custom_svg), str(ref_unknown_path)],
        )
        assert ref_raw_custom_svg_run.returncode == 0, (
            ref_raw_custom_svg_run.stderr
        )
        check_svg(
            ref_raw_custom_svg,
            ref_unknown_metric,
            ["cmd"],
            {"cmd": [1.0, 2.0]},
            10,
            "default custom metric svg unchanged",
        )

        ref_unknown_explicit = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "unknown",
                "--svg",
                str(ref_root / "reference-unknown-explicit.svg"),
                str(ref_root / "missing-input.json"),
            ],
        )
        assert ref_unknown_explicit.returncode == 2, (
            ref_unknown_explicit.returncode
        )
        assert ref_unknown_explicit.stdout == ""
        assert ref_unknown_explicit.stderr.startswith("error:"), (
            ref_unknown_explicit.stderr
        )
        assert "unknown metric 'unknown'" in ref_unknown_explicit.stderr
        assert "Usage:" in ref_unknown_explicit.stderr
        assert "could not open file" not in ref_unknown_explicit.stderr
        assert not (ref_root / "reference-unknown-explicit.svg").exists()

        ref_case_explicit = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "TIME_WALL_CLOCK",
                str(ref_all_path),
            ],
        )
        assert ref_case_explicit.returncode == 2, (
            ref_case_explicit.returncode
        )
        assert ref_case_explicit.stdout == ""
        assert ref_case_explicit.stderr.startswith("error:")
        assert "unknown metric 'TIME_WALL_CLOCK'" in ref_case_explicit.stderr

        ref_unknown_primary_svg = ref_root / "reference-unknown-primary.svg"
        ref_unknown_primary = run_plot(
            binary,
            [
                "--reference-metrics",
                "--svg",
                str(ref_unknown_primary_svg),
                str(ref_unknown_path),
            ],
        )
        assert ref_unknown_primary.returncode == 2, (
            ref_unknown_primary.returncode
        )
        assert ref_unknown_primary.stdout == ""
        assert ref_unknown_primary.stderr.startswith("error:"), (
            ref_unknown_primary.stderr
        )
        assert "unknown metric 'metric&<m>'" in ref_unknown_primary.stderr
        assert "Usage:" in ref_unknown_primary.stderr
        assert not ref_unknown_primary_svg.exists()

        ref_explicit_known = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "time_wall_clock",
                str(ref_unknown_with_time_path),
            ],
        )
        assert ref_explicit_known.returncode == 0, (
            ref_explicit_known.stderr
        )
        ref_explicit_known_sections = parse_output(ref_explicit_known.stdout)
        assert (
            ref_explicit_known_sections[0]["metric"]
            == "Wall-clock time [s]"
        )

        ref_missing_metric = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "memory_peak_resident",
                str(ref_unknown_with_time_path),
            ],
        )
        assert ref_missing_metric.returncode == 1, ref_missing_metric.returncode
        assert ref_missing_metric.stdout == ""
        assert ref_missing_metric.stderr.startswith("Error:"), (
            ref_missing_metric.stderr
        )
        assert "missing metric 'memory_peak_resident'" in (
            ref_missing_metric.stderr
        )

        ref_schema_missing_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "results": [
                {
                    "command": "cmd",
                    "measurements": [
                        {"time_wall_clock": {"value": 1.0}}
                    ],
                }
            ],
        }
        ref_schema_missing_path = ref_root / "reference-schema-missing.json"
        ref_schema_missing_path.write_text(
            json.dumps(ref_schema_missing_doc), encoding="utf-8"
        )
        ref_schema_missing = run_plot(
            binary, ["--reference-metrics", str(ref_schema_missing_path)]
        )
        assert ref_schema_missing.returncode == 1
        assert ref_schema_missing.stdout == ""
        assert ref_schema_missing.stderr.startswith("Error:")
        assert "missing required field 'primary_metric'" in (
            ref_schema_missing.stderr
        )

        ref_mix_time_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "mix-cmd",
                    "measurements": [
                        {"time_wall_clock": {"value": 1.0, "unit": "second"}},
                        {"time_wall_clock": {"value": 2.0, "unit": "second"}},
                    ],
                }
            ],
        }
        ref_mix_mem_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "memory_peak_resident",
            "results": [
                {
                    "command": "mix-cmd",
                    "measurements": [
                        {
                            "memory_peak_resident": {
                                "value": 3.0 * 1048576.0,
                                "unit": "byte",
                            }
                        },
                        {
                            "memory_peak_resident": {
                                "value": 5.0 * 1048576.0,
                                "unit": "byte",
                            }
                        },
                    ],
                }
            ],
        }
        ref_mix_time_path = ref_root / "reference-mix-time.json"
        ref_mix_mem_path = ref_root / "reference-mix-mem.json"
        ref_mix_time_path.write_text(json.dumps(ref_mix_time_doc), encoding="utf-8")
        ref_mix_mem_path.write_text(json.dumps(ref_mix_mem_doc), encoding="utf-8")
        ref_mix_run = run_plot(
            binary,
            [
                "--reference-metrics",
                str(ref_mix_time_path),
                str(ref_mix_mem_path),
            ],
        )
        assert ref_mix_run.returncode == 0, ref_mix_run.stderr
        ref_mix_sections = parse_output(ref_mix_run.stdout)
        assert len(ref_mix_sections) == 2
        assert ref_mix_sections[0]["metric"] == "Wall-clock time [s]"
        assert (
            ref_mix_sections[1]["metric"]
            == "Peak resident memory [MiB]"
        )
        check_section(
            ref_mix_sections[0],
            str(ref_mix_time_path),
            "hyperfine 2.0.0",
            "Wall-clock time [s]",
            ["mix-cmd"],
            {"mix-cmd": [1.0, 2.0]},
            "reference mixed time summary",
        )
        check_section(
            ref_mix_sections[1],
            str(ref_mix_mem_path),
            "hyperfine 2.0.0",
            "Peak resident memory [MiB]",
            ["mix-cmd"],
            {"mix-cmd": [3.0, 5.0]},
            "reference mixed memory summary",
        )
        ref_mix_comp = run_plot(
            binary,
            [
                "--reference-metrics",
                "--comparison",
                str(ref_mix_time_path),
                str(ref_mix_mem_path),
            ],
        )
        assert ref_mix_comp.returncode == 1
        assert ref_mix_comp.stdout == ""
        assert ref_mix_comp.stderr.startswith("Error:")
        assert "input files select different metrics: 'time_wall_clock' and " in (
            ref_mix_comp.stderr
        ), ref_mix_comp.stderr
        assert "'memory_peak_resident'" in ref_mix_comp.stderr

        ref_param_time_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "x",
                    "parameters": {"p": {"value": 1.0}},
                    "measurements": [
                        {"time_wall_clock": {"value": 1.0, "unit": "second"}},
                        {"time_wall_clock": {"value": 2.0, "unit": "second"}},
                    ],
                }
            ],
        }
        ref_param_mem_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "memory_peak_resident",
            "results": [
                {
                    "command": "x",
                    "parameters": {"p": {"value": 1.0}},
                    "measurements": [
                        {
                            "memory_peak_resident": {
                                "value": 1.0 * 1048576.0,
                                "unit": "byte",
                            }
                        },
                        {
                            "memory_peak_resident": {
                                "value": 2.0 * 1048576.0,
                                "unit": "byte",
                            }
                        },
                    ],
                }
            ],
        }
        ref_param_time_path = ref_root / "reference-param-time.json"
        ref_param_mem_path = ref_root / "reference-param-mem.json"
        ref_param_time_path.write_text(
            json.dumps(ref_param_time_doc), encoding="utf-8"
        )
        ref_param_mem_path.write_text(
            json.dumps(ref_param_mem_doc), encoding="utf-8"
        )
        ref_mix_param = run_plot(
            binary,
            [
                "--reference-metrics",
                "--parametrized",
                str(ref_param_time_path),
                str(ref_param_mem_path),
            ],
        )
        assert ref_mix_param.returncode == 1
        assert ref_mix_param.stdout == ""
        assert ref_mix_param.stderr.startswith("Error:")
        assert "input files select different metrics: 'time_wall_clock' and " in (
            ref_mix_param.stderr
        ), ref_mix_param.stderr
        assert "'memory_peak_resident'" in ref_mix_param.stderr

        ref_duplicate = run_plot(
            binary,
            [
                "--reference-metrics",
                "--reference-metrics",
                str(ref_all_path),
            ],
        )
        assert ref_duplicate.returncode == 2
        assert ref_duplicate.stdout == ""
        assert ref_duplicate.stderr.startswith("error:")
        assert (
            "option '--reference-metrics' specified more than once"
            in ref_duplicate.stderr
        )
        assert "Usage:" in ref_duplicate.stderr
        ref_equals_target = ref_root / "reference-equals.svg"
        ref_equals = run_plot(
            binary,
            [
                "--reference-metrics=1",
                "--svg",
                str(ref_equals_target),
                str(ref_all_path),
            ],
        )
        assert ref_equals.returncode == 2
        assert ref_equals.stdout == ""
        assert ref_equals.stderr.startswith("error:")
        assert "unknown option '--reference-metrics=1'" in ref_equals.stderr
        assert "Usage:" in ref_equals.stderr
        assert not ref_equals_target.exists()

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
        summary_hyperfine_path.write_text(
            json.dumps(hyperfine_doc, indent=2), encoding="utf-8"
        )
        summary_hyperfart_path.write_text(
            json.dumps(hyperfart_doc, indent=2), encoding="utf-8"
        )
        hyperfine_specs = [
            (hyperfine_display[index], hyperfine_values["time_wall_clock"][command])
            for index, command in enumerate(hyperfine_commands)
        ]
        hyperfart_specs = [
            (command, hyperfart_values["memory_peak_resident"][command])
            for command in hyperfart_commands
        ]
        base_hyperfine = run_plot(binary, [str(summary_hyperfine_path)])
        summary_file = summary_root / "hyperfine-file.json"
        summary_equals = summary_root / "hyperfine-equals.json"
        summary_repeat = summary_root / "hyperfine-repeat.json"
        run_file = run_plot(
            binary, ["--summary-json", str(summary_file), str(summary_hyperfine_path)]
        )
        assert run_file.returncode == 0, run_file.stderr
        assert run_file.stderr == "", run_file.stderr
        assert run_file.stdout == base_hyperfine.stdout
        run_equals = run_plot(
            binary, ["--summary-json=" + str(summary_equals), str(summary_hyperfine_path)]
        )
        assert run_equals.returncode == 0, run_equals.stderr
        assert run_equals.stdout == base_hyperfine.stdout
        raw_file, doc_file = load_summary_json(summary_file)
        raw_equals, doc_equals = load_summary_json(summary_equals)
        assert raw_file == raw_equals
        run_repeat = run_plot(
            binary, ["--summary-json=" + str(summary_repeat), str(summary_hyperfine_path)]
        )
        assert run_repeat.returncode == 0, run_repeat.stderr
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

        base_hyperfart = run_plot(binary, [str(summary_hyperfart_path)])
        summary_hyperfart = summary_root / "hyperfart-summary.json"
        run_hyperfart = run_plot(
            binary,
            ["--summary-json", str(summary_hyperfart), str(summary_hyperfart_path)],
        )
        assert run_hyperfart.returncode == 0, run_hyperfart.stderr
        assert run_hyperfart.stdout == base_hyperfart.stdout
        _, doc_hyperfart = load_summary_json(summary_hyperfart)
        assert list(doc_hyperfart.keys()) == SUMMARY_TOP_KEYS
        check_summary_file(
            doc_hyperfart["files"][0],
            str(summary_hyperfart_path),
            "hyperfart",
            "0.1.0",
            "memory_peak_resident",
            "memory_peak_resident",
            hyperfart_specs,
            "hyperfart summary",
        )

        base_multi = run_plot(binary, [str(summary_hyperfine_path), str(summary_hyperfart_path)])
        summary_multi = summary_root / "multi.json"
        run_multi = run_plot(
            binary,
            [
                "--summary-json",
                str(summary_multi),
                str(summary_hyperfine_path),
                str(summary_hyperfart_path),
            ],
        )
        assert run_multi.returncode == 0, run_multi.stderr
        assert run_multi.stdout == base_multi.stdout
        _, doc_multi = load_summary_json(summary_multi)
        assert list(doc_multi.keys()) == SUMMARY_TOP_KEYS
        assert [item["path"] for item in doc_multi["files"]] == [
            str(summary_hyperfine_path),
            str(summary_hyperfart_path),
        ]
        check_summary_file(
            doc_multi["files"][0],
            str(summary_hyperfine_path),
            "hyperfine",
            "2.0.0",
            "time_wall_clock",
            "time_wall_clock",
            hyperfine_specs,
            "multi hyperfine",
        )
        check_summary_file(
            doc_multi["files"][1],
            str(summary_hyperfart_path),
            "hyperfart",
            "0.1.0",
            "memory_peak_resident",
            "memory_peak_resident",
            hyperfart_specs,
            "multi hyperfart",
        )

        metric_summary = summary_root / "metric-space.json"
        metric_equals = summary_root / "metric-equals.json"
        run_metric = run_plot(
            binary,
            [
                "--metric",
                "memory_peak_resident",
                "--summary-json",
                str(metric_summary),
                str(summary_hyperfine_path),
            ],
        )
        assert run_metric.returncode == 0, run_metric.stderr
        run_metric_equals = run_plot(
            binary,
            [
                "--metric=memory_peak_resident",
                "--summary-json=" + str(metric_equals),
                str(summary_hyperfine_path),
            ],
        )
        assert run_metric_equals.returncode == 0, run_metric_equals.stderr
        raw_metric, doc_metric = load_summary_json(metric_summary)
        raw_metric_equals, _ = load_summary_json(metric_equals)
        assert raw_metric == raw_metric_equals
        metric_specs = [
            (
                hyperfine_display[index],
                hyperfine_values["memory_peak_resident"][command],
            )
            for index, command in enumerate(hyperfine_commands)
        ]
        check_summary_file(
            doc_metric["files"][0],
            str(summary_hyperfine_path),
            "hyperfine",
            "2.0.0",
            "memory_peak_resident",
            "memory_peak_resident",
            metric_specs,
            "explicit metric summary",
        )

        ref_memory_summary = summary_root / "ref-memory.json"
        run_ref_memory = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "memory_peak_resident",
                "--summary-json",
                str(ref_memory_summary),
                str(summary_hyperfine_path),
            ],
        )
        assert run_ref_memory.returncode == 0, run_ref_memory.stderr
        _, doc_ref_memory = load_summary_json(ref_memory_summary)
        ref_memory_specs = [
            (name, [value / 1048576.0 for value in values])
            for name, values in metric_specs
        ]
        check_summary_file(
            doc_ref_memory["files"][0],
            str(summary_hyperfine_path),
            "hyperfine",
            "2.0.0",
            "memory_peak_resident",
            "Peak resident memory [MiB]",
            ref_memory_specs,
            "reference memory summary",
        )
        ref_time_summary = summary_root / "ref-time.json"
        run_ref_time = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "time_wall_clock",
                "--summary-json",
                str(ref_time_summary),
                str(summary_hyperfine_path),
            ],
        )
        assert run_ref_time.returncode == 0, run_ref_time.stderr
        _, doc_ref_time = load_summary_json(ref_time_summary)
        check_summary_file(
            doc_ref_time["files"][0],
            str(summary_hyperfine_path),
            "hyperfine",
            "2.0.0",
            "time_wall_clock",
            "Wall-clock time [s]",
            hyperfine_specs,
            "reference time summary",
        )

        time_plain = summary_root / "time-plain.json"
        time_second = summary_root / "time-second.json"
        time_ms = summary_root / "time-ms.json"
        for target, extra in (
            (time_plain, []),
            (time_second, ["--time-unit", "second"]),
            (time_ms, ["--time-unit", "millisecond"]),
        ):
            result = run_plot(
                binary,
                [*extra, "--summary-json", str(target), str(summary_hyperfine_path)],
            )
            assert result.returncode == 0, result.stderr
        raw_time_plain, _ = load_summary_json(time_plain)
        assert raw_time_plain == load_summary_json(time_second)[0]
        assert raw_time_plain == load_summary_json(time_ms)[0]
        ref_time_ms = summary_root / "ref-time-ms.json"
        run_ref_time_ms = run_plot(
            binary,
            [
                "--reference-metrics",
                "--time-unit",
                "millisecond",
                "--metric",
                "time_wall_clock",
                "--summary-json",
                str(ref_time_ms),
                str(summary_hyperfine_path),
            ],
        )
        assert run_ref_time_ms.returncode == 0, run_ref_time_ms.stderr
        _, doc_ref_time_ms = load_summary_json(ref_time_ms)
        assert load_summary_json(ref_time_ms)[0] == load_summary_json(
            ref_time_summary
        )[0]
        assert doc_ref_time_ms["files"][0]["metric_label"] == "Wall-clock time [s]"

        pct_off = summary_root / "pct-off.json"
        pct_on = summary_root / "pct-on.json"
        for target, extra in ((pct_off, []), (pct_on, ["--percentiles"])):
            result = run_plot(
                binary,
                [*extra, "--summary-json", str(target), str(summary_hyperfine_path)],
            )
            assert result.returncode == 0, result.stderr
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
        summary_compare_path.write_text(
            json.dumps(summary_compare_doc, indent=2), encoding="utf-8"
        )
        comparison_summary = summary_root / "comparison.json"
        comp_args = [
            "--comparison",
            "--benchmark-names",
            "baseline,candidate",
            str(summary_hyperfine_path),
            str(summary_compare_path),
        ]
        base_comparison = run_plot(binary, comp_args)
        assert base_comparison.returncode == 0, base_comparison.stderr
        run_comparison = run_plot(
            binary,
            [
                *comp_args[:3],
                "--summary-json",
                str(comparison_summary),
                *comp_args[3:],
            ],
        )
        assert run_comparison.returncode == 0, run_comparison.stderr
        assert run_comparison.stdout == base_comparison.stdout
        _, doc_comparison = load_summary_json(comparison_summary)
        assert list(doc_comparison.keys()) == SUMMARY_TOP_KEYS + ["comparison"]
        comparison = doc_comparison["comparison"]
        assert list(comparison.keys()) == [
            "metric",
            "metric_label",
            "commands",
            "files",
        ]
        assert comparison["metric"] == "time_wall_clock"
        assert comparison["metric_label"] == "time_wall_clock"
        assert comparison["commands"] == hyperfine_display
        assert len(comparison["files"]) == 2
        expected_means = [
            [expected_summary(hyperfine_values["time_wall_clock"][cmd])["mean"]
             for cmd in hyperfine_commands],
            [expected_summary(compare_values[cmd])["mean"]
             for cmd in hyperfine_commands],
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
            for command_index, expected_mean in enumerate(
                expected_means[file_index]
            ):
                assert_close(
                    item["means"][command_index],
                    expected_mean,
                    "comparison mean %d %d" % (file_index, command_index),
                )
        comparison_default = summary_root / "comparison-default.json"
        run_comparison_default = run_plot(
            binary,
            [
                "--comparison",
                "--summary-json",
                str(comparison_default),
                str(summary_hyperfine_path),
                str(summary_compare_path),
            ],
        )
        assert run_comparison_default.returncode == 0, run_comparison_default.stderr
        _, doc_comparison_default = load_summary_json(comparison_default)
        assert [
            item["label"] for item in doc_comparison_default["comparison"]["files"]
        ] == [str(summary_hyperfine_path), str(summary_compare_path)]

        param_doc_1 = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "p10",
                    "name": "param-ten",
                    "parameters": {"size": {"value": 10}},
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (1.0, 2.0, 3.0)
                    ],
                },
                {
                    "command": "p20",
                    "name": "param-twenty",
                    "parameters": {"size": {"value": 20}},
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (2.0, 3.0, 4.0)
                    ],
                },
            ],
        }
        param_doc_2 = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "p10",
                    "name": "param-ten",
                    "parameters": {"size": {"value": 10}},
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (1.5, 2.5, 3.5)
                    ],
                },
                {
                    "command": "p20",
                    "name": "param-twenty",
                    "parameters": {"size": {"value": 20}},
                    "measurements": [
                        {"time_wall_clock": {"value": value, "unit": "second"}}
                        for value in (2.5, 3.5, 4.5)
                    ],
                },
            ],
        }
        param_path_1 = summary_root / "param-1.json"
        param_path_2 = summary_root / "param-2.json"
        param_path_1.write_text(json.dumps(param_doc_1, indent=2), encoding="utf-8")
        param_path_2.write_text(json.dumps(param_doc_2, indent=2), encoding="utf-8")
        param_summary = summary_root / "parametrized.json"
        param_args = [
            "--parametrized",
            "--titles",
            "alpha,beta",
            str(param_path_1),
            str(param_path_2),
        ]
        base_param = run_plot(binary, param_args)
        assert base_param.returncode == 0, base_param.stderr
        run_param = run_plot(
            binary,
            [
                *param_args[:3],
                "--summary-json",
                str(param_summary),
                *param_args[3:],
            ],
        )
        assert run_param.returncode == 0, run_param.stderr
        assert run_param.stdout == base_param.stdout
        _, doc_param = load_summary_json(param_summary)
        assert list(doc_param.keys()) == SUMMARY_TOP_KEYS + ["parametrized"]
        parametrized = doc_param["parametrized"]
        assert list(parametrized.keys()) == [
            "metric",
            "metric_label",
            "parameter_name",
            "files",
        ]
        assert parametrized["metric"] == "time_wall_clock"
        assert parametrized["metric_label"] == "time_wall_clock"
        assert parametrized["parameter_name"] == "size"
        assert len(parametrized["files"]) == 2
        expected_param_rows = [
            (
                str(param_path_1),
                "alpha",
                [
                    ("param-ten", 10.0, [1.0, 2.0, 3.0]),
                    ("param-twenty", 20.0, [2.0, 3.0, 4.0]),
                ],
            ),
            (
                str(param_path_2),
                "beta",
                [
                    ("param-ten", 10.0, [1.5, 2.5, 3.5]),
                    ("param-twenty", 20.0, [2.5, 3.5, 4.5]),
                ],
            ),
        ]
        for file_index, (expected_path, expected_label, points) in enumerate(
            expected_param_rows
        ):
            item = parametrized["files"][file_index]
            assert list(item.keys()) == ["path", "label", "points"]
            assert item["path"] == expected_path
            assert item["label"] == expected_label
            assert len(item["points"]) == len(points)
            for point_index, (display_name, parameter, values) in enumerate(points):
                point = item["points"][point_index]
                assert list(point.keys()) == [
                    "display_name",
                    "parameter",
                    "mean",
                    "stddev",
                ]
                assert point["display_name"] == display_name
                assert_close(
                    point["parameter"],
                    parameter,
                    "parametrized parameter %d %d" % (file_index, point_index),
                )
                summary = expected_summary(values)
                assert_close(
                    point["mean"],
                    summary["mean"],
                    "parametrized mean %d %d" % (file_index, point_index),
                )
                assert_close(
                    point["stddev"],
                    summary["stddev"],
                    "parametrized stddev %d %d" % (file_index, point_index),
                )
        param_default = summary_root / "parametrized-default.json"
        run_param_default = run_plot(
            binary,
            [
                "--parametrized",
                "--summary-json",
                str(param_default),
                str(param_path_1),
                str(param_path_2),
            ],
        )
        assert run_param_default.returncode == 0, run_param_default.stderr
        _, doc_param_default = load_summary_json(param_default)
        assert [
            item["label"] for item in doc_param_default["parametrized"]["files"]
        ] == [str(param_path_1), str(param_path_2)]

        param_plain_summary = summary_root / "parametrized-plain.json"
        param_log_summary = summary_root / "parametrized-log.json"
        for target, extra in (
            (param_plain_summary, []),
            (param_log_summary, ["--log-x", "--log-y"]),
        ):
            result = run_plot(
                binary,
                [
                    "--parametrized",
                    *extra,
                    "--titles",
                    "alpha,beta",
                    "--summary-json",
                    str(target),
                    str(param_path_1),
                    str(param_path_2),
                ],
            )
            assert result.returncode == 0, result.stderr
        assert load_summary_json(param_plain_summary)[0] == load_summary_json(
            param_log_summary
        )[0]

        title_summary_a = summary_root / "title-a.json"
        title_summary_b = summary_root / "title-b.json"
        title_svg_a = summary_root / "title-a.svg"
        title_svg_b = summary_root / "title-b.svg"
        run_title_a = run_plot(
            binary,
            [
                "--svg",
                str(title_svg_a),
                "--title",
                "Title A",
                "--summary-json",
                str(title_summary_a),
                str(summary_hyperfine_path),
            ],
        )
        assert run_title_a.returncode == 0, run_title_a.stderr
        run_title_b = run_plot(
            binary,
            [
                "--svg",
                str(title_svg_b),
                "--summary-json",
                str(title_summary_b),
                str(summary_hyperfine_path),
            ],
        )
        assert run_title_b.returncode == 0, run_title_b.stderr
        assert load_summary_json(title_summary_a)[0] == load_summary_json(
            title_summary_b
        )[0]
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
            combo_base = run_plot(binary, [*chart_args, str(summary_hyperfine_path)])
            assert combo_base.returncode == 0, combo_base.stderr
            combo_summary = summary_root / ("combo-%d.json" % combo_index)
            combo_run = run_plot(
                binary,
                [
                    *chart_args,
                    "--summary-json",
                    str(combo_summary),
                    str(summary_hyperfine_path),
                ],
            )
            assert combo_run.returncode == 0, combo_run.stderr
            assert combo_run.stdout == combo_base.stdout
            assert combo_run.stderr == ""
            load_summary_json(combo_summary)
        for chart_kind in ("--svg", "--html"):
            suffix = "svg" if chart_kind == "--svg" else "html"
            chart_base = summary_root / ("base.%s" % suffix)
            chart_with = summary_root / ("with.%s" % suffix)
            chart_summary = summary_root / ("chart-%s.json" % suffix)
            base_chart_run = run_plot(
                binary,
                [chart_kind, str(chart_base), str(summary_hyperfine_path)],
            )
            assert base_chart_run.returncode == 0, base_chart_run.stderr
            with_chart_run = run_plot(
                binary,
                [
                    chart_kind,
                    str(chart_with),
                    "--summary-json",
                    str(chart_summary),
                    str(summary_hyperfine_path),
                ],
            )
            assert with_chart_run.returncode == 0, with_chart_run.stderr
            assert with_chart_run.stdout == base_chart_run.stdout
            assert chart_with.read_bytes() == chart_base.read_bytes()
            load_summary_json(chart_summary)

        sort_summary = summary_root / "sort-median.json"
        base_sort = run_plot(
            binary,
            ["--whisker", "--sort-by", "median", str(summary_hyperfine_path)],
        )
        assert base_sort.returncode == 0, base_sort.stderr
        run_sort = run_plot(
            binary,
            [
                "--whisker",
                "--sort-by",
                "median",
                "--summary-json",
                str(sort_summary),
                str(summary_hyperfine_path),
            ],
        )
        assert run_sort.returncode == 0, run_sort.stderr
        assert run_sort.stdout == base_sort.stdout
        _, doc_sort = load_summary_json(sort_summary)
        assert [
            command["display_name"] for command in doc_sort["files"][0]["commands"]
        ] == hyperfine_display
        assert [
            command["index"] for command in doc_sort["files"][0]["commands"]
        ] == [1, 2, 3, 4]

        bad_name_path = summary_root / "bad-name.json"
        bad_name_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "x",
                    "name": 5,
                    "measurements": [
                        {"time_wall_clock": {"value": 1.0, "unit": "second"}}
                    ],
                }
            ],
        }
        bad_name_path.write_text(json.dumps(bad_name_doc), encoding="utf-8")
        bad_name_summary = summary_root / "bad-name-summary.json"
        bad_name_run = run_plot(
            binary,
            [
                "--summary-json",
                str(bad_name_summary),
                str(bad_name_path),
            ],
        )
        assert bad_name_run.returncode == 1
        assert bad_name_run.stdout == ""
        assert bad_name_run.stderr.startswith("Error:")
        assert "name" in bad_name_run.stderr
        assert not bad_name_summary.exists()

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
            failed = run_plot(binary, args)
            assert failed.returncode == 2, failed.stderr
            assert failed.stdout == ""
            assert failed.stderr.startswith("error:")
            assert (
                "option '--summary-json' specified more than once"
                in failed.stderr
            )
            assert "Usage:" in failed.stderr
            assert not adversarial_a.exists() and not adversarial_b.exists()

        invalid_option_cases = (
            (["--summary-json"], "requires a value"),
            (["--summary-json", "", str(summary_hyperfine_path)], "non-empty value"),
            (["--summary-json=", str(summary_hyperfine_path)], "non-empty value"),
            (
                ["--summary-json", str(adversarial_a)],
                "no input files",
            ),
            (
                ["--bins", "0", "--summary-json", str(adversarial_a),
                 str(summary_hyperfine_path)],
                "must be between 1 and 100",
            ),
        )
        for args, expected_error in invalid_option_cases:
            adversarial_a.unlink(missing_ok=True)
            failed = run_plot(binary, args)
            assert failed.returncode == 2, (args, failed.stderr)
            assert failed.stdout == ""
            assert failed.stderr.startswith("error:")
            assert expected_error in failed.stderr, (args, failed.stderr)
            assert "Usage:" in failed.stderr
            assert not adversarial_a.exists()

        dash_cases = (
            (["--summary-json", "-", str(summary_hyperfine_path)], "--summary-json -"),
            (
                ["--summary-json=-", str(summary_hyperfine_path)],
                "--summary-json=-",
            ),
        )
        for args, label in dash_cases:
            failed = run_plot(binary, args, cwd=summary_root)
            assert failed.returncode == 2, (label, failed.stderr)
            assert failed.stdout == ""
            assert failed.stderr.startswith("error:")
            assert "does not accept '-' as a file path" in failed.stderr
            assert "Usage:" in failed.stderr
            assert not (summary_root / "-").exists()

        malformed_summary_path = summary_root / "malformed.json"
        malformed_summary_path.write_text('{"schema_version": 2,', encoding="utf-8")
        schema_summary_path = summary_root / "schema3.json"
        schema_summary_path.write_text(
            json.dumps(
                {
                    "schema_version": 3,
                    "metadata": {"hyperfine_version": "2.0.0"},
                    "primary_metric": "time_wall_clock",
                    "results": [],
                }
            ),
            encoding="utf-8",
        )
        runtime_failure_cases = (
            (
                "missing input",
                ["--summary-json", str(adversarial_a), str(summary_root / "missing.json")],
                "Error:",
            ),
            (
                "malformed json",
                ["--summary-json", str(adversarial_a), str(malformed_summary_path)],
                "Error:",
            ),
            (
                "schema error",
                ["--summary-json", str(adversarial_a), str(schema_summary_path)],
                "Error:",
            ),
            (
                "invalid metric",
                ["--metric", "no_such_metric", "--summary-json",
                 str(adversarial_a), str(summary_hyperfine_path)],
                "Error:",
            ),
            (
                "comparison mismatch",
                ["--comparison", "--summary-json", str(adversarial_a),
                 str(summary_hyperfine_path), str(summary_hyperfart_path)],
                "Error:",
            ),
            (
                "parametrized error",
                ["--parametrized", "--summary-json", str(adversarial_a),
                 str(summary_hyperfart_path)],
                "Error:",
            ),
            (
                "unwritable output",
                ["--summary-json", str(summary_root / "missing-dir" / "summary.json"),
                 str(summary_hyperfine_path)],
                "Error:",
            ),
        )
        for label, args, prefix in runtime_failure_cases:
            adversarial_a.unlink(missing_ok=True)
            failed = run_plot(binary, args)
            assert failed.returncode == 1, (label, failed.stderr)
            assert failed.stdout == "", label
            assert failed.stderr.startswith(prefix), (label, failed.stderr)
            assert not adversarial_a.exists(), label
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

        multi_time_single = run_plot(
            binary,
            ["--metric", "time_wall_clock", str(summary_hyperfine_path)],
        )
        assert multi_time_single.returncode == 0, multi_time_single.stderr
        multi_mem_single = run_plot(
            binary,
            ["--metric", "memory_peak_resident", str(summary_hyperfine_path)],
        )
        assert multi_mem_single.returncode == 0, multi_mem_single.stderr
        multi_one = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                str(summary_hyperfine_path),
            ],
        )
        assert multi_one.returncode == 0, multi_one.stderr
        assert multi_one.stderr == ""
        assert (
            multi_one.stdout
            == multi_time_single.stdout + "\n" + multi_mem_single.stdout
        )
        multi_one_repeat = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                str(summary_hyperfine_path),
            ],
        )
        assert multi_one_repeat.returncode == 0, multi_one_repeat.stderr
        assert multi_one_repeat.stdout == multi_one.stdout
        multi_mixed_eq_first = run_plot(
            binary,
            [
                "--metric=time_wall_clock",
                "--metric",
                "memory_peak_resident",
                str(summary_hyperfine_path),
            ],
        )
        assert multi_mixed_eq_first.returncode == 0, (
            multi_mixed_eq_first.stderr
        )
        assert multi_mixed_eq_first.stdout == multi_one.stdout
        multi_mixed_eq_second = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--metric=memory_peak_resident",
                str(summary_hyperfine_path),
            ],
        )
        assert multi_mixed_eq_second.returncode == 0, (
            multi_mixed_eq_second.stderr
        )
        assert multi_mixed_eq_second.stdout == multi_one.stdout
        multi_one_sections = parse_output(multi_one.stdout)
        assert len(multi_one_sections) == 2
        assert [section["metric"] for section in multi_one_sections] == list(
            multi_metrics
        )
        check_section(
            multi_one_sections[0],
            str(summary_hyperfine_path),
            "hyperfine 2.0.0",
            "time_wall_clock",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            "multi metric hyperfine time section",
            display_commands=hyperfine_display,
        )
        check_section(
            multi_one_sections[1],
            str(summary_hyperfine_path),
            "hyperfine 2.0.0",
            "memory_peak_resident",
            hyperfine_commands,
            hyperfine_values["memory_peak_resident"],
            "multi metric hyperfine memory section",
            display_commands=hyperfine_display,
        )

        multi_pct_time = run_plot(
            binary,
            [
                "--percentiles",
                "--metric",
                "time_wall_clock",
                str(summary_hyperfine_path),
            ],
        )
        assert multi_pct_time.returncode == 0, multi_pct_time.stderr
        multi_pct_mem = run_plot(
            binary,
            [
                "--percentiles",
                "--metric",
                "memory_peak_resident",
                str(summary_hyperfine_path),
            ],
        )
        assert multi_pct_mem.returncode == 0, multi_pct_mem.stderr
        multi_pct = run_plot(
            binary,
            [
                "--percentiles",
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                str(summary_hyperfine_path),
            ],
        )
        assert multi_pct.returncode == 0, multi_pct.stderr
        assert multi_pct.stdout == (
            multi_pct_time.stdout + "\n" + multi_pct_mem.stdout
        )
        multi_pct_sections = parse_output(multi_pct.stdout)
        assert len(multi_pct_sections) == 2
        for section in multi_pct_sections:
            values = hyperfine_values[section["metric"]]
            for command in section["commands"]:
                command_text = hyperfine_commands[command["index"] - 1]
                check_percentiles(
                    command,
                    values[command_text],
                    "multi metric percentiles %s %s"
                    % (section["metric"], command_text),
                )

        multi_f1_time_single = run_plot(
            binary,
            ["--metric", "time_wall_clock", str(summary_hyperfine_path)],
        )
        assert multi_f1_time_single.returncode == 0, (
            multi_f1_time_single.stderr
        )
        multi_f1_mem_single = run_plot(
            binary,
            ["--metric", "memory_peak_resident", str(summary_hyperfine_path)],
        )
        assert multi_f1_mem_single.returncode == 0, multi_f1_mem_single.stderr
        multi_f2_time_single = run_plot(
            binary,
            ["--metric", "time_wall_clock", str(summary_hyperfart_path)],
        )
        assert multi_f2_time_single.returncode == 0, (
            multi_f2_time_single.stderr
        )
        multi_f2_mem_single = run_plot(
            binary,
            ["--metric", "memory_peak_resident", str(summary_hyperfart_path)],
        )
        assert multi_f2_mem_single.returncode == 0, multi_f2_mem_single.stderr
        multi_two = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                str(summary_hyperfine_path),
                str(summary_hyperfart_path),
            ],
        )
        assert multi_two.returncode == 0, multi_two.stderr
        assert multi_two.stdout == (
            multi_f1_time_single.stdout
            + "\n"
            + multi_f1_mem_single.stdout
            + "\n"
            + multi_f2_time_single.stdout
            + "\n"
            + multi_f2_mem_single.stdout
        )
        multi_two_sections = parse_output(multi_two.stdout)
        assert [
            (section["file"], section["metric"])
            for section in multi_two_sections
        ] == [
            (str(summary_hyperfine_path), "time_wall_clock"),
            (str(summary_hyperfine_path), "memory_peak_resident"),
            (str(summary_hyperfart_path), "time_wall_clock"),
            (str(summary_hyperfart_path), "memory_peak_resident"),
        ]
        check_section(
            multi_two_sections[0],
            str(summary_hyperfine_path),
            "hyperfine 2.0.0",
            "time_wall_clock",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            "two-file multi metric hyperfine time",
            display_commands=hyperfine_display,
        )
        check_section(
            multi_two_sections[1],
            str(summary_hyperfine_path),
            "hyperfine 2.0.0",
            "memory_peak_resident",
            hyperfine_commands,
            hyperfine_values["memory_peak_resident"],
            "two-file multi metric hyperfine memory",
            display_commands=hyperfine_display,
        )
        check_section(
            multi_two_sections[2],
            str(summary_hyperfart_path),
            "hyperfart 0.1.0",
            "time_wall_clock",
            hyperfart_commands,
            hyperfart_values["time_wall_clock"],
            "two-file multi metric hyperfart time",
        )
        check_section(
            multi_two_sections[3],
            str(summary_hyperfart_path),
            "hyperfart 0.1.0",
            "memory_peak_resident",
            hyperfart_commands,
            hyperfart_values["memory_peak_resident"],
            "two-file multi metric hyperfart memory",
        )
        multi_two_repeat = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                str(summary_hyperfine_path),
                str(summary_hyperfart_path),
            ],
        )
        assert multi_two_repeat.returncode == 0, multi_two_repeat.stderr
        assert multi_two_repeat.stdout == multi_two.stdout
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
            duplicate_run = run_plot(binary, duplicate_args)
            assert duplicate_run.returncode == 2, duplicate_run.stderr
            assert duplicate_run.stdout == ""
            assert duplicate_run.stderr.startswith(
                "error: option '--metric' contains duplicate metric "
                "'time_wall_clock'\nUsage: hyperfart-plot "
            ), duplicate_run.stderr
            assert "could not open file" not in duplicate_run.stderr
        for empty_args, expected_message in (
            (
                ["--metric"],
                "option '--metric' requires a value",
            ),
            (
                ["--metric", "", str(summary_hyperfine_path)],
                "option '--metric' requires a non-empty value",
            ),
            (
                ["--metric=", str(summary_hyperfine_path)],
                "option '--metric' requires a non-empty value",
            ),
        ):
            empty_run = run_plot(binary, empty_args)
            assert empty_run.returncode == 2, empty_run.stderr
            assert empty_run.stdout == ""
            assert empty_run.stderr.startswith(
                "error: %s\nUsage: hyperfart-plot " % expected_message
            ), empty_run.stderr
        print(
            "ok: duplicate, mixed-form duplicate, missing, and empty "
            "--metric diagnostics exit 2 before reads"
        )

        missing_result_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "one",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": 1.0,
                                "unit": "second",
                            },
                            "extra_metric": {"value": 2.0, "unit": "count"},
                        },
                        {
                            "time_wall_clock": {
                                "value": 2.0,
                                "unit": "second",
                            },
                            "extra_metric": {"value": 3.0, "unit": "count"},
                        },
                    ],
                },
                {
                    "command": "two",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": 3.0,
                                "unit": "second",
                            }
                        }
                    ],
                },
            ],
        }
        missing_result_path = multi_root / "missing-result-metric.json"
        missing_result_path.write_text(
            json.dumps(missing_result_doc), encoding="utf-8"
        )
        preexisting_summary = multi_root / "preexisting-summary.json"
        preexisting_summary.write_text(
            '{"sentinel": true}\n', encoding="utf-8"
        )
        preexisting_bytes = preexisting_summary.read_bytes()
        missing_result_run = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--metric",
                "extra_metric",
                "--summary-json",
                str(preexisting_summary),
                str(missing_result_path),
            ],
        )
        assert missing_result_run.returncode == 1, missing_result_run.stderr
        assert missing_result_run.stdout == ""
        assert missing_result_run.stderr.startswith(
            "Error: %s: " % missing_result_path
        ), missing_result_run.stderr
        assert "missing metric 'extra_metric'" in missing_result_run.stderr
        assert preexisting_summary.read_bytes() == preexisting_bytes
        fresh_summary = multi_root / "missing-metric-summary.json"
        missing_metric_run = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--metric",
                "absent_metric",
                "--summary-json",
                str(fresh_summary),
                str(summary_hyperfine_path),
            ],
        )
        assert missing_metric_run.returncode == 1, missing_metric_run.stderr
        assert missing_metric_run.stdout == ""
        assert "missing metric 'absent_metric'" in missing_metric_run.stderr
        assert not fresh_summary.exists()
        one_metric_file_doc = {
            "schema_version": 2,
            "metadata": {"hyperfine_version": "2.0.0"},
            "primary_metric": "time_wall_clock",
            "results": [
                {
                    "command": "only-time",
                    "measurements": [
                        {
                            "time_wall_clock": {
                                "value": 1.0,
                                "unit": "second",
                            }
                        },
                        {
                            "time_wall_clock": {
                                "value": 2.0,
                                "unit": "second",
                            }
                        },
                    ],
                }
            ],
        }
        one_metric_file_path = multi_root / "one-metric-file.json"
        one_metric_file_path.write_text(
            json.dumps(one_metric_file_doc), encoding="utf-8"
        )
        missing_file_summary = multi_root / "missing-file-metric-summary.json"
        missing_file_run = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                "--summary-json",
                str(missing_file_summary),
                str(summary_hyperfine_path),
                str(one_metric_file_path),
            ],
        )
        assert missing_file_run.returncode == 1, missing_file_run.stderr
        assert missing_file_run.stdout == ""
        assert missing_file_run.stderr.startswith(
            "Error: %s: " % one_metric_file_path
        ), missing_file_run.stderr
        assert "missing metric 'memory_peak_resident'" in (
            missing_file_run.stderr
        )
        assert not missing_file_summary.exists()
        print(
            "ok: missing selected metrics exit 1 with empty stdout and no "
            "summary write while preserving preexisting summary files"
        )

        cpu_values = {
            command: [0.001 * (index + 1)]
            * len(hyperfine_values["time_wall_clock"][command])
            for index, command in enumerate(hyperfine_commands)
        }
        time_default_multi = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--metric",
                "time_cpu",
                str(summary_hyperfine_path),
            ],
        )
        assert time_default_multi.returncode == 0, time_default_multi.stderr
        time_unit_multi = run_plot(
            binary,
            [
                "--time-unit",
                "millisecond",
                "--metric",
                "time_wall_clock",
                "--metric",
                "time_cpu",
                str(summary_hyperfine_path),
            ],
        )
        assert time_unit_multi.returncode == 0, time_unit_multi.stderr
        assert time_unit_multi.stderr == ""
        assert strip_time_summary_lines(time_unit_multi.stdout) == (
            strip_time_summary_lines(time_default_multi.stdout)
        )
        time_unit_sections = parse_output(time_unit_multi.stdout)
        assert len(time_unit_sections) == 2
        assert [section["metric"] for section in time_unit_sections] == [
            "time_wall_clock",
            "time_cpu",
        ]
        for section, values_by_command in (
            (time_unit_sections[0], hyperfine_values["time_wall_clock"]),
            (time_unit_sections[1], cpu_values),
        ):
            for index, command_text in enumerate(hyperfine_commands):
                check_time_unit_command(
                    section["commands"][index],
                    values_by_command[command_text],
                    True,
                    "multi time-unit %s %s"
                    % (section["metric"], command_text),
                    percentiles=False,
                )
        time_unit_summary_plain = multi_root / "time-unit-plain.json"
        time_unit_summary_ms = multi_root / "time-unit-ms.json"
        for target, extra in (
            (time_unit_summary_plain, []),
            (time_unit_summary_ms, ["--time-unit", "millisecond"]),
        ):
            result = run_plot(
                binary,
                [
                    *extra,
                    "--metric",
                    "time_wall_clock",
                    "--metric",
                    "time_cpu",
                    "--summary-json",
                    str(target),
                    str(summary_hyperfine_path),
                ],
            )
            assert result.returncode == 0, result.stderr
        assert load_summary_json(time_unit_summary_plain)[0] == (
            load_summary_json(time_unit_summary_ms)[0]
        )
        bad_time_unit_summary = multi_root / "time-unit-bad.json"
        bad_time_unit = run_plot(
            binary,
            [
                "--time-unit",
                "millisecond",
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                "--summary-json",
                str(bad_time_unit_summary),
                str(summary_hyperfine_path),
            ],
        )
        assert bad_time_unit.returncode == 2, bad_time_unit.stderr
        assert bad_time_unit.stdout == ""
        assert bad_time_unit.stderr.startswith(
            "error: option '--time-unit' can only be used with a time_ "
            "metric; selected metric is 'memory_peak_resident'\n"
            "Usage: hyperfart-plot "
        ), bad_time_unit.stderr
        assert not bad_time_unit_summary.exists()
        print(
            "ok: multi-metric --time-unit converts every time_ section and "
            "rejects a non-time selection before summary output"
        )

        reference_multi = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                str(summary_hyperfine_path),
            ],
        )
        assert reference_multi.returncode == 0, reference_multi.stderr
        reference_sections = parse_output(reference_multi.stdout)
        assert len(reference_sections) == 2
        assert [section["metric"] for section in reference_sections] == [
            "Wall-clock time [s]",
            "Peak resident memory [MiB]",
        ]
        scaled_memory_values = {
            command: [value / 1048576.0 for value in values]
            for command, values in hyperfine_values[
                "memory_peak_resident"
            ].items()
        }
        check_section(
            reference_sections[0],
            str(summary_hyperfine_path),
            "hyperfine 2.0.0",
            "Wall-clock time [s]",
            hyperfine_commands,
            hyperfine_values["time_wall_clock"],
            "multi reference time section",
            display_commands=hyperfine_display,
        )
        check_section(
            reference_sections[1],
            str(summary_hyperfine_path),
            "hyperfine 2.0.0",
            "Peak resident memory [MiB]",
            hyperfine_commands,
            scaled_memory_values,
            "multi reference memory section",
            display_commands=hyperfine_display,
        )
        reference_multi_summary = multi_root / "reference-multi.json"
        reference_multi_with_summary = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                "--summary-json",
                str(reference_multi_summary),
                str(summary_hyperfine_path),
            ],
        )
        assert reference_multi_with_summary.returncode == 0, (
            reference_multi_with_summary.stderr
        )
        assert reference_multi_with_summary.stdout == reference_multi.stdout
        _, reference_multi_doc = load_summary_json(reference_multi_summary)
        assert [
            item["metric_label"] for item in reference_multi_doc["files"]
        ] == ["Wall-clock time [s]", "Peak resident memory [MiB]"]
        assert [
            item["metric"] for item in reference_multi_doc["files"]
        ] == ["time_wall_clock", "memory_peak_resident"]
        unknown_reference = run_plot(
            binary,
            [
                "--reference-metrics",
                "--metric",
                "time_wall_clock",
                "--metric",
                "unknown_metric",
                str(multi_missing_input),
            ],
        )
        assert unknown_reference.returncode == 2, unknown_reference.stderr
        assert unknown_reference.stdout == ""
        assert unknown_reference.stderr.startswith(
            "error: unknown metric 'unknown_metric' for "
            "--reference-metrics\nUsage: hyperfart-plot "
        ), unknown_reference.stderr
        assert "could not open file" not in unknown_reference.stderr
        print(
            "ok: multi-metric --reference-metrics scales and labels each "
            "metric independently and rejects unknown selections before reads"
        )

        multi_summary_a = multi_root / "multi-summary-a.json"
        multi_summary_b = multi_root / "multi-summary-b.json"
        multi_summary_run_a = run_plot(
            binary,
            [
                "--summary-json",
                str(multi_summary_a),
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                str(summary_hyperfine_path),
                str(summary_hyperfart_path),
            ],
        )
        assert multi_summary_run_a.returncode == 0, multi_summary_run_a.stderr
        assert multi_summary_run_a.stderr == ""
        assert multi_summary_run_a.stdout == multi_two.stdout
        multi_summary_run_b = run_plot(
            binary,
            [
                "--summary-json",
                str(multi_summary_b),
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                str(summary_hyperfine_path),
                str(summary_hyperfart_path),
            ],
        )
        assert multi_summary_run_b.returncode == 0, multi_summary_run_b.stderr
        raw_summary_a, multi_summary_doc = load_summary_json(
            multi_summary_a
        )
        raw_summary_b, _ = load_summary_json(multi_summary_b)
        assert raw_summary_a == raw_summary_b
        assert multi_summary_run_a.stdout == multi_summary_run_b.stdout
        assert list(multi_summary_doc.keys()) == SUMMARY_TOP_KEYS
        assert multi_summary_doc["schema"] == "hyperfart-plot-summary/v1"
        assert "comparison" not in multi_summary_doc
        assert "parametrized" not in multi_summary_doc
        assert len(multi_summary_doc["files"]) == 4
        assert [
            item["path"] for item in multi_summary_doc["files"]
        ] == [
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
            (
                "hyperfine",
                "2.0.0",
                "time_wall_clock",
                hyperfine_specs,
                "multi summary hyperfine time",
            ),
            (
                "hyperfine",
                "2.0.0",
                "memory_peak_resident",
                metric_specs,
                "multi summary hyperfine memory",
            ),
            (
                "hyperfart",
                "0.1.0",
                "time_wall_clock",
                hyperfart_time_specs,
                "multi summary hyperfart time",
            ),
            (
                "hyperfart",
                "0.1.0",
                "memory_peak_resident",
                hyperfart_memory_specs,
                "multi summary hyperfart memory",
            ),
        )
        for index, (
            provider,
            version,
            metric_name,
            specs,
            label,
        ) in enumerate(summary_specs):
            file_obj = multi_summary_doc["files"][index]
            assert list(file_obj.keys()) == SUMMARY_FILE_KEYS
            check_summary_file(
                file_obj,
                (
                    str(summary_hyperfine_path)
                    if provider == "hyperfine"
                    else str(summary_hyperfart_path)
                ),
                provider,
                version,
                metric_name,
                metric_name,
                specs,
                label,
            )
        unwritable_multi_summary = (
            multi_root / "missing-dir" / "multi-summary.json"
        )
        multi_write_failure = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                "--summary-json",
                str(unwritable_multi_summary),
                str(summary_hyperfine_path),
            ],
        )
        assert multi_write_failure.returncode == 1, (
            multi_write_failure.stderr
        )
        assert multi_write_failure.stdout == ""
        assert multi_write_failure.stderr.startswith("Error:")
        assert not unwritable_multi_summary.exists()
        print(
            "ok: multi-metric --summary-json keeps v1 keys and writes "
            "file-major metric-major file objects byte-identically"
        )

        conflict_chart_cases = (
            ["--histogram"],
            ["--progression"],
            ["--whisker"],
            ["--comparison"],
            ["--parametrized"],
        )
        for chart_args in conflict_chart_cases:
            chart_run = run_plot(
                binary,
                [
                    "--metric",
                    "time_wall_clock",
                    "--metric",
                    "memory_peak_resident",
                    *chart_args,
                    str(multi_missing_input),
                ],
            )
            assert chart_run.returncode == 2, chart_run.stderr
            assert chart_run.stdout == ""
            assert chart_run.stderr.startswith(
                "error: option '%s' cannot be combined with multiple "
                "metrics\nUsage: hyperfart-plot " % chart_args[0]
            ), chart_run.stderr
            assert "could not open file" not in chart_run.stderr
        for chart_option in ("--svg", "--html"):
            chart_target = multi_root / (
                "conflict.svg" if chart_option == "--svg"
                else "conflict.html"
            )
            chart_target.unlink(missing_ok=True)
            chart_run = run_plot(
                binary,
                [
                    "--metric",
                    "time_wall_clock",
                    "--metric",
                    "memory_peak_resident",
                    chart_option,
                    str(chart_target),
                    str(multi_missing_input),
                ],
            )
            assert chart_run.returncode == 2, chart_run.stderr
            assert chart_run.stdout == ""
            assert chart_run.stderr.startswith(
                "error: option '%s' cannot be combined with multiple "
                "metrics\nUsage: hyperfart-plot " % chart_option
            ), chart_run.stderr
            assert "could not open file" not in chart_run.stderr
            assert not chart_target.exists()
        combined_svg = multi_root / "combined-conflict.svg"
        combined_summary = multi_root / "combined-conflict-summary.json"
        combined_svg.unlink(missing_ok=True)
        combined_summary.unlink(missing_ok=True)
        combined_run = run_plot(
            binary,
            [
                "--metric",
                "time_wall_clock",
                "--metric",
                "memory_peak_resident",
                "--svg",
                str(combined_svg),
                "--summary-json",
                str(combined_summary),
                str(multi_missing_input),
            ],
        )
        assert combined_run.returncode == 2, combined_run.stderr
        assert combined_run.stdout == ""
        assert combined_run.stderr.startswith(
            "error: option '--svg' cannot be combined with multiple metrics\n"
            "Usage: hyperfart-plot "
        ), combined_run.stderr
        assert not combined_svg.exists()
        assert not combined_summary.exists()
        dependent_cases = (
            (
                ["--bins", "5"],
                "option '--bins' requires '--histogram' or a histogram "
                "'--svg' or '--html' output",
            ),
            (
                ["--min", "1"],
                "option '--min' requires '--histogram' or a histogram "
                "'--svg' or '--html' output",
            ),
            (
                ["--max", "2"],
                "option '--max' requires '--histogram' or a histogram "
                "'--svg' or '--html' output",
            ),
            (
                ["--log-count"],
                "option '--log-count' requires '--histogram' or a histogram "
                "'--svg' or '--html' output",
            ),
            (
                ["--labels", "A,B"],
                "option '--labels' requires '--histogram' or '--whisker' "
                "output",
            ),
            (
                ["--benchmark-names", "A,B"],
                "option '--benchmark-names' requires '--comparison'",
            ),
            (
                ["--titles", "A,B"],
                "option '--titles' requires '--parametrized'",
            ),
            (
                ["--log-x"],
                "option '--log-x' requires '--parametrized'",
            ),
            (
                ["--sort-by", "median"],
                "option '--sort-by' requires '--whisker'",
            ),
        )
        for dependent_args, expected_message in dependent_cases:
            dependent_run = run_plot(
                binary,
                [
                    "--metric",
                    "time_wall_clock",
                    "--metric",
                    "memory_peak_resident",
                    *dependent_args,
                    str(multi_missing_input),
                ],
            )
            assert dependent_run.returncode == 2, dependent_run.stderr
            assert dependent_run.stdout == ""
            assert dependent_run.stderr.startswith(
                "error: %s\nUsage: hyperfart-plot " % expected_message
            ), dependent_run.stderr
            assert "could not open file" not in dependent_run.stderr
            assert "multiple metrics" not in dependent_run.stderr
        print(
            "ok: multi-metric chart selectors and outputs conflict before "
            "reads while chart-dependent validation keeps existing errors"
        )

        if legacy_binary is not None:
            assert legacy_binary.is_file(), legacy_binary
            legacy_multi_summary = multi_root / "legacy-multi-summary.json"
            legacy_multi = run_plot(
                legacy_binary,
                [
                    "--metric",
                    "time_wall_clock",
                    "--metric",
                    "memory_peak_resident",
                    "--summary-json",
                    str(legacy_multi_summary),
                    str(summary_hyperfine_path),
                ],
            )
            assert legacy_multi.returncode == 2, legacy_multi.returncode
            assert legacy_multi.stdout == ""
            assert legacy_multi.stderr.startswith(
                "error: option '--metric' specified more than once\n"
                "Usage: hyperfart-plot "
            ), legacy_multi.stderr
            assert not legacy_multi_summary.exists()
            new_multi_summary = multi_root / "new-multi-summary.json"
            new_multi = run_plot(
                binary,
                [
                    "--metric",
                    "time_wall_clock",
                    "--metric",
                    "memory_peak_resident",
                    "--summary-json",
                    str(new_multi_summary),
                    str(summary_hyperfine_path),
                ],
            )
            assert new_multi.returncode == 0, new_multi.stderr
            new_multi_sections = parse_output(new_multi.stdout)
            assert len(new_multi_sections) == 2
            assert [
                section["metric"] for section in new_multi_sections
            ] == list(multi_metrics)
            _, new_multi_doc = load_summary_json(new_multi_summary)
            assert len(new_multi_doc["files"]) == 2
            assert [
                item["metric"] for item in new_multi_doc["files"]
            ] == list(multi_metrics)
            legacy_default = run_plot(
                legacy_binary, [str(summary_hyperfine_path)]
            )
            current_default = run_plot(
                binary, [str(summary_hyperfine_path)]
            )
            assert legacy_default.returncode == 0, legacy_default.stderr
            assert current_default.returncode == 0, current_default.stderr
            assert legacy_default.stdout == current_default.stdout
            assert legacy_default.stderr == current_default.stderr == ""
            legacy_single_summary = multi_root / "legacy-single.json"
            current_single_summary = multi_root / "current-single.json"
            legacy_explicit = run_plot(
                legacy_binary,
                [
                    "--metric",
                    "memory_peak_resident",
                    "--summary-json",
                    str(legacy_single_summary),
                    str(summary_hyperfine_path),
                ],
            )
            current_explicit = run_plot(
                binary,
                [
                    "--metric",
                    "memory_peak_resident",
                    "--summary-json",
                    str(current_single_summary),
                    str(summary_hyperfine_path),
                ],
            )
            assert legacy_explicit.returncode == 0, legacy_explicit.stderr
            assert current_explicit.returncode == 0, current_explicit.stderr
            assert legacy_explicit.stdout == current_explicit.stdout
            assert legacy_explicit.stderr == current_explicit.stderr == ""
            assert (
                legacy_single_summary.read_bytes()
                == current_single_summary.read_bytes()
            )
            print(
                "ok: fail-on-old-state legacy binary rejects repeated --metric "
                "while new binary succeeds and single-metric bytes match"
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
