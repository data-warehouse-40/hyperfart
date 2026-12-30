#!/usr/bin/env python3
"""Cross-format decimal export round-trip checks for hyperfart.

The test runs deterministic debug-mode commands with all five export formats
enabled at once and checks numeric round-trips, table shape, command text, and
markup display formatting across JSON, CSV, Markdown, AsciiDoc, and org-mode.
"""

from __future__ import annotations

import csv
import io
import json
import math
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BINARY = ROOT / "bin" / "hyperfart"
RANDOM_SEED = 20261229
RANDOM_COUNT = 16
TIME_SCALES = {
    "ns": 1.0e-9,
    "µs": 1.0e-6,
    "ms": 1.0e-3,
    "s": 1.0,
    "min": 60.0,
    "h": 3600.0,
}
CSV_HEADER = [
    "command",
    "time_wall_clock_unit",
    "time_wall_clock_mean",
    "time_wall_clock_stddev",
    "time_wall_clock_median",
    "time_wall_clock_min",
    "time_wall_clock_max",
    "memory_peak_resident_unit",
    "memory_peak_resident_mean",
    "memory_peak_resident_stddev",
    "memory_peak_resident_median",
    "memory_peak_resident_min",
    "memory_peak_resident_max",
]


def bits(value: float) -> int:
    return struct.unpack(">Q", struct.pack(">d", value))[0]


def build_random_numbers() -> list[str]:
    rng = random.Random(RANDOM_SEED)
    values = []
    while len(values) < RANDOM_COUNT:
        scaled = rng.randint(-100_000_000, 100_000_000)
        if scaled == 0:
            continue
        sign = "-" if scaled < 0 else ""
        whole, fraction = divmod(abs(scaled), 1_000_000)
        values.append(f"{sign}{whole}.{fraction:06d}")
    return values


def build_groups() -> list[tuple[str, list[str]]]:
    below_small_threshold = repr(math.nextafter(1.0e-5, -math.inf))
    above_small_threshold = repr(math.nextafter(1.0e-5, math.inf))
    below_large_threshold = repr(math.nextafter(1.0e16, -math.inf))
    above_large_threshold = repr(math.nextafter(1.0e16, math.inf))
    small = [
        "-0.0",
        "5e-324",
        "2.2250738585072014e-308",
        "1e-7",
        "1e-6",
        "1e-5",
        below_small_threshold,
        above_small_threshold,
        "0.000000000001",
        "0.123456789012",
        "0.999999999999",
        "0.9999999999999999",
        "1.000000000001",
        "-0.123456789012",
        repr(2.0 ** -645),
    ]
    medium = [
        "9.6",
        "9.999999999999998",
        "1e-4",
        "1e15",
        "1e16",
        below_large_threshold,
        above_large_threshold,
        "1e20",
        "1.7976931348623157e308",
        "9.999999999999",
    ]
    random_group = ["12.345678"] + build_random_numbers()
    return [("small", small), ("medium-large", medium), ("random", random_group)]


def select_time_unit(values: list[float]) -> str:
    selected = None
    for value in values:
        if value != 0.0:
            selected = value
            break
    if selected is None:
        return "s"
    magnitude = abs(selected)
    if magnitude >= 3600.0:
        return "h"
    if magnitude >= 60.0:
        return "min"
    if magnitude >= 1.0:
        return "s"
    if magnitude >= 1.0e-3:
        return "ms"
    if magnitude >= 1.0e-6:
        return "µs"
    return "ns"


def expected_display(value: float, unit: str) -> str:
    if value == 0.0:
        scaled = 0.0
    else:
        scaled = value / TIME_SCALES[unit]
    precision = 3 if unit == "s" else 1
    return f"{scaled:.{precision}f}"


def reject_json_constant(token: str) -> None:
    raise ValueError(f"non-finite JSON constant {token}")


