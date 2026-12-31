#!/usr/bin/env python3
"""Verify the external hyperfart skill matches the built binaries and schemas."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BINARY_NAMES = ("hyperfart", "hyperfart-plot", "hyperfart-mcp")
CONTRACT_MARKER = "<!-- hyperfart-drift-contract -->"
COMMANDS_MARKER = "<!-- hyperfart-drift-commands -->"
EXPECTED_EXPORT_SCHEMA_VERSION = 2
EXPECTED_PLOT_SUMMARY_SCHEMA = "hyperfart-plot-summary/v1"
EXPECTED_BYTE_PIN_SCOPE = "recorded-toolchain-only"
EXPECTED_COMMANDS = (
    './bin/hyperfart --style none --warmup 1 --runs 5 --export-json "$tmp/export.json" true',
    './bin/hyperfart --style none --warmup 1 --runs 5 --export-json "$tmp/compare.json" true',
    './bin/hyperfart-plot --summary-json "$tmp/summary.json" "$tmp/export.json"',
    './bin/hyperfart-plot --summary-json "$tmp/comparison.json" --comparison "$tmp/export.json" "$tmp/compare.json"',
)
SKIP_MARKER = (
    "skip: hyperfart skill drift check "
    "(set HYPERFART_SKILL_PATH or pass --skill; external skill checkout not available)"
)
TIME_METRICS = ("time_wall_clock", "time_cpu", "time_user", "time_system")
COUNTER_METRICS = (
    "cpu_cycles", "instructions", "cache_references", "cache_misses", "branch_misses",
)
BASE_MEASUREMENT_KEYS = TIME_METRICS + ("memory_peak_resident", "exit_code")
MEASUREMENT_KEYS = frozenset(BASE_MEASUREMENT_KEYS + COUNTER_METRICS)
MEASUREMENT_REQUIRED_KEYS = frozenset(BASE_MEASUREMENT_KEYS)
RESULT_KEYS = frozenset(
    ("command", "name", "measurements", "parameters", "environment", "summary")
)
RESULT_REQUIRED_KEYS = frozenset(("command", "measurements", "summary"))
SUMMARY_KEYS = frozenset(TIME_METRICS + ("memory_peak_resident",) + COUNTER_METRICS)
SUMMARY_COUNTER_KEYS = frozenset(("count", "mean", "stddev", "median", "min", "max"))
SUMMARY_TIME_KEYS = frozenset(
    ("unit", "count", "mean", "stddev", "median", "min", "max")
)
CONTRACT_KEYS = frozenset(
    ("export_schema_version", "plot_summary_schema", "byte_pins", "binaries")
)
BYTE_PINS_KEYS = frozenset(("toolchain", "scope"))
BINARY_PIN_KEYS = frozenset(("version", "size", "sha256"))
VALUE_UNIT_KEYS = frozenset(("value", "unit"))
COUNTER_VALUE_KEYS = frozenset(("value",))
EXPORT_DOCUMENT_KEYS = frozenset(
    ("schema_version", "metadata", "primary_metric", "results")
)
EXPORT_METADATA_KEYS = frozenset(("hyperfart_version", "start_time", "platform"))
EXPORT_PLATFORM_KEYS = frozenset(("os", "architecture"))
PLOT_FILE_KEYS = frozenset(
    (
        "path",
        "schema_version",
        "version_provider",
        "version",
        "metric",
        "metric_label",
        "commands",
    )
)
PLOT_COMMAND_KEYS = frozenset(
    (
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
    )
)
PLOT_PERCENTILE_KEYS = frozenset(("p05", "p25", "p75", "p95", "iqr"))
PLOT_SUMMARY_KEYS = frozenset(("schema", "tool", "tool_version", "files"))
PLOT_SUMMARY_COMPARISON_KEYS = PLOT_SUMMARY_KEYS | frozenset(("comparison",))
PLOT_COMPARISON_KEYS = frozenset(("metric", "metric_label", "commands", "files"))
PLOT_COMPARISON_FILE_KEYS = frozenset(("path", "label", "means"))
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


class DriftError(Exception):
    """A mismatch between the skill contract and the built artifacts."""


def require(condition, message):
    if not condition:
        raise DriftError(message)


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def require_dict(value, context):
    require(isinstance(value, dict), "%s: expected object" % context)
    return value


def require_keys(value, required, allowed, context):
    require_dict(value, context)
    missing = sorted(required - set(value))
    extra = sorted(set(value) - allowed)
    require(not missing, "%s: missing key(s) %s" % (context, missing))
    require(not extra, "%s: unexpected key(s) %s" % (context, extra))


def require_exact_keys(value, keys, context):
    require_keys(value, keys, keys, context)
    return value


def require_field(entry, field, expected, context):
    actual = entry[field]
    require(
        actual == expected,
        "%s.%s: expected %r, got %r" % (context, field, expected, actual),
    )
    return actual


def require_int_field(entry, field, expected, context):
    value = entry[field]
    require(
        is_int(value) and value == expected,
        "%s.%s: expected %d, got %r" % (context, field, expected, value),
    )
    return value


def require_int(value, context, minimum=None):
    require(is_int(value), "%s: expected integer, got %r" % (context, value))
    if minimum is not None:
        require(
            value >= minimum,
            "%s: expected integer >= %d, got %d" % (context, minimum, value),
        )
    return value


def require_finite(value, context):
    require(
        is_finite_number(value),
        "%s: expected finite number, got %r" % (context, value),
    )
    return value


def require_string(value, context, nonempty=True):
    require(isinstance(value, str), "%s: expected string, got %r" % (context, value))
    if nonempty:
        require(value != "", "%s: expected non-empty string" % context)
    return value


def parse_skill_argument(argv):
    skill = None
    index = 1
    while index < len(argv):
        argument = argv[index]
        if argument == "--skill":
            require(index + 1 < len(argv), "--skill requires a path")
            skill = argv[index + 1]
            index += 2
            continue
        if argument.startswith("--skill="):
            skill = argument.split("=", 1)[1]
            index += 1
            continue
        raise DriftError("unexpected argument: %s" % argument)
    return skill


def extract_marked_block(text, marker, expected_fence, label):
    lines = text.splitlines()
    matches = [index for index, line in enumerate(lines) if line.strip() == marker]
    require(
        len(matches) == 1,
        "%s: expected exactly one %s marker, found %d"
        % (label, marker, len(matches)),
    )
    start = matches[0] + 1
    require(
        start < len(lines) and lines[start].strip() == expected_fence,
        "%s: %s must be immediately followed by a fenced %s block"
        % (label, marker, expected_fence.strip("`")),
    )
    body = []
    end = start + 1
    while end < len(lines) and lines[end].strip() != "```":
        body.append(lines[end])
        end += 1
    require(
        end < len(lines),
        "%s: unclosed fenced block after %s" % (label, marker),
    )
    return "\n".join(body)


def validate_contract_block(block, label):
    context = "%s contract" % label
    try:
        contract = json.loads(block)
    except ValueError as error:
        raise DriftError("%s: invalid JSON: %s" % (context, error))
    require_exact_keys(contract, CONTRACT_KEYS, context)
    require_int_field(
        contract, "export_schema_version", EXPECTED_EXPORT_SCHEMA_VERSION, context
    )
    require_field(contract, "plot_summary_schema", EXPECTED_PLOT_SUMMARY_SCHEMA, context)
    byte_pins = require_exact_keys(
        contract["byte_pins"], BYTE_PINS_KEYS, context + ".byte_pins"
    )
    require_string(byte_pins["toolchain"], context + ".byte_pins.toolchain")
    require_field(byte_pins, "scope", EXPECTED_BYTE_PIN_SCOPE, context + ".byte_pins")
    binaries = require_dict(contract["binaries"], context + ".binaries")
    require(
        set(binaries) == set(BINARY_NAMES),
        "%s.binaries: expected keys %s, got %s"
        % (context, list(BINARY_NAMES), sorted(binaries)),
    )
    for name in BINARY_NAMES:
        entry_context = "%s.binaries.%s" % (context, name)
        entry = require_exact_keys(binaries[name], BINARY_PIN_KEYS, entry_context)
        require_string(entry["version"], entry_context + ".version")
        require_int(entry["size"], entry_context + ".size", minimum=1)
        require_string(entry["sha256"], entry_context + ".sha256")
        require(
            re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]) is not None,
            "%s.sha256: expected lowercase 64-hex digest, got %r"
            % (entry_context, entry["sha256"]),
        )
    return contract


def detect_toolchain():
    fc = os.environ.get("FC", "gfortran")
    env = dict(os.environ)
    env["LC_ALL"] = "C"
    try:
        result = subprocess.run(
            [fc, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            env=env,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    for line in result.stdout.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped
    return None


def check_binary_pin(name, expected, check_bytes):
    path = ROOT / "bin" / name
    context = "contract.binaries.%s" % name
    require(path.is_file(), "%s: binary missing: %s" % (context, path))
    try:
        data = path.read_bytes()
    except OSError as error:
        raise DriftError("%s: could not read %s: %s" % (context, path, error))
    actual_size = len(data)
    actual_sha256 = hashlib.sha256(data).hexdigest()
    try:
        result = subprocess.run(
            [str(path), "--version"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise DriftError(
            "%s.version: could not run %s --version: %s" % (context, path, error)
        )
    require(
        result.returncode == 0,
        "%s.version: %s --version exited %d (stderr %r)"
        % (context, path, result.returncode, result.stderr),
    )
    actual_version = result.stdout.strip()
    expected_size = expected["size"]
    expected_sha256 = expected["sha256"]
    expected_version = expected["version"]
    require(
        actual_version == expected_version,
        "%s.version mismatch: expected %r, actual %r"
        % (context, expected_version, actual_version),
    )
    if not check_bytes:
        return
    require(
        actual_size == expected_size,
        "%s.size mismatch: expected %d, actual %d"
        % (context, expected_size, actual_size),
    )
    require(
        actual_sha256 == expected_sha256,
        "%s.sha256 mismatch: expected %s, actual %s"
        % (context, expected_sha256, actual_sha256),
    )


def validate_commands_block(block, label):
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    require(
        len(lines) == len(EXPECTED_COMMANDS),
        "%s commands: expected %d non-empty command lines, found %d"
        % (label, len(EXPECTED_COMMANDS), len(lines)),
    )
    for index, (expected, actual) in enumerate(zip(EXPECTED_COMMANDS, lines), 1):
        require(
            actual == expected,
            "%s commands[%d] mismatch: expected %r, actual %r"
            % (label, index, expected, actual),
        )
    return list(lines)


def stderr_is_documented_warnings(stderr):
    """Accept empty stderr or only the documented warning blocks on stderr."""
    if stderr == "":
        return True
    lines = [ANSI_RE.sub("", line) for line in stderr.splitlines()]
    index = 0
    while index < len(lines):
        if lines[index] != " ":
            return False
        index += 1
        start = index
        while index < len(lines) and lines[index].startswith("  Warning: "):
            index += 1
        if index == start:
            return False
    return True


def run_commands(commands, tmpdir, label):
    env = dict(os.environ)
    env["tmp"] = str(tmpdir)
    for index, command in enumerate(commands, 1):
        try:
            result = subprocess.run(
                ["sh", "-c", command],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise DriftError(
                "%s command %d failed to run: %s" % (label, index, error)
            )
        require(
            result.returncode == 0,
            "%s command %d exited %d: %s\nstderr: %s"
            % (label, index, result.returncode, command, result.stderr.strip()),
        )
        require(
            stderr_is_documented_warnings(result.stderr),
            "%s command %d wrote unexpected stderr: %r"
            % (label, index, result.stderr),
        )


def validate_measurement(measurement, context):
    require_keys(
        measurement,
        MEASUREMENT_REQUIRED_KEYS,
        MEASUREMENT_KEYS,
        context,
    )
    for key in TIME_METRICS:
        value_context = "%s.%s" % (context, key)
        entry = require_exact_keys(measurement[key], VALUE_UNIT_KEYS, value_context)
        value = require_finite(entry["value"], value_context + ".value")
        require(value >= 0, "%s.value: expected non-negative" % value_context)
        require_field(entry, "unit", "second", value_context)
    memory_context = context + ".memory_peak_resident"
    memory = require_exact_keys(
        measurement["memory_peak_resident"], VALUE_UNIT_KEYS, memory_context
    )
    memory_value = require_finite(memory["value"], memory_context + ".value")
    require(memory_value >= 0, "%s.value: expected non-negative" % memory_context)
    require_field(memory, "unit", "byte", memory_context)
    for key in COUNTER_METRICS:
        if key not in measurement:
            continue
        counter_context = "%s.%s" % (context, key)
        counter = require_exact_keys(
            measurement[key], COUNTER_VALUE_KEYS, counter_context
        )
        require_int(counter["value"], counter_context + ".value", minimum=0)
    require_int(measurement["exit_code"], context + ".exit_code", minimum=0)
    require(
        measurement["exit_code"] == 0,
        "%s.exit_code: expected 0 for 'true', got %d"
        % (context, measurement["exit_code"]),
    )


def validate_summary(summary, context):
    require_dict(summary, context)
    extra = sorted(set(summary) - SUMMARY_KEYS)
    require(not extra, "%s: unexpected key(s) %s" % (context, extra))
    require(
        "time_wall_clock" in summary,
        "%s: missing key 'time_wall_clock'" % context,
    )
    for key, entry in summary.items():
        entry_context = "%s.%s" % (context, key)
        if key in COUNTER_METRICS:
            require_exact_keys(entry, SUMMARY_COUNTER_KEYS, entry_context)
            expected_unit = None
        else:
            require_exact_keys(entry, SUMMARY_TIME_KEYS, entry_context)
            expected_unit = "byte" if key == "memory_peak_resident" else "second"
        if expected_unit is not None:
            require_field(entry, "unit", expected_unit, entry_context)
        require_int(entry["count"], entry_context + ".count", minimum=1)
        require(
            entry["count"] == 5,
            "%s.count: expected 5, got %d" % (entry_context, entry["count"]),
        )
        require(
            entry["stddev"] is not None,
            "%s.stddev: expected non-null for 5 recorded runs" % entry_context,
        )
        for field in ("mean", "stddev", "median", "min", "max"):
            require_finite(entry[field], "%s.%s" % (entry_context, field))


def validate_export_document(document, label):
    context = label
    require_exact_keys(document, EXPORT_DOCUMENT_KEYS, context)
    require_int_field(
        document, "schema_version", EXPECTED_EXPORT_SCHEMA_VERSION, context
    )
    metadata = require_exact_keys(
        document["metadata"], EXPORT_METADATA_KEYS, context + ".metadata"
    )
    require_field(metadata, "hyperfart_version", "0.1.0", context + ".metadata")
    require_string(metadata["start_time"], context + ".metadata.start_time")
    platform = require_exact_keys(
        metadata["platform"], EXPORT_PLATFORM_KEYS, context + ".metadata.platform"
    )
    require_string(platform["os"], context + ".metadata.platform.os")
    require_string(
        platform["architecture"], context + ".metadata.platform.architecture"
    )
    require_field(document, "primary_metric", "time_wall_clock", context)
    results = document["results"]
    require(
        isinstance(results, list) and len(results) == 1,
        "%s.results: expected array of length 1, got %r"
        % (context, type(results).__name__),
    )
    result_context = context + ".results[0]"
    result = require_dict(results[0], result_context)
    require_keys(result, RESULT_REQUIRED_KEYS, RESULT_KEYS, result_context)
    require_field(result, "command", "true", result_context)
    if "name" in result:
        require_string(result["name"], result_context + ".name", nonempty=False)
    if "parameters" in result:
        parameters = require_dict(result["parameters"], result_context + ".parameters")
        for name, value in parameters.items():
            parameter_context = "%s.parameters.%s" % (result_context, name)
            parameter = require_exact_keys(
                value, COUNTER_VALUE_KEYS, parameter_context
            )
            require_string(parameter["value"], parameter_context + ".value", nonempty=False)
    if "environment" in result:
        environment = require_dict(
            result["environment"], result_context + ".environment"
        )
        for name, value in environment.items():
            require_string(
                value, "%s.environment.%s" % (result_context, name), nonempty=False
            )
    measurements = result["measurements"]
    require(
        isinstance(measurements, list) and len(measurements) == 5,
        "%s.measurements: expected array of length 5, got %r"
        % (
            result_context,
            len(measurements) if isinstance(measurements, list) else type(measurements).__name__,
        ),
    )
    for index, measurement in enumerate(measurements):
        validate_measurement(measurement, "%s.measurements[%d]" % (result_context, index))
    validate_summary(result["summary"], result_context + ".summary")


def validate_plot_file(file_entry, expected_path, label):
    context = "%s.files[%s]" % (label, expected_path)
    require_exact_keys(file_entry, PLOT_FILE_KEYS, context)
    require_field(file_entry, "path", expected_path, context)
    require_int_field(
        file_entry, "schema_version", EXPECTED_EXPORT_SCHEMA_VERSION, context
    )
    require_field(file_entry, "version_provider", "hyperfart", context)
    require_field(file_entry, "version", "0.1.0", context)
    require_field(file_entry, "metric", "time_wall_clock", context)
    require_string(file_entry["metric_label"], context + ".metric_label")
    commands = file_entry["commands"]
    require(
        isinstance(commands, list) and len(commands) == 1,
        "%s.commands: expected array of length 1" % context,
    )
    command_context = context + ".commands[0]"
    command = require_exact_keys(commands[0], PLOT_COMMAND_KEYS, command_context)
    require_int(command["index"], command_context + ".index")
    require(
        command["index"] == 1,
        "%s.index: expected 1, got %d" % (command_context, command["index"]),
    )
    require_field(command, "display_name", "true", command_context)
    require_int(command["count"], command_context + ".count", minimum=1)
    require(
        command["count"] == 5,
        "%s.count: expected 5, got %d" % (command_context, command["count"]),
    )
    for field in ("mean", "stddev", "median", "min", "max"):
        require_finite(command[field], "%s.%s" % (command_context, field))
    require_finite(command["ci95_lower"], command_context + ".ci95_lower")
    require_finite(command["ci95_upper"], command_context + ".ci95_upper")
    require_int(command["outliers"], command_context + ".outliers", minimum=0)
    percentiles = require_exact_keys(
        command["percentiles"], PLOT_PERCENTILE_KEYS, command_context + ".percentiles"
    )
    for field in PLOT_PERCENTILE_KEYS:
        require_finite(
            percentiles[field], "%s.percentiles.%s" % (command_context, field)
        )
    require(
        command["welch"] is None,
        "%s.welch: expected null for command 1, got %r"
        % (command_context, command["welch"]),
    )
    require(
        command["cohens_d"] is None,
        "%s.cohens_d: expected null for command 1, got %r"
        % (command_context, command["cohens_d"]),
    )


def validate_plot_summary(document, label, expected_paths, expect_comparison):
    context = label
    top_keys = PLOT_SUMMARY_COMPARISON_KEYS if expect_comparison else PLOT_SUMMARY_KEYS
    require_exact_keys(document, top_keys, context)
    require_field(document, "schema", EXPECTED_PLOT_SUMMARY_SCHEMA, context)
    require_field(document, "tool", "hyperfart-plot", context)
    require_field(document, "tool_version", "0.1.0", context)
    files = document["files"]
    require(
        isinstance(files, list) and len(files) == len(expected_paths),
        "%s.files: expected array of length %d, got %r"
        % (
            context,
            len(expected_paths),
            len(files) if isinstance(files, list) else type(files).__name__,
        ),
    )
    for file_entry, expected_path in zip(files, expected_paths):
        validate_plot_file(file_entry, expected_path, label)
    if not expect_comparison:
        return
    comparison = require_exact_keys(
        document["comparison"], PLOT_COMPARISON_KEYS, context + ".comparison"
    )
    require_field(comparison, "metric", "time_wall_clock", context + ".comparison")
    require_string(comparison["metric_label"], context + ".comparison.metric_label")
    require_field(comparison, "commands", ["true"], context + ".comparison")
    comparison_files = comparison["files"]
    require(
        isinstance(comparison_files, list)
        and len(comparison_files) == len(expected_paths),
        "%s.comparison.files: expected array of length %d"
        % (context, len(expected_paths)),
    )
    for index, (entry, expected_path) in enumerate(
        zip(comparison_files, expected_paths)
    ):
        entry_context = "%s.comparison.files[%d]" % (context, index)
        entry_dict = require_exact_keys(
            entry, PLOT_COMPARISON_FILE_KEYS, entry_context
        )
        require_field(entry_dict, "path", expected_path, entry_context)
        require_field(entry_dict, "label", expected_path, entry_context)
        means = entry_dict["means"]
        require(
            isinstance(means, list) and len(means) == 1,
            "%s.means: expected array of length 1" % entry_context,
        )
        require_finite(means[0], entry_context + ".means[0]")


def load_json(path, label):
    require(path.is_file(), "%s: output file missing: %s" % (label, path))
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise DriftError("%s: could not read %s: %s" % (label, path, error))
    try:
        return json.loads(text)
    except ValueError as error:
        raise DriftError("%s: invalid JSON in %s: %s" % (label, path, error))


def resolve_skill_path(cli_value):
    if cli_value is not None:
        return cli_value
    environment_value = os.environ.get("HYPERFART_SKILL_PATH")
    if environment_value:
        return environment_value
    return None


def run_drift_check(skill_path):
    path = Path(skill_path)
    require(
        path.is_file(),
        "skill path is missing or not a file: %s" % skill_path,
    )
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise DriftError("could not read skill %s: %s" % (skill_path, error))
    label = str(skill_path)
    contract_block = extract_marked_block(
        text, CONTRACT_MARKER, "```json", label
    )
    commands_block = extract_marked_block(
        text, COMMANDS_MARKER, "```sh", label
    )
    contract = validate_contract_block(contract_block, label)
    recorded_toolchain = contract["byte_pins"]["toolchain"]
    detected_toolchain = detect_toolchain()
    byte_pins_match = detected_toolchain == recorded_toolchain
    for name in BINARY_NAMES:
        check_binary_pin(name, contract["binaries"][name], byte_pins_match)
    commands = validate_commands_block(commands_block, label)
    if byte_pins_match:
        print("ok: skill contract pins match built binaries")
    else:
        print(
            "ok: skill contract schema and version pins match built binaries "
            "(byte pins scoped to recorded toolchain '%s'; detected '%s')"
            % (
                recorded_toolchain,
                detected_toolchain
                if detected_toolchain is not None
                else "unavailable",
            )
        )

    tmpdir = Path(tempfile.mkdtemp(prefix="hyperfart-skill-"))
    try:
        run_commands(commands, tmpdir, label)
        export_path = tmpdir / "export.json"
        compare_path = tmpdir / "compare.json"
        summary_path = tmpdir / "summary.json"
        comparison_path = tmpdir / "comparison.json"
        export_doc = load_json(export_path, "export.json")
        compare_doc = load_json(compare_path, "compare.json")
        validate_export_document(export_doc, "export.json")
        validate_export_document(compare_doc, "compare.json")
        print("ok: schema-2 export artifacts validated")
        summary_doc = load_json(summary_path, "summary.json")
        validate_plot_summary(
            summary_doc,
            "summary.json",
            [str(export_path)],
            expect_comparison=False,
        )
        comparison_doc = load_json(comparison_path, "comparison.json")
        validate_plot_summary(
            comparison_doc,
            "comparison.json",
            [str(export_path), str(compare_path)],
            expect_comparison=True,
        )
        print("ok: hyperfart-plot-summary/v1 and comparison schemas validated")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    print("passed: hyperfart skill drift check")


def main(argv):
    try:
        cli_skill = parse_skill_argument(argv)
        skill_path = resolve_skill_path(cli_skill)
        if skill_path is None:
            print(SKIP_MARKER)
            return 0
        run_drift_check(skill_path)
    except DriftError as error:
        print("FAIL: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
