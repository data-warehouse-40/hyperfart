#!/usr/bin/env python3
"""Deterministic CLI integration checks for hyperfart-plot."""

from __future__ import annotations

import json
import math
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
HIST_BIN_RE = re.compile(r"^    bin (\d+) (\[[^\]]*[\)\]]) count=(-?\d+) \|(#*)$")
T_CRITICAL_95_DF1 = 12.7062
OUTLIER_THRESHOLD = 1.4826 * 10.0


def resolve_binary(argument: str | None) -> Path:
    if argument is None:
        return DEFAULT_BINARY
    candidate = Path(argument)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    return (ROOT / candidate).resolve()


def run_plot(binary: Path, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=10,
        env=PLOT_ENV,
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
        half = T_CRITICAL_95_DF1 * stddev / math.sqrt(n)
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


def expected_histogram(values: list[float], bins: int) -> list[int]:
    minimum = min(values)
    maximum = max(values)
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


def check_histogram(
    command: dict,
    values: list[float],
    bins: int,
    label: str,
) -> None:
    assert "histogram" in command, label
    histogram = command["histogram"]
    expected = expected_histogram(values, bins)
    assert histogram["bins"] == len(expected), (label, histogram["bins"], len(expected))
    assert histogram["samples"] == len(values), (label, histogram["samples"])
    rows = histogram["rows"]
    assert len(rows) == len(expected), (label, len(rows), len(expected))
    assert sum(row["count"] for row in rows) == len(values), label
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


def check_svg(
    svg_path: Path,
    metric: str,
    commands: list[str],
    values: dict[str, list[float]],
    bins: int,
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
    assert root.tag == namespace + "svg", root.tag
    assert root.attrib["width"].isdigit(), root.attrib
    assert root.attrib["height"].isdigit(), root.attrib
    assert root.attrib["viewBox"].startswith("0 0 "), root.attrib
    titles = root.findall(namespace + "title")
    assert len(titles) == 1 and metric in (titles[0].text or ""), label
    groups = root.findall(namespace + "g")
    assert len(groups) == len(commands), (label, len(groups))
    expected_bars = sum(
        len(expected_histogram(values[command], bins)) for command in commands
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
        assert "Command %d: %s" % (index + 1, command) in joined, (
            label,
            command,
        )
        expected = expected_histogram(values[command], bins)
        for count in expected:
            assert "count=%d" % count in joined, (label, count)
    return text


def parse_output(text: str) -> list[dict]:
    sections: list[dict] = []
    current = None
    command = None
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
        elif line.startswith("  Histogram for Command "):
            assert command is not None, line
            match = HIST_HEADER_RE.match(line)
            assert match is not None, line
            assert int(match.group(1)) == command["index"], line
            command["histogram"] = {
                "bins": int(match.group(2)),
                "samples": int(match.group(3)),
                "rows": [],
            }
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


def assert_close(actual: float, expected: float, label: str) -> None:
    tolerance = max(1.0e-12, 1.0e-9 * abs(expected))
    assert abs(actual - expected) <= tolerance, (
        "%s: actual %.17g expected %.17g" % (label, actual, expected)
    )


def check_section(
    section: dict,
    expected_file: str,
    expected_version: str,
    expected_metric: str,
    commands: list[str],
    metric_values: dict[str, list[float]],
    label: str,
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
        assert command["command"] == command_text, (command["command"], command_text)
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


def main() -> int:
    binary = resolve_binary(sys.argv[1] if len(sys.argv) > 1 else None)
    assert binary.is_file(), "missing binary %s" % binary

    hyperfine_doc, hyperfine_commands, hyperfine_values = hyperfine_fixture()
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

        version_run = run_plot(binary, ["--version"])
        assert version_run.returncode == 0, version_run.stderr
        assert version_run.stdout == "hyperfart-plot 0.1.0\n", version_run.stdout
        assert version_run.stderr == "", version_run.stderr

        help_run = run_plot(binary, ["--help"])
        assert help_run.returncode == 0, help_run.stderr
        assert (
            "Usage: hyperfart-plot [--metric NAME] [--bins N] [--histogram] "
            "[--svg FILE] [--help] [--version] FILE..."
        ) in help_run.stdout
        for option in ("--metric", "--bins", "--histogram", "--svg"):
            assert option in help_run.stdout, option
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
        ):
            chart_error = run_plot(binary, args)
            assert chart_error.returncode == 2, (label, chart_error.returncode)
            assert chart_error.stdout == "", (label, chart_error.stdout)
            assert "error:" in chart_error.stderr, (label, chart_error.stderr)
            assert "Usage:" in chart_error.stderr, (label, chart_error.stderr)
        print("ok: --bins and --svg usage errors exit 2")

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

    print("passed: hyperfart-plot cli tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