def check_json_numbers_finite(node, path: str) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            check_json_numbers_finite(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            check_json_numbers_finite(value, f"{path}[{index}]")
    elif isinstance(node, float):
        if not math.isfinite(node):
            raise AssertionError(f"{path} is not finite: {node!r}")


def parse_markup(kind: str, text: str) -> tuple[str, list[dict[str, str]]]:
    lines = text.splitlines()
    rows = []
    if kind == "markdown":
        header = [cell.strip() for cell in lines[0].strip("|").split("|")]
        assert header[0] == "Command", lines[0]
        assert header[1].startswith("Mean Wall Time [") and header[1].endswith("]"), header
        assert header[2:] == ["Change", "Factor"], header
        assert lines[1] == "|:---|---:|---:|:---|", lines[1]
        unit = header[1][header[1].index("[") + 1 : -1]
        data_lines = lines[2:]
        assert len(data_lines) > 0
        for line in data_lines:
            assert line.startswith("| ") and line.endswith(" |"), line
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            assert len(cells) == 4, cells
            assert cells[0].startswith("`") and cells[0].endswith("`"), cells[0]
            rows.append(
                {
                    "command": cells[0][1:-1],
                    "mean": cells[1],
                    "change": cells[2],
                    "factor": cells[3],
                }
            )
    elif kind == "asciidoc":
        assert lines[0] == '[cols="<,>,>,<"]', lines[0]
        assert lines[1] == "|===", lines[1]
        content = [line for line in lines[2:] if line != ""]
        assert content[0] == "| Command", content[0]
        assert content[1].startswith("| Mean Wall Time [") and content[1].endswith("]"), content
        assert content[2] == "| Change", content[2]
        assert content[3] == "| Factor", content[3]
        assert content[-1] == "|===", content[-1]
        unit = content[1][content[1].index("[") + 1 : -1]
        body = content[4:-1]
        assert len(body) % 4 == 0, len(body)
        for index in range(0, len(body), 4):
            command_line, mean_line, change_line, factor_line = body[index : index + 4]
            assert command_line.startswith("| `") and command_line.endswith("`"), command_line
            assert mean_line.startswith("| "), mean_line
            assert change_line.startswith("|"), change_line
            assert factor_line.startswith("|"), factor_line
            rows.append(
                {
                    "command": command_line[3:-1],
                    "mean": mean_line[2:].strip(),
                    "change": change_line[1:].strip(),
                    "factor": factor_line[1:].strip(),
                }
            )
    else:
        header_cells = [cell.strip() for cell in lines[0].strip("|").split("|")]
        assert header_cells[0] == "Command", header_cells
        assert header_cells[1].startswith("Mean Wall Time [") and header_cells[1].endswith("]"), header_cells
        assert header_cells[2:] == ["Change", "Factor"], header_cells
        assert lines[1] == "|--+--+--+--|", lines[1]
        unit = header_cells[1][header_cells[1].index("[") + 1 : -1]
        for line in lines[2:]:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            assert len(cells) == 4, cells
            assert cells[0].startswith("=") and cells[0].endswith("="), cells[0]
            rows.append(
                {
                    "command": cells[0][1:-1],
                    "mean": cells[1],
                    "change": cells[2],
                    "factor": cells[3],
                }
            )
    return unit, rows


def run_group(binary: Path, group_name: str, numbers: list[str]) -> None:
    commands = [f"sleep {number}" for number in numbers]
    expected_values = [float(number) for number in numbers]
    with tempfile.TemporaryDirectory(prefix="hyperfart-roundtrip-") as temp:
        directory = Path(temp)
        paths = {
            "json": directory / "out.json",
            "csv": directory / "out.csv",
            "markdown": directory / "out.md",
            "asciidoc": directory / "out.adoc",
            "orgmode": directory / "out.org",
        }
        args = [
            str(binary),
            "--debug-mode",
            "-r",
            "1",
            "--style",
            "none",
            "--export-json",
            str(paths["json"]),
            "--export-csv",
            str(paths["csv"]),
            "--export-markdown",
            str(paths["markdown"]),
            "--export-asciidoc",
            str(paths["asciidoc"]),
            "--export-orgmode",
            str(paths["orgmode"]),
            *commands,
        ]
        result = subprocess.run(args, text=True, capture_output=True, timeout=30)
        assert result.returncode == 0, (group_name, result.returncode, result.stderr)
        check_json(group_name, paths["json"], commands, expected_values)
        check_csv(group_name, paths["csv"], commands, expected_values)
        check_markup(group_name, paths, commands, expected_values)


def check_json(
    group_name: str,
    path: Path,
    commands: list[str],
    expected_values: list[float],
) -> None:
    text = path.read_text(encoding="utf-8")
    data = json.loads(text, parse_constant=reject_json_constant)
    check_json_numbers_finite(data, group_name)
    assert data["primary_metric"] == "time_wall_clock", data["primary_metric"]
    results = data["results"]
    assert len(results) == len(commands), (group_name, len(results), len(commands))
    for index, (result, command, expected) in enumerate(
        zip(results, commands, expected_values)
    ):
        label = f"{group_name} json row {index} ({command})"
        assert result["command"] == command, (label, result["command"])
        measurements = result["measurements"]
        assert len(measurements) == 1, (label, len(measurements))
        measurement = measurements[0]
        assert measurement["exit_code"] == 0, (label, measurement["exit_code"])
        wall = measurement["time_wall_clock"]
        assert wall["unit"] == "second", (label, wall)
        value = wall["value"]
        assert isinstance(value, float) and math.isfinite(value), (label, value)
        assert bits(value) == bits(expected), (label, value, expected)
        for metric in ("time_cpu", "time_user", "time_system", "memory_peak_resident"):
            metric_value = measurement[metric]["value"]
            assert isinstance(metric_value, float) and math.isfinite(metric_value), (
                label,
                metric,
                metric_value,
            )
            assert metric_value == 0.0, (label, metric, metric_value)
        summary = result["summary"]["time_wall_clock"]
        assert summary["unit"] == "second", (label, summary)
        assert summary["count"] == 1, (label, summary)
        assert summary["stddev"] is None, (label, summary)
        assert math.isfinite(summary["mean"]), (label, summary)
        if expected == 0.0:
            assert summary["mean"] == 0.0, (label, summary["mean"])
        else:
            assert bits(summary["mean"]) == bits(expected), (label, summary["mean"], expected)
        for field in ("median", "min", "max"):
            assert bits(summary[field]) == bits(expected), (
                label,
                field,
                summary[field],
                expected,
            )
        for metric in ("time_cpu", "time_user", "time_system", "memory_peak_resident"):
            entry = result["summary"][metric]
            assert entry["count"] == 1 and entry["stddev"] is None, (label, metric, entry)
            for field in ("mean", "median", "min", "max"):
                assert entry[field] == 0.0, (label, metric, field, entry[field])


def check_csv(
    group_name: str,
    path: Path,
    commands: list[str],
    expected_values: list[float],
) -> None:
    reader = csv.reader(io.StringIO(path.read_text(encoding="utf-8")))
    rows = list(reader)
    assert rows[0] == CSV_HEADER, (group_name, rows[0])
    assert len(rows) - 1 == len(commands), (group_name, len(rows) - 1, len(commands))
    for index, (row, command, expected) in enumerate(
        zip(rows[1:], commands, expected_values)
    ):
        label = f"{group_name} csv row {index} ({command})"
        assert len(row) == len(CSV_HEADER), (label, len(row))
        record = dict(zip(CSV_HEADER, row))
        assert record["command"] == command, (label, record["command"])
        assert record["time_wall_clock_unit"] == "s", (label, record)
        assert record["time_wall_clock_stddev"] == "", (label, record)
        for field in ("mean", "median", "min", "max"):
            text = record[f"time_wall_clock_{field}"]
            assert text != "", (label, field)
            value = float(text)
            assert math.isfinite(value), (label, field, value)
            if field == "mean" and expected == 0.0:
                assert value == 0.0, (label, field, value)
            else:
                assert bits(value) == bits(expected), (label, field, text, expected)
        assert record["memory_peak_resident_unit"] == "B", (label, record)
        assert record["memory_peak_resident_stddev"] == "", (label, record)
        for field in ("mean", "median", "min", "max"):
            text = record[f"memory_peak_resident_{field}"]
            assert text != "", (label, field)
            value = float(text)
            assert value == 0.0 and math.isfinite(value), (label, field, text)


def check_markup(
    group_name: str,
    paths: dict[str, Path],
    commands: list[str],
    expected_values: list[float],
) -> None:
    expected_unit = select_time_unit(expected_values)
    parsed = {}
    for kind in ("markdown", "asciidoc", "orgmode"):
        text = paths[kind].read_text(encoding="utf-8")
        unit, rows = parse_markup(kind, text)
        assert unit == expected_unit, (group_name, kind, unit, expected_unit)
        assert len(rows) == len(commands), (group_name, kind, len(rows), len(commands))
        parsed[kind] = rows
    for index, (command, expected) in enumerate(zip(commands, expected_values)):
        label = f"{group_name} markup row {index} ({command})"
        expected_mean = expected_display(expected, expected_unit)
        reference_row = parsed["markdown"][index]
        assert reference_row["command"] == command, (label, reference_row)
        assert reference_row["mean"] == expected_mean, (
            label,
            reference_row["mean"],
            expected_mean,
        )
        for kind in ("asciidoc", "orgmode"):
            row = parsed[kind][index]
            assert row["command"] == command, (label, kind, row)
            assert row["mean"] == reference_row["mean"], (label, kind, row, reference_row)
            assert row["change"] == reference_row["change"], (label, kind, row, reference_row)
            assert row["factor"] == reference_row["factor"], (label, kind, row, reference_row)
    if group_name == "small":
        negative_zero = parsed["markdown"][0]
        assert negative_zero["command"] == "sleep -0.0", negative_zero
        assert negative_zero["mean"] == "0.0", negative_zero
        subnormal_index = commands.index("sleep 5e-324")
        subnormal = parsed["markdown"][subnormal_index]
        assert subnormal["command"] == "sleep 5e-324", subnormal
        assert subnormal["mean"] == "0.0", subnormal
    if group_name == "medium-large":
        max_index = commands.index("sleep 1.7976931348623157e308")
        max_row = parsed["markdown"][max_index]
        assert max_row["command"] == "sleep 1.7976931348623157e308", max_row
        assert len(max_row["mean"]) > 300, len(max_row["mean"])
        assert max_row["mean"] == expected_display(
            float("1.7976931348623157e308"), expected_unit
        ), max_row["mean"]


SPECIAL_NAME = "café 😀 \"q\",b\\s|t`x=y\t\x01\x1f\x7f"
NEWLINE_NAME = 'café 😀 "q",b\\s|t``x=y\n\r\t\x01\x1f\x7f'
REAL_COMMAND = 'true \'a"b,c\\d|e`f=g\' café 😀'


def export_paths(directory: Path) -> dict[str, Path]:
    return {
        "json": directory / "out.json",
        "csv": directory / "out.csv",
        "markdown": directory / "out.md",
        "asciidoc": directory / "out.adoc",
        "orgmode": directory / "out.org",
    }


def run_export_command(
    binary: Path,
    paths: dict[str, Path],
    *,
    debug_mode: bool,
    name: str | None,
    command: str,
) -> subprocess.CompletedProcess[str]:
    args = [str(binary)]
    if debug_mode:
        args.extend(["--debug-mode", "-r", "1", "--style", "none"])
    else:
        args.extend(["--style", "none", "-r", "1", "-w", "0"])
    if name is not None:
        args.extend(["-n", name])
    args.extend(
        [
            "--export-json",
            str(paths["json"]),
            "--export-csv",
            str(paths["csv"]),
            "--export-markdown",
            str(paths["markdown"]),
            "--export-asciidoc",
            str(paths["asciidoc"]),
            "--export-orgmode",
            str(paths["orgmode"]),
        ]
    )
    args.append(command)
    return subprocess.run(args, text=True, capture_output=True, timeout=30)


def assert_csv_first_field(
    path: Path,
    expected_name: str,
    *,
    parse_with_newline: bool = True,
) -> None:
    if parse_with_newline:
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.reader(handle))
        assert rows[0] == CSV_HEADER, rows[0]
        assert len(rows) == 2, len(rows)
        assert len(rows[1]) == len(CSV_HEADER), len(rows[1])
        assert rows[1][0] == expected_name, (rows[1][0], expected_name)
    expected_field = '"' + expected_name.replace('"', '""') + '"'
    header_bytes = (",".join(CSV_HEADER) + "\n").encode("utf-8")
    expected_prefix = header_bytes + (expected_field + ",s,").encode("utf-8")
    raw = path.read_bytes()
    assert raw.startswith(expected_prefix), (raw[:260], expected_prefix[:260])


