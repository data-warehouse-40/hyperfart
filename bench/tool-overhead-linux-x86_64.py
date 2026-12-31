#!/usr/bin/env python3
"""Measure tool-specific peak RSS and direct-mode tool-only CPU on Linux x86_64.

The script compares the hyperfart candidate and a pinned hyperfine 2.0.0
reference binary with two instruments:

1. Python os.posix_spawn plus os.wait4 records external wall time, external CPU
   time, and the inherited-parent peak RSS floor for each tool invocation.  The
   same invocation exports a CSV row with the tool-reported metrics.  For
   direct-mode workloads the script records the tool-reported child CPU totals
   and the unclamped residual between external wait4 CPU and reported child CPU.
2. /usr/bin/time -v measures the tool-process peak RSS separately, starting
   from a lower-resident GNU time parent whose own floor is measured first.

The script uses only the Python 3 standard library and the system /usr/bin/time
utility.  It does not build or modify the candidate or reference binary.

Usage:
  python3 bench/tool-overhead-linux-x86_64.py \
    --output bench/tool-overhead-linux-x86_64.json
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import statistics
import sys
import tempfile
import time
from functools import partial
from pathlib import Path
from bench_common import (
    collect_host_tool_overhead,
    collect_reference_provenance_baseline,
    collect_toolchain_tool_overhead,
    describe_binary_tool_overhead,
    instrument_description_tool_overhead,
    parse_time_report_tool_overhead as parse_time_report,
    record_failure_block_tool_overhead as record_failure,
    require_reference_binary,
    run_bounded_invocation_tool_overhead as run_bounded_invocation,
    run_command,
    run_workload_tool_overhead,
    summarize_metrics_tool_overhead as summarize_metrics,
    utc_now,
    version_record_conditional,
)


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REFERENCE = str(
    REPO_ROOT / "reference/hyperfine-2.0.0/target/release/hyperfine"
)
REFERENCE_SHA256 = "81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf"
REFERENCE_SIZE_BYTES = 1390536
REFERENCE_VERSION = "hyperfine 2.0.0"
REFERENCE_PIN = "c5161524980522320c7d3425e714cc0965a869a5"
REFERENCE_BUILD_COMMAND = "cargo +1.99.1 build --release --locked"
REFERENCE_TOOLCHAIN = (
    "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
)
GNU_TIME_PATH = "/usr/bin/time"
MIN_SPAWNER_FLOOR_RUNS = 5
METRICS_LIST = (
    "time_wall_clock,time_cpu,time_user,time_system,memory_peak_resident"
)

WORKLOADS = [
    {
        "id": "direct_true_r20",
        "mode": "direct",
        "runs": 20,
        "args": ["--warmup", "0", "--runs", "20", "true"],
        "description": (
            "Direct mode, 20 runs of true, no warmup, with explicit metrics "
            "and CSV export."
        ),
    },
    {
        "id": "direct_sleep005_r10",
        "mode": "direct",
        "runs": 10,
        "args": ["--warmup", "0", "--runs", "10", "sleep 0.05"],
        "description": (
            "Direct mode, 10 runs of one positional command argument "
            "'sleep 0.05' with no warmup, so unrecorded warmup child CPU does "
            "not enter the residual."
        ),
    },
    {
        "id": "shell_true_r20",
        "mode": "shell",
        "runs": 20,
        "args": ["-S", "--warmup", "0", "--runs", "20", "true"],
        "description": (
            "Shell mode (-S), 20 runs of true, no warmup, with explicit "
            "metrics and CSV export."
        ),
    },
]

EXTERNAL_METRICS = {
    "wall_seconds": "seconds",
    "user_seconds": "seconds",
    "system_seconds": "seconds",
    "cpu_total_seconds": "seconds",
    "peak_rss_bytes": "bytes",
}

CSV_MEAN_FIELDS = {
    "time_wall_clock_mean": "time_wall_clock_unit",
    "time_cpu_mean": "time_cpu_unit",
    "time_user_mean": "time_user_unit",
    "time_system_mean": "time_system_unit",
    "memory_peak_resident_mean": "memory_peak_resident_unit",
}

DIRECT_RESIDUAL_METRICS = {
    "reported_child_user_seconds_total": "seconds",
    "reported_child_system_seconds_total": "seconds",
    "reported_child_cpu_seconds_total": "seconds",
    "residual_user_seconds": "seconds",
    "residual_system_seconds": "seconds",
    "residual_cpu_seconds": "seconds",
}

TOOL_PROCESS_METRICS = {
    "max_rss_bytes": "bytes",
    "user_seconds": "seconds",
    "system_seconds": "seconds",
    "elapsed_seconds": "seconds",
}

RESIDUAL_LABEL = (
    "Estimate, not tool-only CPU: includes tool CPU, CSV export work in the "
    "measured invocation, process spawn/exec and kernel accounting not "
    "represented in recorded child rusage, and timer granularity."
)

SHELL_NON_SEPARABLE_REASON = (
    "Shell-mode tool-only CPU is not separable here because 50 shell-"
    "calibration launches and calibrated startup subtraction are excluded "
    "from recorded CSV means; no shell-mode tool-only CPU residual is "
    "computed or claimed."
)


version_record = partial(version_record_conditional, run_command)
describe_binary = partial(describe_binary_tool_overhead, run_command, version_record)
collect_host = partial(collect_host_tool_overhead, run_command)
collect_toolchain = partial(collect_toolchain_tool_overhead, version_record)
collect_reference_provenance = partial(
    collect_reference_provenance_baseline,
    run_command_fn=run_command,
    expected_reference_version=REFERENCE_VERSION,
)
instrument_description = partial(
    instrument_description_tool_overhead,
    GNU_TIME_PATH,
    MIN_SPAWNER_FLOOR_RUNS,
    RESIDUAL_LABEL,
    SHELL_NON_SEPARABLE_REASON,
)


def check_platform_and_time() -> dict:
    """Fail clearly when the host or GNU time does not support the instrument."""
    if platform.system() != "Linux" or platform.machine() not in (
        "x86_64",
        "amd64",
    ):
        raise RuntimeError(
            "this measurement script requires Linux x86_64; observed "
            f"{platform.system()} {platform.machine()}"
        )
    time_path = Path(GNU_TIME_PATH)
    if not time_path.is_file() or not os.access(time_path, os.X_OK):
        raise RuntimeError(f"{GNU_TIME_PATH} is missing or not executable")
    version = version_record([GNU_TIME_PATH, "--version"])
    version_text = (version.get("first_line") or "") + " " + (
        version.get("full_output") or ""
    )
    if "GNU Time" not in version_text and "GNU time" not in version_text:
        raise RuntimeError(
            f"{GNU_TIME_PATH} is not GNU time: {version_text.strip()!r}"
        )
    return {
        "path": GNU_TIME_PATH,
        "resolved_path": str(time_path.resolve()),
        "version": version,
        "version_first_line": version.get("first_line"),
    }


def parse_csv_report(csv_path: Path) -> tuple[dict | None, str | None, str | None]:
    if not csv_path.is_file():
        return None, "CSV export file was not created", None
    try:
        with csv_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            rows = list(reader)
            fieldnames = list(reader.fieldnames or [])
        if len(rows) != 1:
            raise ValueError(f"expected 1 CSV data row, found {len(rows)}")
        row = rows[0]
        parsed = {}
        for field, unit_field in CSV_MEAN_FIELDS.items():
            raw = row.get(field)
            if raw is None or raw == "":
                raise ValueError(f"CSV field {field} is missing or empty")
            parsed[field] = float(raw)
            parsed[unit_field] = row.get(unit_field)
        return (
            {
                "csv_columns": fieldnames,
                "time_wall_clock_unit": parsed["time_wall_clock_unit"],
                "time_wall_clock_mean": parsed["time_wall_clock_mean"],
                "time_cpu_unit": parsed["time_cpu_unit"],
                "time_cpu_mean": parsed["time_cpu_mean"],
                "time_user_unit": parsed["time_user_unit"],
                "time_user_mean": parsed["time_user_mean"],
                "time_system_unit": parsed["time_system_unit"],
                "time_system_mean": parsed["time_system_mean"],
                "memory_peak_resident_unit": parsed["memory_peak_resident_unit"],
                "memory_peak_resident_mean": parsed["memory_peak_resident_mean"],
                "raw_row": row,
            },
            None,
            None,
        )
    except (OSError, ValueError, csv.Error) as exc:
        return None, f"CSV parse failed: {exc}", None


def measure_spawner_floor(
    tmpdir: Path,
    environment: dict[str, str],
    timeout_seconds: float,
    deadline: float,
    failures: list[dict],
    abort_state: dict,
) -> dict:
    samples = []
    for index in range(MIN_SPAWNER_FLOOR_RUNS):
        if abort_state["abort"]:
            break
        report_path = tmpdir / f"floor-{index}.time"
        argv = [GNU_TIME_PATH, "-o", str(report_path), "-v", "/bin/true"]
        invocation = run_bounded_invocation(
            argv, timeout_seconds, environment, deadline
        )
        record = {
            "index": index,
            "argv": argv,
            "report_path": str(report_path),
            "external_wait4": invocation,
            "parsed": None,
            "parse_failure": None,
        }
        if invocation["failure"]:
            record_failure(
                failures,
                "spawner.floor",
                "time",
                index,
                invocation["failure_detail"],
                invocation,
            )
            if (
                invocation.get("timed_out")
                or invocation.get("spawn_error")
                or invocation.get("wait_error")
                or invocation.get("deadline_exceeded")
            ):
                abort_state["abort"] = True
                abort_state["reason"] = invocation["failure_detail"]
        if report_path.is_file():
            try:
                record["parsed"] = parse_time_report(
                    report_path.read_text(encoding="utf-8")
                )
                if record["parsed"]["exit_status"] != 0:
                    detail = (
                        "/usr/bin/time /bin/true report exit status "
                        f"{record['parsed']['exit_status']}"
                    )
                    record["parse_failure"] = detail
                    record_failure(failures, "spawner.floor", "time", index, detail)
            except (OSError, ValueError) as exc:
                detail = f"time report parse failed: {exc}"
                record["parse_failure"] = detail
                record_failure(failures, "spawner.floor", "time", index, detail)
        else:
            detail = "time report file was not created"
            record["parse_failure"] = detail
            record_failure(failures, "spawner.floor", "time", index, detail)
        samples.append(record)

    kib_values = [
        sample["parsed"]["max_rss_kib"]
        for sample in samples
        if sample["parsed"] is not None
    ]
    byte_values = [value * 1024 for value in kib_values]
    summary = {
        "n": len(byte_values),
        "mean_kib": statistics.fmean(kib_values) if kib_values else None,
        "min_kib": min(kib_values) if kib_values else None,
        "median_kib": statistics.median(kib_values) if kib_values else None,
        "max_kib": max(kib_values) if kib_values else None,
        "mean_bytes": statistics.fmean(byte_values) if byte_values else None,
        "min_bytes": min(byte_values) if byte_values else None,
        "median_bytes": statistics.median(byte_values) if byte_values else None,
        "max_bytes": max(byte_values) if byte_values else None,
    }
    return {
        "path": GNU_TIME_PATH,
        "floor_runs_requested": MIN_SPAWNER_FLOOR_RUNS,
        "description": (
            "Each run executes /usr/bin/time -o <temp-report> -v /bin/true "
            "and records Maximum resident set size (kbytes)."
        ),
        "samples": samples,
        "summary": summary,
        "interpretation": (
            "The /usr/bin/time spawner's inherited-parent floor is the "
            "measured maximum resident set size of /bin/true under this "
            "spawner. Tool-process peak RSS values near this floor are not "
            "resolvable."
        ),
    }


def make_direct_residual(
    external: dict, reported_csv: dict, runs: int
) -> dict:
    reported_user_total = runs * reported_csv["time_user_mean"]
    reported_system_total = runs * reported_csv["time_system_mean"]
    reported_cpu_total = runs * reported_csv["time_cpu_mean"]
    return {
        "tool_only_cpu_separable": True,
        "recorded_runs": runs,
        "external_user_seconds": external["user_seconds"],
        "external_system_seconds": external["system_seconds"],
        "external_cpu_seconds": external["cpu_total_seconds"],
        "reported_child_user_seconds_mean": reported_csv["time_user_mean"],
        "reported_child_system_seconds_mean": reported_csv["time_system_mean"],
        "reported_child_cpu_seconds_mean": reported_csv["time_cpu_mean"],
        "reported_child_user_seconds_total": reported_user_total,
        "reported_child_system_seconds_total": reported_system_total,
        "reported_child_cpu_seconds_total": reported_cpu_total,
        "residual_user_seconds": external["user_seconds"] - reported_user_total,
        "residual_system_seconds": (
            external["system_seconds"] - reported_system_total
        ),
        "residual_cpu_seconds": external["cpu_total_seconds"] - reported_cpu_total,
        "label": RESIDUAL_LABEL,
        "negative_residuals_clamped": False,
    }


def make_shell_residual_record(external: dict, reported_csv: dict) -> dict:
    return {
        "tool_only_cpu_separable": False,
        "reason": SHELL_NON_SEPARABLE_REASON,
        "external_user_seconds": external["user_seconds"],
        "external_system_seconds": external["system_seconds"],
        "external_cpu_seconds": external["cpu_total_seconds"],
        "reported_adjusted_time_user_mean": reported_csv["time_user_mean"],
        "reported_adjusted_time_system_mean": reported_csv["time_system_mean"],
        "reported_adjusted_time_cpu_mean": reported_csv["time_cpu_mean"],
        "residuals": None,
    }


run_workload = partial(
    run_workload_tool_overhead,
    make_direct_residual,
    make_shell_residual_record,
    parse_csv_report,
    parse_time_report,
    record_failure,
    run_bounded_invocation,
    summarize_metrics,
    EXTERNAL_METRICS,
    TOOL_PROCESS_METRICS,
    DIRECT_RESIDUAL_METRICS,
    GNU_TIME_PATH,
    RESIDUAL_LABEL,
    SHELL_NON_SEPARABLE_REASON,
)
run_workload.__doc__ = None


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Measure Linux x86_64 tool-specific peak RSS and direct-mode "
            "tool-only CPU for hyperfart and a pinned hyperfine 2.0.0 "
            "reference binary."
        )
    )
    parser.add_argument(
        "--candidate",
        default="./bin/hyperfart",
        help="Candidate binary path (default: ./bin/hyperfart).",
    )
    parser.add_argument(
        "--reference",
        default=DEFAULT_REFERENCE,
        help=(
            "Reference binary path (default: "
            f"{DEFAULT_REFERENCE})."
        ),
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Evidence JSON output path.",
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=10,
        help="Sample pairs per workload and tool (default: 10).",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=30.0,
        help="Per-invocation timeout in seconds (default: 30).",
    )
    parser.add_argument(
        "--max-total-seconds",
        type=float,
        default=300.0,
        help="Global measurement time budget in seconds (default: 300).",
    )
    parser.add_argument(
        "--reference-pin",
        default=REFERENCE_PIN,
        help="Pinned reference source commit recorded in the evidence.",
    )
    parser.add_argument(
        "--reference-build-command",
        default=REFERENCE_BUILD_COMMAND,
        help="Reference build command recorded in the evidence.",
    )
    parser.add_argument(
        "--reference-toolchain",
        default=REFERENCE_TOOLCHAIN,
        help="Reference Rust toolchain recorded in the evidence.",
    )
    parser.add_argument(
        "--expected-reference-sha256",
        default=REFERENCE_SHA256,
        help="Expected reference binary sha256.",
    )
    parser.add_argument(
        "--expected-reference-size",
        type=int,
        default=REFERENCE_SIZE_BYTES,
        help="Expected reference binary size in bytes.",
    )
    args = parser.parse_args(argv)
    if args.samples < 1:
        parser.error("--samples must be at least 1")
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive")
    if args.max_total_seconds <= 0:
        parser.error("--max-total-seconds must be positive")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    require_reference_binary(
        args.reference,
        "tool-overhead",
        REFERENCE_VERSION,
        REFERENCE_SIZE_BYTES,
        REFERENCE_SHA256,
        REFERENCE_PIN,
    )
    try:
        time_support = check_platform_and_time()
    except RuntimeError as exc:
        sys.stderr.write(f"tool-overhead: {exc}\n")
        return 2

    start_utc = utc_now()
    start_monotonic = time.monotonic()
    failures: list[dict] = []
    candidate_path = Path(args.candidate)
    reference_path = Path(args.reference)
    evidence = {
        "schema": 1,
        "kind": "hyperfart-linux-x86_64-tool-overhead",
        "run": {
            "start_utc": start_utc,
            "end_utc": None,
            "duration_seconds": None,
            "script": "bench/tool-overhead-linux-x86_64.py",
            "argv": [sys.executable, *sys.argv],
            "parameters": {
                "candidate": args.candidate,
                "reference": args.reference,
                "output": args.output,
                "samples": args.samples,
                "timeout_seconds": args.timeout_seconds,
                "max_total_seconds": args.max_total_seconds,
                "metrics_list": METRICS_LIST,
                "warmup": 0,
                "reference_pin": args.reference_pin,
                "reference_build_command": args.reference_build_command,
                "reference_toolchain": args.reference_toolchain,
                "expected_reference_sha256": args.expected_reference_sha256,
                "expected_reference_size": args.expected_reference_size,
            },
        },
        "host": collect_host(),
        "toolchain": collect_toolchain(),
        "gnu_time": time_support,
        "instrument": instrument_description(args),
        "spawner_floor": None,
        "binaries": {},
        "reference_provenance": {},
        "workloads": [],
        "failures": failures,
        "aborted": False,
        "abort_reason": None,
        "temporary_directory": None,
        "temporary_directory_removed": None,
        "exit_status": None,
    }

    workload_results: list[dict] = []

    with tempfile.TemporaryDirectory(prefix="hyperfart-tool-overhead-") as tmp:
        tmpdir = Path(tmp)
        tmpdir_path = str(tmpdir)
        evidence["temporary_directory"] = tmpdir_path
        environment = dict(os.environ)
        deadline = start_monotonic + args.max_total_seconds
        abort_state = {"abort": False, "reason": None}
        preflight_failed = False

        for label, path in (
            ("candidate", candidate_path),
            ("reference", reference_path),
        ):
            if not path.is_file() or not os.access(path, os.X_OK):
                detail = f"{label} binary not found or not executable: {path}"
                record_failure(failures, "preflight", label, None, detail)
                preflight_failed = True

        binaries = {}
        for label, path, command_name in (
            ("candidate", candidate_path, "candidate --version"),
            ("reference", reference_path, "reference --version"),
        ):
            if path.is_file() and os.access(path, os.X_OK):
                binaries[label] = describe_binary(path, command_name)
        evidence["binaries"] = binaries

        if "reference" in binaries:
            provenance = collect_reference_provenance(
                args, binaries["reference"]
            )
            evidence["reference_provenance"] = provenance
            checks = [
                (
                    provenance["size_matches_expected"],
                    "reference size "
                    f"{binaries['reference']['size_bytes']} does not match "
                    f"expected {args.expected_reference_size}",
                ),
                (
                    provenance["sha256_matches_expected"],
                    "reference sha256 "
                    f"{binaries['reference']['sha256']} does not match "
                    f"expected {args.expected_reference_sha256}",
                ),
                (
                    provenance["version_matches_expected"],
                    "reference version "
                    f"{binaries['reference']['version_output']!r} does not "
                    f"match expected {REFERENCE_VERSION!r}",
                ),
                (
                    provenance["source_commit_matches_pin"] is True,
                    "reference source commit "
                    f"{provenance['source_commit']!r} does not match pin "
                    f"{args.reference_pin!r}",
                ),
                (
                    binaries["reference"]["stripped_state"] == "stripped",
                    "reference binary stripped state is "
                    f"{binaries['reference']['stripped_state']!r}, expected "
                    "'stripped'",
                ),
            ]
            for passed, detail in checks:
                if not passed:
                    record_failure(
                        failures, "reference.provenance", "reference", None, detail
                    )
                    preflight_failed = True

        if not preflight_failed:
            floor = measure_spawner_floor(
                tmpdir,
                environment,
                args.timeout_seconds,
                deadline,
                failures,
                abort_state,
            )
            evidence["spawner_floor"] = floor
            if floor["summary"]["n"] < MIN_SPAWNER_FLOOR_RUNS:
                detail = (
                    "spawner floor has "
                    f"{floor['summary']['n']} measured runs, expected at "
                    f"least {MIN_SPAWNER_FLOOR_RUNS}"
                )
                record_failure(failures, "spawner.floor", "time", None, detail)
                abort_state["abort"] = True
                abort_state["reason"] = detail

        if preflight_failed:
            evidence["aborted"] = True
            evidence["abort_reason"] = "preflight or provenance verification failed"
        elif not abort_state["abort"]:
            tools = {
                "candidate": Path(binaries["candidate"]["resolved_path"]),
                "reference": Path(binaries["reference"]["resolved_path"]),
            }
            for workload in WORKLOADS:
                if abort_state["abort"]:
                    break
                workload_results.append(
                    run_workload(
                        workload,
                        tools,
                        args,
                        environment,
                        tmpdir,
                        deadline,
                        failures,
                        abort_state,
                    )
                )
            if abort_state["abort"]:
                evidence["aborted"] = True
                evidence["abort_reason"] = abort_state["reason"]
        else:
            evidence["aborted"] = True
            evidence["abort_reason"] = abort_state["reason"]

        evidence["workloads"] = workload_results

    evidence["temporary_directory_removed"] = not Path(tmpdir_path).exists()
    evidence["run"]["end_utc"] = utc_now()
    evidence["run"]["duration_seconds"] = time.monotonic() - start_monotonic
    evidence["exit_status"] = 1 if failures else 0

    output_path = Path(args.output)
    if output_path.parent and str(output_path.parent):
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    if failures:
        sys.stderr.write(
            f"tool-overhead: {len(failures)} failure(s); evidence written to "
            f"{output_path}\n"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
