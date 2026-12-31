#!/usr/bin/env python3
"""Record a bounded direct 0.002 s sleep experiment for finding F25.

The script runs the exact F25 direct 0.002 s workload through the hyperfart
candidate and a pinned hyperfine 2.0.0 reference binary.  It measures fresh
end-to-end and sleep-only true values with `bench/accuracy_helpers.c`, then runs
60 independent tool invocations per tool with 10 internal runs each, alternating
tool order by invocation index.  It records external wall time with
`time.monotonic_ns()` immediately before `os.posix_spawn` and immediately after
`os.wait4`, with stdout and stderr redirected to `/dev/null`, `setsid=True`, a
fresh JSON export path per invocation, a per-invocation timeout with `SIGKILL`
to the process group, and a global deadline.

The script uses only the Python 3 standard library plus the allowlisted local
`bench_common` module.  It evaluates the predeclared F25 closure rule without
post-hoc changes and asserts structural validity rather than a performance
threshold.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import shlex
import shutil
import signal
import statistics
import sys
import tempfile
import threading
import time
from functools import partial
from pathlib import Path

from bench_common import (
    build_effective_environment,
    collect_host_accuracy,
    collect_locale_record_accuracy,
    describe_binary_accuracy,
    order_for_index,
    order_name,
    read_loadavg,
    require_reference_binary,
    run_command_with_environment as run_command,
    sha256_file,
    summarize_accuracy,
    utc_now,
    version_record_scoreboard,
)


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REFERENCE = str(
    REPO_ROOT / "reference/hyperfine-2.0.0/target/release/hyperfine"
)
CANDIDATE_SHA256 = "395e9f09398ae612fbe5323280f753a1511b048d2f1bfd8abfea015def720d4f"
CANDIDATE_SIZE_BYTES = 398416
CANDIDATE_VERSION = "hyperfart 0.1.0"
REFERENCE_SHA256 = "81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf"
REFERENCE_SIZE_BYTES = 1390536
REFERENCE_VERSION = "hyperfine 2.0.0"
REFERENCE_PIN = "c5161524980522320c7d3425e714cc0965a869a5"
REFERENCE_BUILD_COMMAND = "cargo +1.99.1 build --release --locked"
REFERENCE_TOOLCHAIN = (
    "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
)
METRICS_LIST = (
    "time_wall_clock,time_cpu,time_user,time_system,memory_peak_resident"
)
REQUIRED_METRICS = (
    "time_wall_clock",
    "time_cpu",
    "time_user",
    "time_system",
    "memory_peak_resident",
)
OUTLIER_THRESHOLD = 1.4826 * 10.0
MAD_EPSILON_GUARD = sys.float_info.epsilon
HISTORICAL_FIRST_SAMPLE_SECONDS = 0.015561724
HISTORICAL_SCORE_APPROX = 134.9
HISTORICAL_SOURCE = (
    "bench/accuracy-linux-x86_64.json and the Phase 1 increment 7 record; "
    "the historical invocation-0 first sample is 0.015561724 s and the "
    "modified-z score is about 134.9."
)
SIGN_CONVENTION = (
    "candidate minus reference; negative means candidate is lower. "
    "Delta percent is 100 * (candidate mean - reference mean) / reference mean."
)
CLOSURE_RULE_TEXT = (
    "Close F25 if measurement is valid and (1) candidate invocation 0 first "
    "sample is not an initial-sample outlier under the src/outliers.f90 rule, "
    "(2) zero of the 60 candidate invocations has an initial-sample outlier, "
    "(3) |R_candidate| <= 2.0% against fresh end_to_end_true, and (4) "
    "|R_candidate - R_reference| <= 1.0 percentage point against fresh "
    "end_to_end_true."
)
FALSIFIER = (
    "A later valid experiment under the recorded conditions with any candidate "
    "initial-sample outlier, |R_candidate| > 2.0%, or relative-error gap above "
    "1.0 percentage point refutes the bounded closure."
)


version_record = partial(version_record_scoreboard, run_command)
describe_binary = partial(describe_binary_accuracy, run_command, version_record)
collect_locale_record = partial(collect_locale_record_accuracy, run_command)


def read_memory_state() -> dict | None:
    try:
        lines = Path("/proc/meminfo").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    values = {}
    wanted = (
        "MemTotal",
        "MemAvailable",
        "MemFree",
        "SwapTotal",
        "SwapFree",
    )
    for line in lines:
        parts = line.split()
        if len(parts) >= 2 and parts[0].rstrip(":") in wanted:
            try:
                values[parts[0].rstrip(":") + "_kib"] = int(parts[1])
            except ValueError:
                continue
    return values or None


def read_text_file(path: str) -> dict | None:
    try:
        raw = Path(path).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return {"path": path, "raw": raw}


collect_host = partial(
    collect_host_accuracy, run_command, read_memory_state, read_text_file
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run a bounded direct 0.002 s sleep experiment and record F25 "
            "closure-rule evidence."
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
            "Pinned reference binary path (default: "
            f"{DEFAULT_REFERENCE})."
        ),
    )
    parser.add_argument(
        "--output",
        default="bench/sleep002-f25-linux-x86_64.json",
        help="Evidence JSON path.",
    )
    parser.add_argument(
        "--invocations",
        type=int,
        default=60,
        help="Independent tool invocations per tool (default: 60).",
    )
    parser.add_argument(
        "--runs-per-invocation",
        type=int,
        default=10,
        help="Internal tool runs per invocation (default: 10).",
    )
    parser.add_argument(
        "--true-warmup",
        type=int,
        default=2,
        help="Warmup runs for each true-value measurement (default: 2).",
    )
    parser.add_argument(
        "--true-runs",
        type=int,
        default=20,
        help="Timed runs for each true-value measurement (default: 20).",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=60.0,
        help="Per-invocation timeout in seconds (default: 60).",
    )
    parser.add_argument(
        "--global-deadline-seconds",
        type=float,
        default=180.0,
        help="Whole-run time budget in seconds (default: 180).",
    )
    args = parser.parse_args(argv)
    if args.invocations < 1:
        parser.error("--invocations must be at least 1")
    if args.runs_per_invocation < 2:
        parser.error("--runs-per-invocation must be at least 2")
    if args.true_warmup < 0:
        parser.error("--true-warmup must be non-negative")
    if args.true_runs < 1:
        parser.error("--true-runs must be at least 1")
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive")
    if args.global_deadline_seconds <= 0:
        parser.error("--global-deadline-seconds must be positive")
    return args


def record_failure(
    failures: list[dict],
    stage: str,
    detail: str,
    **fields,
) -> None:
    record = {"stage": stage, "detail": detail}
    record.update(fields)
    failures.append(record)


def parse_kv_line(line: str) -> dict:
    record: dict = {}
    for token in line.strip().split():
        if "=" not in token:
            continue
        key, value = token.split("=", 1)
        if key in ("mode",):
            record[key] = value
            continue
        if key in ("run", "warmup"):
            try:
                record[key] = int(value)
                continue
            except ValueError:
                record[key] = value
                continue
        if key in ("elapsed_ns", "span_ns"):
            try:
                record[key] = int(value)
                continue
            except ValueError:
                pass
        try:
            if any(character in value for character in ".eE"):
                record[key] = float(value)
            else:
                record[key] = int(value)
        except ValueError:
            record[key] = value
    return record


def parse_bracket_stdout(stdout: str, expected_runs: int) -> list[dict]:
    rows = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        record = parse_kv_line(line)
        if record.get("mode") != "bracket":
            raise ValueError(f"unexpected bracket output line: {line!r}")
        rows.append(record)
    if len(rows) != expected_runs:
        raise ValueError(
            f"expected {expected_runs} bracket rows, found {len(rows)}"
        )
    return rows


def parse_truth_file(path: Path, expected_rows: int) -> list[dict]:
    if not path.is_file():
        raise ValueError(f"truth file was not created: {path.name}")
    lines = [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    records = [parse_kv_line(line) for line in lines]
    if len(records) != expected_rows:
        raise ValueError(
            f"expected {expected_rows} truth rows, found {len(records)}"
        )
    for index, record in enumerate(records):
        if record.get("mode") != "sleep_span":
            raise ValueError(
                f"truth row {index} mode {record.get('mode')!r} != 'sleep_span'"
            )
    return records


def parse_tool_json(
    path: Path, tool_label: str, expected_runs: int
) -> dict:
    if not path.is_file():
        raise ValueError(f"JSON export was not created for {tool_label}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 2:
        raise ValueError(
            f"unexpected JSON schema_version {payload.get('schema_version')!r}"
        )
    results = payload.get("results")
    if not isinstance(results, list) or len(results) != 1:
        raise ValueError(
            f"expected one result entry, found "
            f"{len(results) if isinstance(results, list) else type(results).__name__}"
        )
    result = results[0]
    measurements = result.get("measurements")
    summary = result.get("summary")
    if not isinstance(measurements, list) or len(measurements) != expected_runs:
        raise ValueError(
            f"expected {expected_runs} measurements, found "
            f"{len(measurements) if isinstance(measurements, list) else type(measurements).__name__}"
        )
    if not isinstance(summary, dict):
        raise ValueError("result summary is missing")
    reported_means = {}
    for metric in REQUIRED_METRICS:
        entry = summary.get(metric)
        if not isinstance(entry, dict) or entry.get("mean") is None:
            raise ValueError(f"summary field {metric} is missing or has no mean")
        reported_means[metric] = float(entry["mean"])
    wall_samples: list[float] = []
    for index, measurement in enumerate(measurements):
        for metric in REQUIRED_METRICS:
            entry = measurement.get(metric)
            if not isinstance(entry, dict) or entry.get("value") is None:
                raise ValueError(
                    f"measurement {index} field {metric} is missing or has no value"
                )
            try:
                value = float(entry["value"])
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"measurement {index} field {metric} is not numeric: {exc}"
                ) from exc
            if metric == "time_wall_clock":
                if not math.isfinite(value):
                    raise ValueError(
                        f"measurement {index} time_wall_clock is not finite: {value!r}"
                    )
                wall_samples.append(value)
        exit_code = measurement.get("exit_code")
        if exit_code != 0:
            raise ValueError(
                f"measurement {index} exit_code is {exit_code!r}, expected 0"
            )
    if len(wall_samples) != expected_runs:
        raise ValueError(
            f"expected {expected_runs} wall samples, found {len(wall_samples)}"
        )
    metadata_version = None
    metadata = payload.get("metadata", {})
    if isinstance(metadata, dict):
        metadata_version = metadata.get("hyperfart_version") or metadata.get(
            "hyperfine_version"
        )
    wall_summary = summary["time_wall_clock"]
    return {
        "schema_version": payload.get("schema_version"),
        "metadata_version": metadata_version,
        "command": result.get("command"),
        "reported_means": reported_means,
        "raw_reported_wall_samples": wall_samples,
        "measurement_count": len(measurements),
        "summary_selected_wall": {
            key: wall_summary.get(key)
            for key in ("count", "mean", "stddev", "median", "min", "max")
        },
    }


def run_invocation(
    argv: list[str],
    timeout_seconds: float,
    environment: dict[str, str],
    deadline: float,
) -> dict:
    """Spawn argv in its own session, redirect streams, and reap with wait4."""
    base = {
        "argv": argv,
        "argv_string": shlex.join(argv),
        "started_utc": utc_now(),
        "timed_out": False,
        "failure": False,
        "failure_detail": None,
    }
    if time.monotonic() > deadline:
        base.update(
            {
                "wall_seconds": None,
                "wall_ns": None,
                "exit_code": None,
                "failure": True,
                "deadline_exceeded": True,
                "failure_detail": "global time budget exceeded before spawn",
            }
        )
        return base

    opened_fds: list[int] = []
    try:
        devnull_fd = os.open(os.devnull, os.O_WRONLY)
        opened_fds.append(devnull_fd)
        file_actions = [
            (os.POSIX_SPAWN_DUP2, devnull_fd, 1),
            (os.POSIX_SPAWN_DUP2, devnull_fd, 2),
        ]
        wall_start_ns = time.monotonic_ns()
        try:
            pid = os.posix_spawn(
                argv[0],
                argv,
                environment,
                file_actions=file_actions,
                setsid=True,
            )
        except OSError as exc:
            wall_end_ns = time.monotonic_ns()
            base.update(
                {
                    "wall_seconds": (wall_end_ns - wall_start_ns) / 1e9,
                    "wall_ns": wall_end_ns - wall_start_ns,
                    "exit_code": None,
                    "spawn_error": str(exc),
                    "failure": True,
                    "failure_detail": f"spawn failed: {exc}",
                }
            )
            return base
    finally:
        for fd in opened_fds:
            try:
                os.close(fd)
            except OSError:
                pass

    state = {"done": False, "timed_out": False}
    lock = threading.Lock()

    def on_timeout() -> None:
        with lock:
            if state["done"]:
                return
            state["timed_out"] = True
            try:
                os.killpg(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass

    timer = threading.Timer(timeout_seconds, on_timeout)
    timer.daemon = True
    timer.start()
    try:
        while True:
            try:
                _, status, _ = os.wait4(pid, 0)
                break
            except InterruptedError:
                continue
    except OSError as exc:
        wall_end_ns = time.monotonic_ns()
        with lock:
            state["done"] = True
            timed_out = state["timed_out"]
        timer.cancel()
        base.update(
            {
                "wall_seconds": (wall_end_ns - wall_start_ns) / 1e9,
                "wall_ns": wall_end_ns - wall_start_ns,
                "exit_code": None,
                "timed_out": timed_out,
                "wait_error": str(exc),
                "failure": True,
                "failure_detail": f"wait4 failed: {exc}",
            }
        )
        return base
    wall_end_ns = time.monotonic_ns()
    with lock:
        state["done"] = True
        timed_out = state["timed_out"]
    timer.cancel()

    exit_code = os.waitstatus_to_exitcode(status)
    exited = os.WIFEXITED(status)
    signaled = os.WIFSIGNALED(status)
    failure = bool(timed_out or exit_code != 0)
    failure_detail = None
    if timed_out:
        failure_detail = (
            f"invocation timed out after {timeout_seconds} seconds"
        )
    elif signaled:
        failure_detail = f"terminated by signal {os.WTERMSIG(status)}"
    elif exit_code != 0:
        failure_detail = f"exited with status {exit_code}"

    base.update(
        {
            "wall_seconds": (wall_end_ns - wall_start_ns) / 1e9,
            "wall_ns": wall_end_ns - wall_start_ns,
            "wait_status_raw": int(status),
            "exit_code": int(exit_code),
            "exited": exited,
            "exit_status": os.WEXITSTATUS(status) if exited else None,
            "terminated_by_signal": signaled,
            "signal": os.WTERMSIG(status) if signaled else None,
            "timed_out": timed_out,
            "failure": failure,
            "failure_detail": failure_detail,
            "completed_utc": utc_now(),
        }
    )
    return base


def expected_checks(
    metadata: dict,
    expected_size: int,
    expected_sha256: str,
    expected_version: str,
) -> dict:
    observed = metadata or {}
    checks = {
        "size_bytes": {
            "expected": expected_size,
            "observed": observed.get("size_bytes"),
            "passed": observed.get("size_bytes") == expected_size,
        },
        "sha256": {
            "expected": expected_sha256,
            "observed": observed.get("sha256"),
            "passed": observed.get("sha256") == expected_sha256,
        },
        "version_output": {
            "expected": expected_version,
            "observed": observed.get("version_output"),
            "passed": observed.get("version_output") == expected_version,
        },
        "version_exit_code": {
            "expected": 0,
            "observed": observed.get("version_exit_code"),
            "passed": observed.get("version_exit_code") == 0,
        },
    }
    return {
        "checks": checks,
        "all_passed": all(check["passed"] for check in checks.values()),
    }


def reference_source_checkout(reference_path: Path) -> dict:
    resolved = reference_path.resolve()
    parents = resolved.parents
    source_dir = parents[2] if len(parents) > 2 else parents[-1]
    git_present = (source_dir / ".git").exists()
    head = run_command(["git", "-C", str(source_dir), "rev-parse", "HEAD"])
    available = head.get("exit_code") == 0
    return {
        "source_directory_candidate": str(source_dir),
        "git_metadata_exists": git_present,
        "git_rev_parse_head_exit_code": head.get("exit_code"),
        "git_rev_parse_head_stdout": head.get("stdout", "").strip(),
        "git_rev_parse_head_stderr": head.get("stderr", "").strip(),
        "source_checkout_available": available,
    }


def median_absolute_deviation(values: list[float], center: float) -> float:
    mad = statistics.median([abs(value - center) for value in values])
    if not (mad > 0.0):
        mad = MAD_EPSILON_GUARD
    return mad


def invocation_outlier_record(
    invocation_index: int, samples: list[float]
) -> dict:
    center = statistics.median(samples)
    mad = median_absolute_deviation(samples, center)
    scores = [(value - center) / mad for value in samples]
    first_score = scores[0]
    outlier_indices = [
        index
        for index, score in enumerate(scores)
        if abs(score) > OUTLIER_THRESHOLD
    ]
    return {
        "invocation_index": invocation_index,
        "median_seconds": center,
        "mad_seconds": mad,
        "first_sample_seconds": samples[0],
        "first_sample_score": first_score,
        "initial_sample_outlier": bool(first_score > OUTLIER_THRESHOLD),
        "sample_outlier_count": len(outlier_indices),
        "sample_outlier_indices": outlier_indices,
        "sample_outlier_scores": {
            str(index): scores[index] for index in outlier_indices
        },
        "max_sample_seconds": max(samples),
        "first_sample_above_0_010_seconds": bool(samples[0] > 0.010),
        "samples_above_0_010_count": sum(
            1 for value in samples if value > 0.010
        ),
    }


def tool_statistics(
    tool_label: str,
    records: list[dict],
    true_values: dict,
) -> dict:
    ordered = sorted(records, key=lambda record: record["invocation_index"])
    raw_by_invocation = [
        record["reported"]["raw_reported_wall_samples"]
        for record in ordered
    ]
    all_samples = [
        value for samples in raw_by_invocation for value in samples
    ]
    invocation_means = [
        record["reported"]["reported_means"]["time_wall_clock"]
        for record in ordered
    ]
    per_invocation_variances = [
        statistics.variance(samples) if len(samples) >= 2 else None
        for samples in raw_by_invocation
    ]
    per_invocation_stdevs = [
        statistics.stdev(samples) if len(samples) >= 2 else None
        for samples in raw_by_invocation
    ]
    numeric_variances = [
        value for value in per_invocation_variances if value is not None
    ]
    all_sample_summary = summarize_accuracy(all_samples)
    invocation_means_summary = summarize_accuracy(invocation_means)
    outlier_records = [
        invocation_outlier_record(
            record["invocation_index"],
            record["reported"]["raw_reported_wall_samples"],
        )
        for record in ordered
    ]
    initial_outlier_invocations = [
        outlier["invocation_index"]
        for outlier in outlier_records
        if outlier["initial_sample_outlier"]
    ]
    maximum_sample = all_sample_summary.get("max")
    maximum_first_sample = (
        max(outlier["first_sample_seconds"] for outlier in outlier_records)
        if outlier_records
        else None
    )
    samples_above_0010 = [
        value for value in all_samples if value > 0.010
    ]
    external_walls = [
        record.get("external_wall_seconds")
        for record in ordered
        if record.get("external_wall_seconds") is not None
    ]
    errors = {}
    pooled_mean = all_sample_summary.get("mean")
    for true_name in ("end_to_end_true", "sleep_only_true"):
        block = true_values.get(true_name, {})
        true_mean = (block.get("summary") or {}).get("mean")
        if pooled_mean is None or true_mean is None:
            errors[true_name] = {
                "status": "unavailable",
                "reason": "pooled mean or true value summary is missing",
            }
            continue
        signed_error = pooled_mean - true_mean
        errors[true_name] = {
            "status": "measured",
            "true_mean": true_mean,
            "pooled_reported_mean": pooled_mean,
            "signed_error_seconds": signed_error,
            "relative_error_percent": signed_error / true_mean * 100.0,
            "within_run_variance_mean": (
                statistics.fmean(numeric_variances)
                if numeric_variances
                else None
            ),
            "across_invocation_variance": invocation_means_summary.get(
                "variance"
            ),
        }
    first_record = outlier_records[0] if outlier_records else None
    return {
        "tool": tool_label,
        "invocations_count": len(ordered),
        "samples_count": len(all_samples),
        "all_samples_summary": all_sample_summary,
        "invocation_means_summary": invocation_means_summary,
        "within_run_variance": {
            "per_invocation_sample_variance": per_invocation_variances,
            "per_invocation_sample_stdev": per_invocation_stdevs,
            "mean_sample_variance": (
                statistics.fmean(numeric_variances)
                if numeric_variances
                else None
            ),
            "variance_definition": (
                "sample variance (divisor n - 1) of the per-run wall values "
                "inside each tool invocation"
            ),
        },
        "across_invocation_variance": invocation_means_summary.get(
            "variance"
        ),
        "outlier_analysis": {
            "rule": {
                "definition": (
                    "For each invocation compute median and MAD = "
                    "median(|x - median|) with epsilon guard "
                    f"{MAD_EPSILON_GUARD!r} when MAD is zero; score = "
                    "(x[0] - median) / MAD; flag an initial-sample outlier "
                    "when score > 14.826 (1.4826 * 10), matching "
                    "src/outliers.f90."
                ),
                "threshold": OUTLIER_THRESHOLD,
                "mad_epsilon_guard": MAD_EPSILON_GUARD,
                "sample_outlier_rule": (
                    "abs((x - median) / MAD) > 14.826"
                ),
                "historical_reference": {
                    "first_sample_seconds": HISTORICAL_FIRST_SAMPLE_SECONDS,
                    "score_approx": HISTORICAL_SCORE_APPROX,
                    "source": HISTORICAL_SOURCE,
                },
            },
            "invocation_0_first_sample_seconds": (
                first_record["first_sample_seconds"]
                if first_record
                else None
            ),
            "invocation_0_first_sample_score": (
                first_record["first_sample_score"] if first_record else None
            ),
            "invocation_0_initial_sample_outlier": (
                first_record["initial_sample_outlier"]
                if first_record
                else None
            ),
            "initial_outlier_invocations": initial_outlier_invocations,
            "initial_outlier_invocation_count": len(
                initial_outlier_invocations
            ),
            "all_sample_outlier_count_per_invocation": [
                {
                    "invocation_index": outlier["invocation_index"],
                    "outlier_count": outlier["sample_outlier_count"],
                    "outlier_indices": outlier["sample_outlier_indices"],
                }
                for outlier in outlier_records
            ],
            "maximum_sample_seconds": maximum_sample,
            "maximum_first_sample_seconds": maximum_first_sample,
            "samples_above_0_010_seconds_count": len(samples_above_0010),
            "samples_above_0_010_seconds_values": samples_above_0010,
            "per_invocation": outlier_records,
        },
        "errors_against_true_values": errors,
        "external_wall_summary": (
            summarize_accuracy(external_walls) if external_walls else None
        ),
    }


def evaluate_closure_rule(
    measurement_valid: bool,
    candidate_stats: dict,
    reference_stats: dict,
) -> dict:
    candidate_outlier = candidate_stats.get("outlier_analysis", {})
    candidate_inv0_score = candidate_outlier.get(
        "invocation_0_first_sample_score"
    )
    candidate_inv0_flag = candidate_outlier.get(
        "invocation_0_initial_sample_outlier"
    )
    candidate_initial_count = candidate_outlier.get(
        "initial_outlier_invocation_count"
    )
    candidate_error = candidate_stats.get(
        "errors_against_true_values", {}
    ).get("end_to_end_true", {})
    reference_error = reference_stats.get(
        "errors_against_true_values", {}
    ).get("end_to_end_true", {})
    relative_error_candidate = candidate_error.get("relative_error_percent")
    relative_error_reference = reference_error.get("relative_error_percent")

    condition_1 = bool(
        candidate_inv0_flag is False
        and candidate_inv0_score is not None
        and candidate_inv0_score <= OUTLIER_THRESHOLD
    )
    condition_2 = candidate_initial_count == 0
    condition_3 = bool(
        relative_error_candidate is not None
        and abs(relative_error_candidate) <= 2.0
    )
    relative_error_gap = None
    absolute_relative_error_gap = None
    if (
        relative_error_candidate is not None
        and relative_error_reference is not None
    ):
        relative_error_gap = (
            relative_error_candidate - relative_error_reference
        )
        absolute_relative_error_gap = abs(relative_error_gap)
    condition_4 = bool(
        absolute_relative_error_gap is not None
        and absolute_relative_error_gap <= 1.0
    )
    conditions = {
        "condition_1_candidate_invocation_0_not_initial_outlier": {
            "definition": (
                "Candidate invocation 0 first sample is not an "
                "initial-sample outlier under the src/outliers.f90 rule."
            ),
            "observed_score": candidate_inv0_score,
            "observed_flag": candidate_inv0_flag,
            "threshold": OUTLIER_THRESHOLD,
            "met": condition_1,
        },
        "condition_2_zero_candidate_initial_outlier_invocations": {
            "definition": (
                "Zero of the candidate invocations has an initial-sample "
                "outlier."
            ),
            "observed_count": candidate_initial_count,
            "observed_invocations": candidate_outlier.get(
                "initial_outlier_invocations"
            ),
            "met": condition_2,
        },
        "condition_3_candidate_end_to_end_relative_error_within_2_percent": {
            "definition": "|R_candidate| <= 2.0% against fresh end_to_end_true.",
            "observed_relative_error_percent": relative_error_candidate,
            "observed_absolute_relative_error_percent": (
                abs(relative_error_candidate)
                if relative_error_candidate is not None
                else None
            ),
            "bound_percent": 2.0,
            "met": condition_3,
        },
        "condition_4_relative_error_gap_within_1_percentage_point": {
            "definition": (
                "|R_candidate - R_reference| <= 1.0 percentage point against "
                "fresh end_to_end_true."
            ),
            "candidate_relative_error_percent": relative_error_candidate,
            "reference_relative_error_percent": relative_error_reference,
            "signed_gap_percentage_points": relative_error_gap,
            "absolute_gap_percentage_points": absolute_relative_error_gap,
            "bound_percentage_points": 1.0,
            "met": condition_4,
        },
    }
    all_conditions_met = all(
        condition["met"] for condition in conditions.values()
    )
    close = bool(measurement_valid and all_conditions_met)
    if not measurement_valid:
        outcome = "measurement_invalid"
    elif close:
        outcome = "close"
    else:
        outcome = "keep_open"
    return {
        "rule_text": CLOSURE_RULE_TEXT,
        "measurement_valid": measurement_valid,
        "conditions": conditions,
        "all_conditions_met": all_conditions_met,
        "historical_outlier_reproduced": bool(
            candidate_inv0_flag is True
        ),
        "any_candidate_initial_outlier_observed": bool(
            candidate_initial_count is not None
            and candidate_initial_count > 0
        ),
        "close": close,
        "outcome": outcome,
        "falsifier": FALSIFIER,
    }


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    require_reference_binary(
        args.reference,
        "sleep002-wall",
        REFERENCE_VERSION,
        REFERENCE_SIZE_BYTES,
        REFERENCE_SHA256,
        REFERENCE_PIN,
    )
    if platform.system() != "Linux" or platform.machine() not in (
        "x86_64",
        "amd64",
    ):
        sys.stderr.write(
            "sleep002-wall: this script requires Linux x86_64; observed "
            f"{platform.system()} {platform.machine()}\n"
        )
        return 2

    start_monotonic = time.monotonic()
    start_utc = utc_now()
    deadline = start_monotonic + args.global_deadline_seconds
    failures: list[dict] = []
    phases: list[dict] = []
    original_environment = dict(os.environ)
    effective_environment = build_effective_environment(original_environment)
    locale_record = collect_locale_record(
        original_environment, effective_environment
    )
    host = collect_host()
    host["python"] = {
        "version": platform.python_version(),
        "implementation": platform.python_implementation(),
        "full_version": sys.version,
        "executable": sys.executable,
    }
    host["locale"] = locale_record

    candidate_path = Path(args.candidate)
    reference_path = Path(args.reference)
    tmpdir = Path(tempfile.mkdtemp(prefix="hyperfart-sleep002-wall-"))
    helper_source = Path("bench/accuracy_helpers.c")
    helper_source_path = REPO_ROOT / helper_source
    helper_binary = tmpdir / "accuracy_helpers"
    sleep_path = Path("/usr/bin/sleep")
    truth_path = tmpdir / "sleep002-sleep-span.truth"

    artifact = {
        "schema": 1,
        "kind": "hyperfart-linux-x86_64-sleep002-wall-f25",
        "generated_utc": None,
        "command_line": {
            "argv": [sys.executable, *sys.argv],
            "argv_string": shlex.join([sys.executable, *sys.argv]),
        },
        "parameters": {
            "candidate": args.candidate,
            "reference": args.reference,
            "output": args.output,
            "invocations": args.invocations,
            "runs_per_invocation": args.runs_per_invocation,
            "true_warmup": args.true_warmup,
            "true_runs": args.true_runs,
            "timeout_seconds": args.timeout_seconds,
            "global_deadline_seconds": args.global_deadline_seconds,
            "expected_candidate_size_bytes": CANDIDATE_SIZE_BYTES,
            "expected_candidate_sha256": CANDIDATE_SHA256,
            "expected_candidate_version": CANDIDATE_VERSION,
            "expected_reference_size_bytes": REFERENCE_SIZE_BYTES,
            "expected_reference_sha256": REFERENCE_SHA256,
            "expected_reference_version": REFERENCE_VERSION,
            "reference_pin": REFERENCE_PIN,
            "reference_build_command": REFERENCE_BUILD_COMMAND,
            "reference_toolchain": REFERENCE_TOOLCHAIN,
        },
        "sign_convention": SIGN_CONVENTION,
        "host": host,
        "locale": locale_record,
        "phases": phases,
        "binary_metadata": {},
        "expected_value_checks": {},
        "reference_identity": {},
        "helper": {},
        "true_values": {},
        "workload": {
            "id": "direct_sleep002_r10",
            "command": "sleep 0.002",
            "argv_template": [
                "<tool path>",
                "--style",
                "none",
                "--metrics",
                METRICS_LIST,
                "--warmup",
                "0",
                "--runs",
                "<runs-per-invocation>",
                "--export-json",
                "<temp>/<tool>-inv<N>.json",
                "sleep 0.002",
            ],
            "description": (
                "Direct 0.002 s sleep workload with 10 internal runs and "
                "five requested metrics, matching F25."
            ),
        },
        "instrument": {
            "name": "external_wall_monotonic_posix_spawn_wait4",
            "external_wall": (
                "time.monotonic_ns() immediately before os.posix_spawn and "
                "immediately after os.wait4 returns; wall_seconds = "
                "(end_ns - start_ns) / 1e9."
            ),
            "spawn": (
                "os.posix_spawn(argv[0], argv, environment, "
                "file_actions=[dup2(/dev/null, 1), dup2(/dev/null, 2)], "
                "setsid=True)"
            ),
            "stdio": "stdout and stderr duplicated to /dev/null",
            "reap": "os.wait4(pid, 0)",
            "timeout_seconds": args.timeout_seconds,
            "timeout_action": "SIGKILL to the process group",
            "global_deadline_seconds": args.global_deadline_seconds,
            "order_policy": (
                "Alternate tool order by invocation index: candidate first "
                "on even indexes, reference first on odd indexes."
            ),
            "fixture": (
                "Fresh temporary JSON export path per invocation: "
                "<tool> --style none --metrics "
                f"{METRICS_LIST} --warmup 0 --runs "
                f"{args.runs_per_invocation} --export-json "
                "<temp>/<tool>-inv<N>.json 'sleep 0.002'"
            ),
            "environment_policy": (
                "LC_ALL removed, LC_NUMERIC=C, LANG and other LC_* variables "
                "inherited from the host; original and effective locale are "
                "recorded."
            ),
        },
        "instrument_limits": {
            "measures": (
                "External wall per tool invocation, tool-reported wall and "
                "requested metrics, and fresh end-to-end and sleep-only true "
                "values for a direct 0.002 s sleep."
            ),
            "cannot_see": [
                "syscall counts",
                "resident set size attribution beyond the reported peak field",
                "parent instructions",
                "behavior on another host, load state, or platform",
                "whether the historical outlier cannot recur",
            ],
            "controls": [
                "unchanged candidate and pinned reference binary identity",
                "alternating tool order by invocation index",
                "fresh JSON export path per invocation",
                "stdout and stderr redirected to /dev/null",
                "per-invocation timeout with SIGKILL to the process group",
                "global deadline",
                "script-owned temporary directory removed in finally",
            ],
            "scope_note": (
                "This experiment measures tool-reported wall, external wall, "
                "and sleep true values only and makes no syscall-count, RSS, "
                "or parent-instruction claim. Accepted limits F15, F16, and "
                "F17 are unchanged, and canonical scoreboard, accuracy, "
                "differential, baseline, and repeat artifacts are not "
                "refreshed."
            ),
        },
        "invocations": [],
        "tools": {},
        "comparison": {},
        "validity": {},
        "measurement_valid": False,
        "closure_rule": {},
        "failures": failures,
        "temporary_directory": str(tmpdir),
        "temporary_directory_removed": None,
        "exit_status": None,
    }

    invocation_records: list[dict] = []
    true_values: dict = {}
    preflight_ok = False
    compile_ok = False
    true_values_ok = False

    try:
        preflight_phase = {
            "name": "preflight",
            "start_utc": utc_now(),
            "loadavg_before": read_loadavg(),
            "loadavg_after": None,
        }
        binary_metadata = artifact["binary_metadata"]
        for label, path in (
            ("candidate", candidate_path),
            ("reference", reference_path),
        ):
            if not path.is_file() or not os.access(path, os.X_OK):
                record_failure(
                    failures,
                    "preflight",
                    f"{label} binary not found or not executable: {path}",
                    tool=label,
                )
                continue
            binary_metadata[label] = describe_binary(path)

        checks = {
            "candidate": expected_checks(
                binary_metadata.get("candidate", {}),
                CANDIDATE_SIZE_BYTES,
                CANDIDATE_SHA256,
                CANDIDATE_VERSION,
            ),
            "reference": expected_checks(
                binary_metadata.get("reference", {}),
                REFERENCE_SIZE_BYTES,
                REFERENCE_SHA256,
                REFERENCE_VERSION,
            ),
        }
        artifact["expected_value_checks"] = checks
        for label, label_checks in checks.items():
            for name, check in label_checks["checks"].items():
                if not check["passed"]:
                    record_failure(
                        failures,
                        "expected_value",
                        (
                            f"{label} {name} expected {check['expected']!r}, "
                            f"observed {check['observed']!r}"
                        ),
                        tool=label,
                    )

        source_record = reference_source_checkout(reference_path)
        metadata = binary_metadata.get("reference", {})
        artifact["reference_identity"] = {
            "path": metadata.get("resolved_path"),
            "requested_path": metadata.get("requested_path"),
            "size_bytes": metadata.get("size_bytes"),
            "sha256": metadata.get("sha256"),
            "version": metadata.get("version_output"),
            "pin": REFERENCE_PIN,
            "build_command": REFERENCE_BUILD_COMMAND,
            "toolchain": REFERENCE_TOOLCHAIN,
            "expected_checks": checks["reference"],
            "source_checkout": source_record,
            "reference_source_checkout_unavailable": (
                not source_record["source_checkout_available"]
            ),
            "identity_basis": (
                "Reference identity for this experiment is binary identity by "
                "path, size, sha256, version, and pin; the reference source "
                "checkout is unavailable and the scoreboard and accuracy "
                "provenance rules are not modified."
            ),
        }
        preflight_phase["end_utc"] = utc_now()
        preflight_phase["loadavg_after"] = read_loadavg()
        phases.append(preflight_phase)

        preflight_ok = bool(
            "candidate" in binary_metadata
            and "reference" in binary_metadata
            and checks["candidate"]["all_passed"]
            and checks["reference"]["all_passed"]
            and not failures
        )
        tool_paths = {
            label: Path(binary_metadata[label]["resolved_path"])
            for label in ("candidate", "reference")
            if label in binary_metadata
        }

        compile_phase = {
            "name": "helper_compile",
            "start_utc": utc_now(),
            "loadavg_before": read_loadavg(),
            "loadavg_after": None,
        }
        if preflight_ok:
            compile_command = [
                "gcc",
                "-O2",
                "-Wall",
                "-Wextra",
                "-o",
                str(helper_binary),
                str(helper_source),
            ]
            source_sha256 = (
                sha256_file(helper_source_path)
                if helper_source_path.is_file()
                else None
            )
            compile_result = run_command(
                compile_command,
                timeout=60.0,
                environment=effective_environment,
            )
            compile_record = {
                "source": str(helper_source),
                "source_sha256": source_sha256,
                "compile_command": compile_command,
                "compile_command_string": shlex.join(compile_command),
                "compile_exit_code": compile_result.get("exit_code"),
                "compile_stdout": compile_result.get("stdout", ""),
                "compile_stderr": compile_result.get("stderr", ""),
                "binary_path": str(helper_binary),
                "status": (
                    "compiled"
                    if compile_result.get("exit_code") == 0
                    else "unavailable"
                ),
            }
            if compile_result.get("exit_code") != 0:
                detail = (
                    compile_result.get("error")
                    or f"gcc exited with status {compile_result.get('exit_code')}: "
                    f"{compile_result.get('stderr', '').strip()}"
                )
                record_failure(
                    failures, "helper_compile", detail
                )
                compile_record["error"] = detail
            else:
                compile_ok = True
            artifact["helper"] = compile_record
        else:
            artifact["helper"] = {
                "status": "skipped",
                "reason": "preflight failed",
                "source": str(helper_source),
                "source_sha256": None,
                "compile_command": None,
                "compile_exit_code": None,
            }
        compile_phase["end_utc"] = utc_now()
        compile_phase["loadavg_after"] = read_loadavg()
        phases.append(compile_phase)

        if preflight_ok and compile_ok and not sleep_path.is_file():
            record_failure(
                failures,
                "true_values",
                f"sleep binary is missing: {sleep_path}",
            )

        if preflight_ok and compile_ok and not failures:
            e2e_phase = {
                "name": "true_values_end_to_end",
                "start_utc": utc_now(),
                "loadavg_before": read_loadavg(),
                "loadavg_after": None,
            }
            e2e_command = [
                str(helper_binary),
                "bracket",
                str(args.true_warmup),
                str(args.true_runs),
                str(sleep_path),
                "0.002",
            ]
            e2e_result = run_command(
                e2e_command,
                timeout=args.timeout_seconds,
                environment=effective_environment,
            )
            e2e_block = {
                "status": "unavailable",
                "definition": (
                    f"External CLOCK_MONOTONIC bracket around posix_spawnp "
                    f"plus wait4 of {sleep_path} 0.002, including spawn, "
                    "exec, loader, child exit, and wait overhead."
                ),
                "instrument": (
                    "bench/accuracy_helpers.c bracket mode: "
                    "clock_gettime(CLOCK_MONOTONIC) immediately before "
                    "posix_spawnp and immediately after wait4 returns; one "
                    "line per timed run."
                ),
                "command": e2e_command,
                "command_string": shlex.join(e2e_command),
                "warmup_runs": args.true_warmup,
                "runs": args.true_runs,
                "exit_code": e2e_result.get("exit_code"),
                "stdout": e2e_result.get("stdout", ""),
                "stderr": e2e_result.get("stderr", ""),
                "loadavg_before": e2e_phase["loadavg_before"],
                "loadavg_after": None,
            }
            if e2e_result.get("exit_code") != 0:
                detail = (
                    e2e_result.get("error")
                    or f"bracket helper exited with status "
                    f"{e2e_result.get('exit_code')}"
                )
                e2e_block["error"] = detail
                record_failure(failures, "true_values_end_to_end", detail)
            else:
                try:
                    e2e_rows = parse_bracket_stdout(
                        e2e_result.get("stdout", ""), args.true_runs
                    )
                    e2e_samples = [
                        float(row["elapsed_seconds"]) for row in e2e_rows
                    ]
                    if not all(math.isfinite(value) for value in e2e_samples):
                        raise ValueError(
                            "non-finite end-to-end true value sample"
                        )
                    e2e_block.update(
                        {
                            "status": "measured",
                            "samples": e2e_rows,
                            "raw_samples": e2e_samples,
                            "summary": summarize_accuracy(e2e_samples),
                        }
                    )
                except (KeyError, TypeError, ValueError) as exc:
                    e2e_block["error"] = str(exc)
                    record_failure(
                        failures, "true_values_end_to_end", str(exc)
                    )
            e2e_phase["end_utc"] = utc_now()
            e2e_phase["loadavg_after"] = read_loadavg()
            e2e_block["loadavg_after"] = e2e_phase["loadavg_after"]
            phases.append(e2e_phase)
            true_values["end_to_end_true"] = e2e_block

            sleep_phase = {
                "name": "true_values_sleep_only",
                "start_utc": utc_now(),
                "loadavg_before": read_loadavg(),
                "loadavg_after": None,
            }
            if truth_path.exists():
                truth_path.unlink()
            sleep_block = {
                "status": "unavailable",
                "definition": (
                    "CLOCK_MONOTONIC span recorded immediately before and "
                    "after clock_nanosleep(CLOCK_MONOTONIC) for 0.002 s "
                    "inside the helper child, excluding process start, "
                    "exec, wait, and exit."
                ),
                "instrument": (
                    "bench/accuracy_helpers.c sleep_span mode: "
                    "clock_gettime(CLOCK_MONOTONIC) before and after "
                    "clock_nanosleep; one helper process per sample; each "
                    "process appends one truth line to the script-owned "
                    "file. The first 2 warmup rows are recorded and "
                    "excluded from the summary."
                ),
                "invocation_command": [
                    str(helper_binary),
                    "sleep_span",
                    "0.002",
                    str(truth_path),
                ],
                "invocation_command_string": shlex.join(
                    [
                        str(helper_binary),
                        "sleep_span",
                        "0.002",
                        str(truth_path),
                    ]
                ),
                "commands_count": args.true_warmup + args.true_runs,
                "exit_codes": [],
                "warmup_runs": args.true_warmup,
                "runs": args.true_runs,
                "truth_file": str(truth_path),
                "loadavg_before": sleep_phase["loadavg_before"],
                "loadavg_after": None,
            }
            sleep_error = None
            for invocation_index in range(args.true_warmup + args.true_runs):
                command = list(sleep_block["invocation_command"])
                result = run_command(
                    command,
                    timeout=args.timeout_seconds,
                    environment=effective_environment,
                )
                sleep_block["exit_codes"].append(result.get("exit_code"))
                if result.get("exit_code") != 0:
                    sleep_error = (
                        result.get("error")
                        or f"sleep_span helper exited with status "
                        f"{result.get('exit_code')}: "
                        f"{result.get('stderr', '').strip()}"
                    )
                    break
            if sleep_error is None:
                try:
                    all_rows = parse_truth_file(
                        truth_path, args.true_warmup + args.true_runs
                    )
                    warmup_rows = all_rows[: args.true_warmup]
                    timed_rows = all_rows[args.true_warmup :]
                    sleep_samples = [
                        float(row["span_seconds"]) for row in timed_rows
                    ]
                    if not all(
                        math.isfinite(value) for value in sleep_samples
                    ):
                        raise ValueError(
                            "non-finite sleep-only true value sample"
                        )
                    if len(sleep_samples) != args.true_runs:
                        raise ValueError(
                            f"expected {args.true_runs} timed sleep-only "
                            f"samples, found {len(sleep_samples)}"
                        )
                    sleep_block.update(
                        {
                            "status": "measured",
                            "rows_total": len(all_rows),
                            "warmup_samples": warmup_rows,
                            "samples": timed_rows,
                            "raw_samples": sleep_samples,
                            "summary": summarize_accuracy(sleep_samples),
                        }
                    )
                except (OSError, KeyError, TypeError, ValueError) as exc:
                    sleep_error = str(exc)
            if sleep_error is not None:
                sleep_block["error"] = sleep_error
                record_failure(
                    failures, "true_values_sleep_only", sleep_error
                )
            sleep_phase["end_utc"] = utc_now()
            sleep_phase["loadavg_after"] = read_loadavg()
            sleep_block["loadavg_after"] = sleep_phase["loadavg_after"]
            phases.append(sleep_phase)
            true_values["sleep_only_true"] = sleep_block

            e2e_measured = (
                true_values.get("end_to_end_true", {}).get("status")
                == "measured"
                and len(
                    true_values.get("end_to_end_true", {}).get(
                        "raw_samples", []
                    )
                )
                == args.true_runs
            )
            sleep_measured = (
                true_values.get("sleep_only_true", {}).get("status")
                == "measured"
                and len(
                    true_values.get("sleep_only_true", {}).get(
                        "raw_samples", []
                    )
                )
                == args.true_runs
            )
            true_values_ok = bool(e2e_measured and sleep_measured)
        artifact["true_values"] = true_values

        if preflight_ok and compile_ok and true_values_ok:
            tool_phase = {
                "name": "tool_invocations",
                "start_utc": utc_now(),
                "loadavg_before": read_loadavg(),
                "loadavg_after": None,
            }
            abort = False
            for invocation_index in range(args.invocations):
                if time.monotonic() > deadline:
                    record_failure(
                        failures,
                        "global_deadline",
                        "global time budget exceeded before invocation "
                        f"{invocation_index}",
                        invocation_index=invocation_index,
                    )
                    abort = True
                    break
                order = order_for_index(invocation_index)
                for tool_label in order:
                    if time.monotonic() > deadline:
                        record_failure(
                            failures,
                            "global_deadline",
                            "global time budget exceeded before "
                            f"{tool_label} invocation {invocation_index}",
                            invocation_index=invocation_index,
                            tool=tool_label,
                        )
                        abort = True
                        break
                    export_path = (
                        tmpdir / f"{tool_label}-inv{invocation_index}.json"
                    )
                    argv = [
                        str(tool_paths[tool_label]),
                        "--style",
                        "none",
                        "--metrics",
                        METRICS_LIST,
                        "--warmup",
                        "0",
                        "--runs",
                        str(args.runs_per_invocation),
                        "--export-json",
                        str(export_path),
                        "sleep 0.002",
                    ]
                    invocation = run_invocation(
                        argv,
                        args.timeout_seconds,
                        effective_environment,
                        deadline,
                    )
                    record = {
                        "invocation_index": invocation_index,
                        "tool": tool_label,
                        "order": list(order),
                        "order_name": order_name(order),
                        "argv": argv,
                        "argv_string": shlex.join(argv),
                        "export_path": str(export_path),
                        "external": invocation,
                        "external_wall_seconds": invocation.get(
                            "wall_seconds"
                        ),
                        "parse_failure": None,
                        "reported": None,
                    }
                    if invocation.get("failure"):
                        record_failure(
                            failures,
                            "tool_invocation",
                            invocation.get("failure_detail")
                            or "tool invocation failed",
                            invocation_index=invocation_index,
                            tool=tool_label,
                        )
                        if (
                            invocation.get("timed_out")
                            or invocation.get("spawn_error")
                            or invocation.get("wait_error")
                            or invocation.get("deadline_exceeded")
                        ):
                            abort = True
                    else:
                        try:
                            record["reported"] = parse_tool_json(
                                export_path,
                                tool_label,
                                args.runs_per_invocation,
                            )
                        except (
                            OSError,
                            ValueError,
                            json.JSONDecodeError,
                        ) as exc:
                            record["parse_failure"] = str(exc)
                            record_failure(
                                failures,
                                "tool_json_parse",
                                str(exc),
                                invocation_index=invocation_index,
                                tool=tool_label,
                            )
                    invocation_records.append(record)
                    if abort:
                        break
                if abort:
                    break
            tool_phase["end_utc"] = utc_now()
            tool_phase["loadavg_after"] = read_loadavg()
            phases.append(tool_phase)
        else:
            if not failures:
                record_failure(
                    failures,
                    "skipped_tool_invocations",
                    "tool invocations skipped because an earlier phase failed",
                )
        artifact["invocations"] = invocation_records
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    temporary_directory_removed = not tmpdir.exists()
    artifact["temporary_directory_removed"] = temporary_directory_removed
    host["loadavg_before_run"] = (
        phases[0]["loadavg_before"] if phases else host.get("loadavg_before_run")
    )
    host["loadavg_after_run"] = read_loadavg()
    artifact["host"] = host

    records_by_tool = {"candidate": [], "reference": []}
    for record in invocation_records:
        if record.get("reported") is not None:
            records_by_tool[record["tool"]].append(record)

    tool_stats = {}
    for tool_label in ("candidate", "reference"):
        if len(records_by_tool[tool_label]) == args.invocations:
            tool_stats[tool_label] = tool_statistics(
                tool_label, records_by_tool[tool_label], true_values
            )
        else:
            tool_stats[tool_label] = {
                "tool": tool_label,
                "invocations_count": len(records_by_tool[tool_label]),
                "samples_count": sum(
                    len(
                        record["reported"]["raw_reported_wall_samples"]
                    )
                    for record in records_by_tool[tool_label]
                ),
                "status": "unavailable",
                "instrument_error": (
                    f"only {len(records_by_tool[tool_label])} of "
                    f"{args.invocations} {tool_label} invocations produced "
                    "a parsed reported wall summary"
                ),
            }
    artifact["tools"] = tool_stats

    candidate_mean = (
        tool_stats["candidate"]
        .get("all_samples_summary", {})
        .get("mean")
    )
    reference_mean = (
        tool_stats["reference"]
        .get("all_samples_summary", {})
        .get("mean")
    )
    candidate_error = (
        tool_stats["candidate"]
        .get("errors_against_true_values", {})
        .get("end_to_end_true", {})
        .get("relative_error_percent")
    )
    reference_error = (
        tool_stats["reference"]
        .get("errors_against_true_values", {})
        .get("end_to_end_true", {})
        .get("relative_error_percent")
    )
    delta_seconds = None
    delta_percent = None
    if candidate_mean is not None and reference_mean is not None:
        delta_seconds = candidate_mean - reference_mean
        if reference_mean != 0:
            delta_percent = 100.0 * delta_seconds / reference_mean
    relative_error_gap = None
    absolute_relative_error_gap = None
    if candidate_error is not None and reference_error is not None:
        relative_error_gap = candidate_error - reference_error
        absolute_relative_error_gap = abs(relative_error_gap)
    artifact["comparison"] = {
        "sign_convention": SIGN_CONVENTION,
        "candidate_pooled_reported_wall_mean_seconds": candidate_mean,
        "reference_pooled_reported_wall_mean_seconds": reference_mean,
        "candidate_minus_reference_mean_seconds": delta_seconds,
        "relative_percent": delta_percent,
        "candidate_relative_error_percent_vs_end_to_end_true": (
            candidate_error
        ),
        "reference_relative_error_percent_vs_end_to_end_true": (
            reference_error
        ),
        "relative_error_gap_percentage_points": relative_error_gap,
        "absolute_relative_error_gap_percentage_points": (
            absolute_relative_error_gap
        ),
        "relative_error_gap_definition": (
            "candidate relative error percent minus reference relative error "
            "percent against fresh end_to_end_true; percentage points"
        ),
    }

    timed_records = invocation_records
    timed_failures = [
        record
        for record in timed_records
        if record.get("external", {}).get("failure")
        or record.get("external", {}).get("timed_out")
        or record.get("external", {}).get("exit_code") != 0
    ]
    parse_failures = [
        record
        for record in timed_records
        if record.get("parse_failure") is not None
        or record.get("reported") is None
    ]
    expected_timed = args.invocations * 2
    candidate_checks = artifact["expected_value_checks"].get(
        "candidate", {"all_passed": False}
    )
    reference_checks = artifact["expected_value_checks"].get(
        "reference", {"all_passed": False}
    )
    helper_record = artifact.get("helper", {})
    helper_compile_succeeded = (
        helper_record.get("status") == "compiled"
        and helper_record.get("compile_exit_code") == 0
    )
    end_to_end_block = true_values.get("end_to_end_true", {})
    sleep_only_block = true_values.get("sleep_only_true", {})
    end_to_end_ok = (
        end_to_end_block.get("status") == "measured"
        and len(end_to_end_block.get("raw_samples", [])) == args.true_runs
    )
    sleep_only_ok = (
        sleep_only_block.get("status") == "measured"
        and len(sleep_only_block.get("raw_samples", [])) == args.true_runs
    )
    candidate_records_count = sum(
        1 for record in timed_records if record.get("tool") == "candidate"
    )
    reference_records_count = sum(
        1 for record in timed_records if record.get("tool") == "reference"
    )
    validity = {
        "timed_invocations_expected": expected_timed,
        "timed_invocations_recorded": len(timed_records),
        "candidate_invocations_recorded": candidate_records_count,
        "reference_invocations_recorded": reference_records_count,
        "invocations_per_tool_expected": args.invocations,
        "timed_invocations_with_failure_or_nonzero_exit": len(
            timed_failures
        ),
        "all_timed_invocations_exit_zero_no_timeout_no_failure": (
            len(timed_records) == expected_timed
            and len(timed_failures) == 0
            and candidate_records_count == args.invocations
            and reference_records_count == args.invocations
        ),
        "json_parse_failures": len(parse_failures),
        "all_json_exports_valid": (
            len(parse_failures) == 0
            and len(timed_records) == expected_timed
            and all(
                record.get("reported", {}).get("measurement_count")
                == args.runs_per_invocation
                for record in timed_records
            )
        ),
        "helper_compile_succeeded": helper_compile_succeeded,
        "end_to_end_true_succeeded": end_to_end_ok,
        "sleep_only_true_succeeded": sleep_only_ok,
        "true_values_succeeded": bool(end_to_end_ok and sleep_only_ok),
        "candidate_expected_checks_passed": candidate_checks["all_passed"],
        "reference_expected_checks_passed": reference_checks["all_passed"],
        "binary_expectations_match": (
            candidate_checks["all_passed"]
            and reference_checks["all_passed"]
        ),
        "no_failures": len(failures) == 0,
        "temporary_directory_removed": temporary_directory_removed,
        "reference_source_checkout_unavailable": (
            artifact["reference_identity"].get(
                "reference_source_checkout_unavailable"
            )
            is True
        ),
    }
    validity["measurement_valid"] = bool(
        validity["all_timed_invocations_exit_zero_no_timeout_no_failure"]
        and validity["all_json_exports_valid"]
        and validity["helper_compile_succeeded"]
        and validity["true_values_succeeded"]
        and validity["binary_expectations_match"]
        and validity["no_failures"]
        and validity["temporary_directory_removed"]
    )
    artifact["validity"] = validity
    artifact["measurement_valid"] = validity["measurement_valid"]

    artifact["closure_rule"] = evaluate_closure_rule(
        validity["measurement_valid"],
        tool_stats["candidate"],
        tool_stats["reference"],
    )
    artifact["generated_utc"] = utc_now()
    artifact["harness"] = {
        "script": "bench/sleep002-wall-linux-x86_64.py",
        "start_utc": start_utc,
        "end_utc": artifact["generated_utc"],
        "duration_seconds": time.monotonic() - start_monotonic,
    }
    artifact["failures"] = failures
    artifact["exit_status"] = 0 if validity["measurement_valid"] else 1

    output_path = Path(args.output)
    if output_path.parent and str(output_path.parent):
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(artifact, indent=2) + "\n", encoding="utf-8"
    )
    if not validity["measurement_valid"]:
        sys.stderr.write(
            "sleep002-wall: measurement invalid with "
            f"{len(failures)} failure(s); evidence written to {output_path}\n"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