def check_special_name_debug(binary: Path) -> None:
    special_name = SPECIAL_NAME
    with tempfile.TemporaryDirectory(prefix="hyperfart-special-") as temp:
        paths = export_paths(Path(temp))
        result = run_export_command(
            binary,
            paths,
            debug_mode=True,
            name=special_name,
            command="sleep 0.1",
        )
        assert result.returncode == 0, (
            "special-name debug",
            result.returncode,
            result.stderr,
        )
        data = json.loads(paths["json"].read_text(encoding="utf-8"))
        assert len(data["results"]) == 1, len(data["results"])
        record = data["results"][0]
        assert record["command"] == "sleep 0.1", record["command"]
        assert record["name"] == special_name, record["name"]
        assert_csv_first_field(paths["csv"], special_name)

        escaped = special_name.replace("|", "\\|")
        expected_md = (
            "| Command | Mean Wall Time [ms] | Change | Factor |\n"
            "|:---|---:|---:|:---|\n"
            f"| `` {escaped} `` | 100.0 |  |  |\n"
        )
        assert paths["markdown"].read_bytes().decode("utf-8") == expected_md
        expected_adoc = (
            '[cols="<,>,>,<"]\n'
            "|===\n"
            "| Command\n"
            "| Mean Wall Time [ms]\n"
            "| Change\n"
            "| Factor\n"
            "\n"
            f"| `{escaped}`\n"
            "| 100.0\n"
            "|\n"
            "|\n"
            "|===\n"
        )
        assert paths["asciidoc"].read_bytes().decode("utf-8") == expected_adoc
        expected_org = (
            "| Command  |  Mean Wall Time [ms] |  Change |  Factor |\n"
            "|--+--+--+--|\n"
            f"| ={escaped}=  |  100.0 |   |   |\n"
        )
        assert paths["orgmode"].read_bytes().decode("utf-8") == expected_org


