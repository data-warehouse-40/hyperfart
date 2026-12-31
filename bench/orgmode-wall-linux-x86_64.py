#!/usr/bin/env python3
"""Record a bounded paired external-wall experiment for export_orgmode.

The script runs the exact `export_orgmode` workload through the hyperfart
candidate and a pinned hyperfine 2.0.0 reference binary.  It records external
wall time with `time.monotonic_ns()` immediately before `os.posix_spawn` and
immediately after `os.wait4`, with stdout and stderr redirected to `/dev/null`,
`setsid=True`, a fresh temporary export path per invocation, a 30 s
per-invocation timeout with `SIGKILL` to the process group, and a 120 s global
deadline.  It runs one discarded warmup invocation per tool per block, then
three sequential blocks of 30 paired samples with alternating order by sample
index.

The script uses only the Python 3 standard library plus the allowlisted local
`bench_common` module.  It asserts preflight identity and structural
completeness rather than a performance threshold, and records the predeclared
F24 closure-rule evaluation without post-hoc changes.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shlex
import shutil
import signal
import sys
import tempfile
import threading
import time
from functools import partial
from pathlib import Path

from bench_common import (
    build_effective_environment,
    collect_host_scoreboard,
    collect_locale_record_scoreboard,
    describe_binary_scoreboard,
    order_for_index,
    order_name,
    read_loadavg,
    require_reference_binary,
    run_command_with_environment as run_command,
    summarize_scoreboard,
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
SIGN_CONVENTION = (
    "candidate minus reference; negative means candidate is lower. "
    "Delta percent is 100 * (candidate mean - reference mean) / reference mean."
)


version_record = partial(version_record_scoreboard, run_command)
describe_binary = partial(describe_binary_scoreboard, run_command, version_record)
collect_host = partial(collect_host_scoreboard, run_command)
collect_locale_record = partial(collect_locale_record_scoreboard, run_command)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run a bounded paired external-wall experiment for the exact "
            "export_orgmode workload and record F24 closure-rule evidence."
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
        default="bench/orgmode-wall-f24-linux-x86_64.json",
        help="Evidence JSON path.",
    )
    parser.add_argument(
        "--blocks",
        type=int,
        default=3,
        help="Independent sequential blocks (default: 3).",
    )
    parser.add_argument(
        "--pairs-per-block",
        type=int,
        default=30,
        help="Paired samples per block (default: 30).",
    )
    parser.add_argument(
        "--warmup-invocations",
        type=int,
        default=1,
        help=(
            "Discarded warmup invocations per tool per block (default: 1)."
        ),
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=30.0,
        help="Per-invocation timeout in seconds (default: 30).",
    )
    parser.add_argument(
        "--global-deadline-seconds",
        type=float,
        default=120.0,
        help="Whole-run time budget in seconds (default: 120).",
    )
    args = parser.parse_args(argv)
    if args.blocks < 1:
        parser.error("--blocks must be at least 1")
    if args.pairs_per_block < 1:
        parser.error("--pairs-per-block must be at least 1")
    if args.warmup_invocations < 0:
        parser.error("--warmup-invocations must be non-negative")
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive")
    if args.global_deadline_seconds <= 0:
        parser.error("--global-deadline-seconds must be positive")
    return args


def orgmode_argv(tool_path: Path, export_path: Path) -> list[str]:
    return [
        str(tool_path),
        "--warmup",
        "0",
        "--runs",
        "1",
        "--style",
        "none",
        "--export-orgmode",
        str(export_path),
        "true",
    ]


def record_failure(
    failures: list[dict],
    stage: str,
    detail: str,
    **fields,
) -> None:
    record = {"stage": stage, "detail": detail}
    record.update(fields)
    failures.append(record)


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


def delta_percent(candidate_mean, reference_mean):
    if candidate_mean is None or reference_mean in (None, 0):
        return None
    return 100.0 * (candidate_mean - reference_mean) / reference_mean


def sign_of(delta):
    if delta is None:
        return None
    if delta < 0:
        return "-"
    if delta > 0:
        return "+"
    return "0"


def paired_summary(values: list[float]) -> dict:
    summary = summarize_scoreboard(values)
    summary["negative_count"] = sum(1 for value in values if value < 0)
    summary["positive_count"] = sum(1 for value in values if value > 0)
    summary["zero_count"] = sum(1 for value in values if value == 0)
    summary["sign_convention"] = (
        "candidate minus reference; negative means candidate is lower"
    )
    return summary


def sensitivity_summary(
    candidate_values: list[float],
    reference_values: list[float],
    candidate_summary: dict,
    reference_summary: dict,
) -> dict:
    if not candidate_values or not reference_values:
        return {"available": False}
    candidate_max = max(candidate_values)
    reference_min = min(reference_values)
    candidate_without_max = list(candidate_values)
    candidate_without_max.remove(candidate_max)
    reference_without_min = list(reference_values)
    reference_without_min.remove(reference_min)
    candidate_mean_without_max = (
        sum(candidate_without_max) / len(candidate_without_max)
        if candidate_without_max
        else None
    )
    reference_mean_without_min = (
        sum(reference_without_min) / len(reference_without_min)
        if reference_without_min
        else None
    )
    candidate_mean = candidate_summary.get("mean")
    reference_mean = reference_summary.get("mean")
    return {
        "available": True,
        "note": (
            "Sensitivity only; these are not replacement results and do not "
            "replace the pooled or per-block means."
        ),
        "candidate_maximum_seconds": candidate_max,
        "candidate_mean_excluding_maximum_seconds": candidate_mean_without_max,
        "candidate_mean_seconds": candidate_mean,
        "reference_mean_seconds": reference_mean,
        "delta_percent_candidate_max_excluded": delta_percent(
            candidate_mean_without_max, reference_mean
        ),
        "reference_minimum_seconds": reference_min,
        "reference_mean_excluding_minimum_seconds": (
            reference_mean_without_min
        ),
        "delta_percent_reference_min_excluded": delta_percent(
            candidate_mean, reference_mean_without_min
        ),
    }


def evaluate_closure_rule(
    measurement_valid: bool,
    pooled_delta: float | None,
    block_deltas: list[float],
    candidate_median: float | None,
    reference_median: float | None,
) -> dict:
    rule1_pooled = pooled_delta is not None and pooled_delta <= 0
    rule1_blocks = sum(1 for value in block_deltas if value <= 0)
    rule1_met = bool(
        measurement_valid
        and rule1_pooled
        and rule1_blocks >= 2
    )
    mixed_signs = any(value < 0 for value in block_deltas) and any(
        value > 0 for value in block_deltas
    )
    rule2_pooled = (
        pooled_delta is not None and 0 < pooled_delta <= 1.0
    )
    rule2_median = (
        candidate_median is not None
        and reference_median is not None
        and candidate_median <= reference_median
    )
    rule2_met = bool(
        measurement_valid
        and rule2_pooled
        and mixed_signs
        and rule2_median
    )
    keep_open_reasons = []
    if measurement_valid:
        if pooled_delta is not None and pooled_delta > 1.0:
            keep_open_reasons.append("pooled_delta_percent_above_plus_1_0")
        if pooled_delta is not None and pooled_delta > 0 and block_deltas and all(
            value > 0 for value in block_deltas
        ):
            keep_open_reasons.append("pooled_delta_positive_and_all_blocks_positive")
        if (
            pooled_delta is not None
            and pooled_delta > 0
            and candidate_median is not None
            and reference_median is not None
            and candidate_median > reference_median
            and not rule2_met
        ):
            keep_open_reasons.append(
                "candidate_median_above_reference_with_pooled_delta_positive"
            )
    close_met = bool(measurement_valid and (rule1_met or rule2_met))
    if not measurement_valid:
        outcome = "measurement_invalid"
    elif close_met and not keep_open_reasons:
        outcome = "close_rule_met"
    else:
        outcome = "keep_open_rule_met"
    return {
        "sign_convention": SIGN_CONVENTION,
        "rule_1": {
            "definition": (
                "Pooled candidate mean wall at or below reference mean "
                "(pooled delta percent <= 0) and at least 2 of 3 block delta "
                "percent values <= 0."
            ),
            "pooled_delta_percent_le_zero": rule1_pooled,
            "blocks_with_delta_percent_le_zero": rule1_blocks,
            "met": rule1_met,
        },
        "rule_2": {
            "definition": (
                "Pooled delta percent positive but at most +1.0%, block signs "
                "mixed (at least one negative and at least one positive), and "
                "candidate median at or below reference median."
            ),
            "pooled_delta_percent_in_0_to_1": rule2_pooled,
            "block_signs_mixed": mixed_signs,
            "candidate_median_at_or_below_reference": rule2_median,
            "met": rule2_met,
        },
        "keep_open_reasons": keep_open_reasons,
        "measurement_valid": measurement_valid,
        "criterion_outcome": outcome,
        "criterion_outcome_note": (
            "The script records the predeclared criterion outcome only; a "
            "close outcome is applied in documentation through the recorded "
            "architect-decision path, not the historical every-run clause."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    require_reference_binary(
        args.reference,
        "orgmode-wall",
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
            "orgmode-wall: this script requires Linux x86_64; observed "
            f"{platform.system()} {platform.machine()}\n"
        )
        return 2

    start_monotonic = time.monotonic()
    start_utc = utc_now()
    deadline = start_monotonic + args.global_deadline_seconds
    failures: list[dict] = []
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
    tmpdir = Path(
        tempfile.mkdtemp(prefix="hyperfart-orgmode-wall-")
    )

    artifact = {
        "schema": 1,
        "kind": "hyperfart-linux-x86_64-orgmode-wall-f24",
        "generated_utc": None,
        "command_line": {
            "argv": [sys.executable, *sys.argv],
            "argv_string": shlex.join([sys.executable, *sys.argv]),
        },
        "parameters": {
            "candidate": args.candidate,
            "reference": args.reference,
            "output": args.output,
            "blocks": args.blocks,
            "pairs_per_block": args.pairs_per_block,
            "warmup_invocations": args.warmup_invocations,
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
        "binary_metadata": {},
        "expected_value_checks": {},
        "reference_identity": {},
        "instrument": {
            "name": "external_wall_monotonic_posix_spawn_wait4",
            "description": (
                "External wall measured with time.monotonic_ns() immediately "
                "before os.posix_spawn and immediately after os.wait4 "
                "returns; wall_seconds = (end_ns - start_ns) / 1e9."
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
                "Within each block, alternate order by sample index: "
                "candidate first on even indexes, reference first on odd "
                "indexes."
            ),
            "warmup_policy": (
                "Discarded warmup invocations per tool per block before the "
                "paired samples."
            ),
            "fixture": (
                "Fresh temporary export path per invocation with no fixed "
                "input fixture: <tool> --warmup 0 --runs 1 --style none "
                "--export-orgmode <temp>/<cand|ref>-<block>-<sample>.org true"
            ),
            "environment_policy": (
                "LC_ALL removed, LC_NUMERIC=C, LANG and other LC_* variables "
                "inherited from the host; original and effective locale are "
                "recorded."
            ),
        },
        "instrument_limits": {
            "measures": "External wall only for the exact export_orgmode workload.",
            "cannot_see": [
                "syscall counts",
                "resident set size",
                "parent instructions",
                "internal tool-reported wall time",
                "behavior on another host, load state, or platform",
            ],
            "controls": [
                "unchanged candidate and pinned reference binary identity",
                "paired sample order alternates by sample index",
                "fresh temporary export path per invocation",
                "stdout and stderr redirected to /dev/null",
                "per-invocation timeout and global deadline",
                "script-owned temporary directory removed in finally",
            ],
            "scope_note": (
                "This experiment measures external wall only and makes no "
                "syscall-count, RSS, or parent-instruction claim. Accepted "
                "limits F15, F16, and F17 are unchanged, and no canonical "
                "scoreboard, accuracy, differential, or baseline artifact is "
                "refreshed."
            ),
        },
        "workload": {
            "id": "export_orgmode",
            "argv_template": [
                "<tool path>",
                "--warmup",
                "0",
                "--runs",
                "1",
                "--style",
                "none",
                "--export-orgmode",
                "<temp>/<cand|ref>-<block>-<sample>.org",
                "true",
            ],
            "export_suffix": ".org",
            "description": "One direct run of true with org-mode export.",
        },
        "blocks": [],
        "block_delta_percent": {},
        "pooled_summary": {},
        "sensitivity": {},
        "closure_rule": {},
        "validity": {},
        "measurement_valid": False,
        "failures": failures,
        "temporary_directory": str(tmpdir),
        "temporary_directory_removed": None,
        "exit_status": None,
    }

    blocks = artifact["blocks"]
    pooled_candidate: list[float] = []
    pooled_reference: list[float] = []
    pooled_differences: list[float] = []
    block_deltas: list[float | None] = []

    try:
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
                "checkout is unavailable and the scoreboard provenance rules "
                "are not modified."
            ),
        }

        preflight_ok = (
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

        if preflight_ok:
            for block_index in range(1, args.blocks + 1):
                load_before = read_loadavg()
                warmup_records = []
                for warmup_index in range(args.warmup_invocations):
                    for tool_label in ("candidate", "reference"):
                        prefix = "cand" if tool_label == "candidate" else "ref"
                        export_path = (
                            tmpdir
                            / f"{prefix}-warmup-{block_index}-{warmup_index}.org"
                        )
                        invocation = run_invocation(
                            orgmode_argv(tool_paths[tool_label], export_path),
                            args.timeout_seconds,
                            effective_environment,
                            deadline,
                        )
                        record = {
                            "block_index": block_index,
                            "warmup_index": warmup_index,
                            "tool": tool_label,
                            "discarded": True,
                            "export_path": str(export_path),
                        }
                        record.update(invocation)
                        warmup_records.append(record)
                        if invocation.get("failure"):
                            record_failure(
                                failures,
                                "warmup",
                                invocation.get("failure_detail")
                                or "warmup invocation failed",
                                block_index=block_index,
                                sample_index=None,
                                tool=tool_label,
                                invocation=record,
                            )

                block_raw_samples = []
                candidate_records = []
                reference_records = []
                for sample_index in range(args.pairs_per_block):
                    order = order_for_index(sample_index)
                    for tool_label in order:
                        prefix = "cand" if tool_label == "candidate" else "ref"
                        export_path = (
                            tmpdir
                            / f"{prefix}-{block_index}-{sample_index}.org"
                        )
                        invocation = run_invocation(
                            orgmode_argv(tool_paths[tool_label], export_path),
                            args.timeout_seconds,
                            effective_environment,
                            deadline,
                        )
                        record = {
                            "block_index": block_index,
                            "sample_index": sample_index,
                            "tool": tool_label,
                            "order": list(order),
                            "order_name": order_name(order),
                            "export_path": str(export_path),
                        }
                        record.update(invocation)
                        block_raw_samples.append(record)
                        if tool_label == "candidate":
                            candidate_records.append(record)
                        else:
                            reference_records.append(record)
                        if invocation.get("failure"):
                            record_failure(
                                failures,
                                "measurement",
                                invocation.get("failure_detail")
                                or "timed invocation failed",
                                block_index=block_index,
                                sample_index=sample_index,
                                tool=tool_label,
                                invocation=record,
                            )

                load_after = read_loadavg()
                candidate_by_index = {
                    record["sample_index"]: record
                    for record in candidate_records
                }
                reference_by_index = {
                    record["sample_index"]: record
                    for record in reference_records
                }
                paired_records = []
                block_differences = []
                for sample_index in range(args.pairs_per_block):
                    candidate_record = candidate_by_index.get(sample_index)
                    reference_record = reference_by_index.get(sample_index)
                    difference = None
                    if (
                        candidate_record is not None
                        and reference_record is not None
                        and candidate_record.get("wall_seconds") is not None
                        and reference_record.get("wall_seconds") is not None
                    ):
                        difference = (
                            candidate_record["wall_seconds"]
                            - reference_record["wall_seconds"]
                        )
                        block_differences.append(difference)
                    paired_records.append(
                        {
                            "sample_index": sample_index,
                            "candidate_minus_reference_seconds": difference,
                        }
                    )

                candidate_values = [
                    record["wall_seconds"]
                    for record in candidate_records
                    if record.get("wall_seconds") is not None
                ]
                reference_values = [
                    record["wall_seconds"]
                    for record in reference_records
                    if record.get("wall_seconds") is not None
                ]
                candidate_summary = summarize_scoreboard(candidate_values)
                reference_summary = summarize_scoreboard(reference_values)
                block_delta = delta_percent(
                    candidate_summary.get("mean"),
                    reference_summary.get("mean"),
                )
                block_deltas.append(block_delta)
                pooled_candidate.extend(candidate_values)
                pooled_reference.extend(reference_values)
                pooled_differences.extend(block_differences)
                blocks.append(
                    {
                        "block_index": block_index,
                        "loadavg_before": load_before,
                        "loadavg_after": load_after,
                        "warmup_invocations": warmup_records,
                        "raw_samples": block_raw_samples,
                        "sample_counts": {
                            "candidate": len(candidate_records),
                            "reference": len(reference_records),
                            "pairs_with_both_walls": len(block_differences),
                        },
                        "candidate": candidate_summary,
                        "reference": reference_summary,
                        "delta_percent": block_delta,
                        "sign": sign_of(block_delta),
                        "paired_differences": paired_records,
                        "paired_difference_summary": paired_summary(
                            block_differences
                        ),
                    }
                )
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    temporary_directory_removed = not tmpdir.exists()
    artifact["temporary_directory_removed"] = temporary_directory_removed
    host["loadavg_after_run"] = read_loadavg()
    artifact["host"] = host

    candidate_pooled_summary = summarize_scoreboard(pooled_candidate)
    reference_pooled_summary = summarize_scoreboard(pooled_reference)
    pooled_delta = delta_percent(
        candidate_pooled_summary.get("mean"),
        reference_pooled_summary.get("mean"),
    )
    artifact["pooled_summary"] = {
        "sign_convention": SIGN_CONVENTION,
        "candidate": candidate_pooled_summary,
        "reference": reference_pooled_summary,
        "delta_percent": pooled_delta,
        "sign": sign_of(pooled_delta),
        "paired_difference_summary": paired_summary(pooled_differences),
        "paired_difference_definition": (
            "candidate wall minus reference wall at matching block and sample "
            "index; negative means candidate is lower"
        ),
    }
    artifact["sensitivity"] = sensitivity_summary(
        pooled_candidate,
        pooled_reference,
        candidate_pooled_summary,
        reference_pooled_summary,
    )

    numeric_block_deltas = [
        value for value in block_deltas if value is not None
    ]
    block_delta_summary = summarize_scoreboard(numeric_block_deltas)
    artifact["block_delta_percent"] = {
        "block_delta_percent_list": block_deltas,
        "block_signs": [sign_of(value) for value in block_deltas],
        "summary": block_delta_summary,
        "stdev_divisor_note": (
            "Sample standard deviation uses divisor n - 1; with three block "
            "delta percent values the divisor is 2."
        ),
    }

    timed_records = [
        record
        for block in blocks
        for record in block["raw_samples"]
    ]
    warmup_records = [
        record
        for block in blocks
        for record in block["warmup_invocations"]
    ]
    timed_failures = [
        record
        for record in timed_records
        if record.get("failure")
        or record.get("timed_out")
        or record.get("exit_code") != 0
    ]
    expected_timed = args.blocks * args.pairs_per_block * 2
    blocks_complete = (
        len(blocks) == args.blocks
        and all(
            block["sample_counts"]["candidate"] == args.pairs_per_block
            and block["sample_counts"]["reference"] == args.pairs_per_block
            and block["sample_counts"]["pairs_with_both_walls"]
            == args.pairs_per_block
            for block in blocks
        )
    )
    candidate_checks = artifact["expected_value_checks"].get(
        "candidate", {"all_passed": False}
    )
    reference_checks = artifact["expected_value_checks"].get(
        "reference", {"all_passed": False}
    )
    validity = {
        "blocks_expected": args.blocks,
        "blocks_completed": len(blocks),
        "pairs_per_block_expected": args.pairs_per_block,
        "blocks_complete": blocks_complete,
        "timed_invocations_expected": expected_timed,
        "timed_invocations_recorded": len(timed_records),
        "timed_invocations_with_failure_or_nonzero_exit": len(timed_failures),
        "all_timed_invocations_exit_zero_no_timeout_no_failure": (
            len(timed_records) == expected_timed and not timed_failures
        ),
        "warmup_invocations_recorded": len(warmup_records),
        "no_timeout": not any(
            record.get("timed_out")
            for record in timed_records + warmup_records
        ),
        "no_failures": len(failures) == 0,
        "candidate_expected_checks_passed": candidate_checks["all_passed"],
        "reference_expected_checks_passed": reference_checks["all_passed"],
        "binary_expectations_match": (
            candidate_checks["all_passed"] and reference_checks["all_passed"]
        ),
        "temporary_directory_removed": temporary_directory_removed,
        "reference_source_checkout_unavailable": (
            artifact["reference_identity"].get(
                "reference_source_checkout_unavailable"
            )
            is True
        ),
    }
    validity["measurement_valid"] = bool(
        validity["blocks_complete"]
        and validity["all_timed_invocations_exit_zero_no_timeout_no_failure"]
        and validity["no_timeout"]
        and validity["no_failures"]
        and validity["binary_expectations_match"]
        and validity["temporary_directory_removed"]
    )
    artifact["validity"] = validity
    artifact["measurement_valid"] = validity["measurement_valid"]

    artifact["closure_rule"] = evaluate_closure_rule(
        validity["measurement_valid"],
        pooled_delta,
        numeric_block_deltas,
        candidate_pooled_summary.get("median"),
        reference_pooled_summary.get("median"),
    )
    artifact["generated_utc"] = utc_now()
    artifact["harness"] = {
        "script": "bench/orgmode-wall-linux-x86_64.py",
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
            "orgmode-wall: measurement invalid with "
            f"{len(failures)} failure(s); evidence written to {output_path}\n"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