def check_newline_name_debug(binary: Path) -> None:
    newline_name = NEWLINE_NAME
    with tempfile.TemporaryDirectory(prefix="hyperfart-special-newline-") as temp:
        paths = export_paths(Path(temp))
        result = run_export_command(
            binary,
            paths,
            debug_mode=True,
            name=newline_name,
            command="sleep 0.1",
        )
        assert result.returncode == 0, (
            "newline-name debug",
            result.returncode,
            result.stderr,
        )
        data = json.loads(paths["json"].read_text(encoding="utf-8"))
        assert len(data["results"]) == 1, len(data["results"])
        record = data["results"][0]
        assert record["command"] == "sleep 0.1", record["command"]
        assert record["name"] == newline_name, record["name"]
        assert_csv_first_field(paths["csv"], newline_name)

        escaped = newline_name.replace("|", "\\|")
        markdown_text = paths["markdown"].read_bytes().decode("utf-8")
        assert f"| ``` {escaped} ``` | " in markdown_text, markdown_text
        asciidoc_text = paths["asciidoc"].read_bytes().decode("utf-8")
        assert f"| `{escaped}`\n" in asciidoc_text, asciidoc_text
        orgmode_text = paths["orgmode"].read_bytes().decode("utf-8")
        assert f"| ={escaped}=  |  " in orgmode_text, orgmode_text


def check_real_command(binary: Path) -> None:
    command = REAL_COMMAND
    with tempfile.TemporaryDirectory(prefix="hyperfart-special-real-") as temp:
        paths = export_paths(Path(temp))
        result = run_export_command(
            binary,
            paths,
            debug_mode=False,
            name=None,
            command=command,
        )
        assert result.returncode == 0, (
            "real command",
            result.returncode,
            result.stderr,
        )
        data = json.loads(paths["json"].read_text(encoding="utf-8"))
        assert len(data["results"]) == 1, len(data["results"])
        record = data["results"][0]
        assert record["command"] == command, record["command"]
        assert "name" not in record, record.get("name")
        assert_csv_first_field(paths["csv"], command)

        escaped = command.replace("|", "\\|")
        markdown_lines = paths["markdown"].read_bytes().decode("utf-8").splitlines()
        assert markdown_lines[1] == "|:---|---:|---:|:---|", markdown_lines[1]
        assert markdown_lines[2].startswith(f"| `` {escaped} `` | "), markdown_lines[2]

        asciidoc_lines = paths["asciidoc"].read_bytes().decode("utf-8").splitlines()
        assert asciidoc_lines[:3] == ['[cols="<,>,>,<"]', "|===", "| Command"], asciidoc_lines
        assert asciidoc_lines[3].startswith("| Mean Wall Time [") and asciidoc_lines[3].endswith(
            "]"
        ), asciidoc_lines[3]
        assert asciidoc_lines[4:7] == ["| Change", "| Factor", ""], asciidoc_lines[4:7]
        assert asciidoc_lines[7] == f"| `{escaped}`", asciidoc_lines[7]
        assert asciidoc_lines[-1] == "|===", asciidoc_lines[-1]

        orgmode_lines = paths["orgmode"].read_bytes().decode("utf-8").splitlines()
        assert orgmode_lines[0].startswith("| Command  |  Mean Wall Time [") and orgmode_lines[0].endswith(
            "] |  Change |  Factor |"
        ), orgmode_lines[0]
        assert orgmode_lines[1] == "|--+--+--+--|", orgmode_lines[1]
        assert orgmode_lines[2].startswith(f"| ={escaped}=  |  "), orgmode_lines[2]


def run_special_groups(binary: Path) -> None:
    check_special_name_debug(binary)
    check_newline_name_debug(binary)
    check_real_command(binary)


def main(argv: list[str]) -> int:
    binary = Path(argv[1]).resolve() if len(argv) > 1 else DEFAULT_BINARY.resolve()
    if not binary.exists():
        print(f"FAIL: binary not found: {binary}", file=sys.stderr)
        return 1
    groups = build_groups()
    for group_name, numbers in groups:
        run_group(binary, group_name, numbers)
    value_count = sum(len(numbers) for _, numbers in groups)
    print(
        "ok: export round-trip checks: JSON, CSV, Markdown, AsciiDoc, org-mode; "
        f"{value_count} values across {len(groups)} invocations; explicit edges, "
        f"12-decimal values, notation thresholds, and {RANDOM_COUNT} pseudo-random "
        f"values from seed {RANDOM_SEED}"
    )
    run_special_groups(binary)
    print(
        "ok: export special-character round-trip checks: JSON, CSV, Markdown, "
        "AsciiDoc, org-mode; 3 invocations; special-name debug, newline-name "
        "debug, and real command escaping"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
