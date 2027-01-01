"""Shared helpers for the Linux x86_64 bench measurement scripts."""

from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import platform
import re
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE_SCRIPT = REPO_ROOT / "bench" / "baseline-linux-x86_64.py"
STABLE_REFERENCE_PATH = (
    REPO_ROOT / "reference/hyperfine-2.0.0/target/release/hyperfine"
)
DEFAULT_REFERENCE = str(STABLE_REFERENCE_PATH)
REFERENCE_SHA256 = "81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf"
REFERENCE_SIZE_BYTES = 1390536
REFERENCE_VERSION = "hyperfine 2.0.0"
REFERENCE_PIN = "c5161524980522320c7d3425e714cc0965a869a5"
REFERENCE_BUILD_COMMAND = "cargo +1.99.1 build --release --locked"
REFERENCE_TOOLCHAIN = (
    "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
)
REFERENCE_REBUILD_DOC = "docs/hyperfine-parity-plan.md"

LOCALE_VARIABLES = (
    "LANG",
    "LC_ALL",
    "LC_NUMERIC",
    "LC_CTYPE",
    "LC_COLLATE",
    "LC_TIME",
    "LC_MONETARY",
    "LC_MESSAGES",
    "LC_PAPER",
    "LC_NAME",
    "LC_ADDRESS",
    "LC_TELEPHONE",
    "LC_MEASUREMENT",
    "LC_IDENTIFICATION",
)


def utc_now() -> str:
    return (
        datetime.datetime.now(datetime.timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_stripped_state(file_output: str) -> str:
    lowered = file_output.lower()
    if "not stripped" in lowered:
        return "not stripped"
    if "stripped" in lowered:
        return "stripped"
    return "unknown"


def locale_snapshot(environment: dict[str, str]) -> dict:
    return {
        name: {"present": name in environment, "value": environment.get(name)}
        for name in LOCALE_VARIABLES
    }


def build_effective_environment(original: dict[str, str]) -> dict[str, str]:
    environment = dict(original)
    environment.pop("LC_ALL", None)
    environment["LC_NUMERIC"] = "C"
    return environment


def order_for_index(index: int) -> list[str]:
    if index % 2 == 0:
        return ["candidate", "reference"]
    return ["reference", "candidate"]


def order_name(order: list[str]) -> str:
    return "candidate_first" if order[0] == "candidate" else "reference_first"


def parse_elapsed(raw: str) -> float:
    parts = raw.strip().split(":")
    if len(parts) == 2:
        minutes, seconds = parts
        return int(minutes) * 60.0 + float(seconds)
    if len(parts) == 3:
        hours, minutes, seconds = parts
        return int(hours) * 3600.0 + int(minutes) * 60.0 + float(seconds)
    raise ValueError(f"unrecognized elapsed time format: {raw!r}")


def parse_perf_stderr(text: str) -> dict:
    warnings: list[str] = []
    json_errors: list[str] = []
    events: dict[str, dict] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if not line.startswith("{"):
            warnings.append(raw_line.rstrip("\n"))
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            json_errors.append(f"JSON decode error: {exc}: {line[:200]}")
            continue
        if not isinstance(obj, dict):
            json_errors.append(f"JSON line is not an object: {line[:200]}")
            continue
        event = obj.get("event")
        counter_value = obj.get("counter-value")
        if not isinstance(event, str) or counter_value is None:
            json_errors.append(
                f"JSON line lacks event or counter-value: {line[:200]}"
            )
            continue
        if event in events:
            json_errors.append(f"duplicate perf event line: {event}")
            continue
        events[event] = obj
    return {
        "events": events,
        "json_errors": json_errors,
        "non_json_lines": warnings,
    }


def _extract_time_fields(text: str, patterns: dict[str, str]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in text.splitlines():
        for name, pattern in patterns.items():
            if name in fields:
                continue
            match = re.match(pattern, line)
            if match:
                fields[name] = match.group(1).strip()
    missing = [name for name in patterns if name not in fields]
    if missing:
        raise ValueError(
            "time report missing field(s): " + ", ".join(sorted(missing))
        )
    return fields


def parse_time_report_scoreboard(text: str) -> dict:
    patterns = {
        "user_seconds": r"^\s*User time \(seconds\):\s*([0-9.+-eE]+)\s*$",
        "system_seconds": r"^\s*System time \(seconds\):\s*([0-9.+-eE]+)\s*$",
        "elapsed_raw": (
            r"^\s*Elapsed \(wall clock\) time \(h:mm:ss or m:ss\):\s*(\S+)\s*$"
        ),
        "max_rss_kib": r"^\s*Maximum resident set size \(kbytes\):\s*(\d+)\s*$",
        "major_faults": (
            r"^\s*Major \(requiring I/O\) page faults:\s*(\d+)\s*$"
        ),
        "minor_faults": (
            r"^\s*Minor \(reclaiming a frame\) page faults:\s*(\d+)\s*$"
        ),
        "voluntary_context_switches": (
            r"^\s*Voluntary context switches:\s*(\d+)\s*$"
        ),
        "involuntary_context_switches": (
            r"^\s*Involuntary context switches:\s*(\d+)\s*$"
        ),
        "file_system_inputs": r"^\s*File system inputs:\s*(\d+)\s*$",
        "file_system_outputs": r"^\s*File system outputs:\s*(\d+)\s*$",
        "exit_status": r"^\s*Exit status:\s*(-?\d+)\s*$",
    }
    fields = _extract_time_fields(text, patterns)
    return {
        "user_seconds": float(fields["user_seconds"]),
        "system_seconds": float(fields["system_seconds"]),
        "elapsed_raw": fields["elapsed_raw"],
        "elapsed_seconds": parse_elapsed(fields["elapsed_raw"]),
        "max_rss_kib": int(fields["max_rss_kib"]),
        "max_rss_bytes": int(fields["max_rss_kib"]) * 1024,
        "major_faults": int(fields["major_faults"]),
        "minor_faults": int(fields["minor_faults"]),
        "voluntary_context_switches": int(
            fields["voluntary_context_switches"]
        ),
        "involuntary_context_switches": int(
            fields["involuntary_context_switches"]
        ),
        "file_system_inputs": int(fields["file_system_inputs"]),
        "file_system_outputs": int(fields["file_system_outputs"]),
        "exit_status": int(fields["exit_status"]),
    }


def parse_time_report_tool_overhead(text: str) -> dict:
    patterns = {
        "user_seconds": r"^\s*User time \(seconds\):\s*([0-9.+-eE]+)\s*$",
        "system_seconds": r"^\s*System time \(seconds\):\s*([0-9.+-eE]+)\s*$",
        "elapsed_raw": (
            r"^\s*Elapsed \(wall clock\) time \(h:mm:ss or m:ss\):\s*(\S+)\s*$"
        ),
        "max_rss_kib": r"^\s*Maximum resident set size \(kbytes\):\s*(\d+)\s*$",
        "exit_status": r"^\s*Exit status:\s*(-?\d+)\s*$",
    }
    fields = _extract_time_fields(text, patterns)
    return {
        "user_seconds": float(fields["user_seconds"]),
        "system_seconds": float(fields["system_seconds"]),
        "elapsed_raw": fields["elapsed_raw"],
        "elapsed_seconds": parse_elapsed(fields["elapsed_raw"]),
        "max_rss_kib": int(fields["max_rss_kib"]),
        "max_rss_bytes": int(fields["max_rss_kib"]) * 1024,
        "exit_status": int(fields["exit_status"]),
    }


WORKLOAD_METRICS_LIST = (
    "time_wall_clock,time_cpu,time_user,time_system,memory_peak_resident"
)


def workload_argv(
    tool_path: Path,
    workload: dict,
    csv_path: Path | None,
) -> list[str]:
    args = list(workload["args"])
    command = args[-1:]
    leading = args[:-1]
    argv = [str(tool_path), "--style", "none", "--metrics", WORKLOAD_METRICS_LIST]
    argv.extend(leading)
    if csv_path is not None:
        argv.extend(["--export-csv", str(csv_path)])
    argv.extend(command)
    return argv


def parse_os_release() -> dict | None:
    try:
        lines = Path("/etc/os-release").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    values = {}
    for line in lines:
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def summarize_accuracy(values: list[float | int | None]) -> dict:
    clean = [float(value) for value in values if value is not None]
    count = len(clean)
    result = {
        "count": count,
        "n": count,
        "mean": statistics.fmean(clean) if count else None,
        "median": statistics.median(clean) if count else None,
        "stdev": statistics.stdev(clean) if count >= 2 else None,
        "variance": statistics.variance(clean) if count >= 2 else None,
        "stdev_definition": "sample standard deviation, divisor n - 1",
        "variance_definition": "sample variance, divisor n - 1",
        "min": min(clean) if count else None,
        "max": max(clean) if count else None,
        "range": (max(clean) - min(clean)) if count else None,
    }
    if count < 2:
        result["variance_note"] = (
            "null because fewer than 2 numeric samples; sample variance "
            "requires n - 1 > 0"
        )
    return result


def summarize_scoreboard(values: list[float | int | None]) -> dict:
    clean = [float(value) for value in values if value is not None]
    count = len(clean)
    result = {
        "count": count,
        "n": count,
        "mean": statistics.fmean(clean) if count else None,
        "median": statistics.median(clean) if count else None,
        "stdev": statistics.stdev(clean) if count >= 2 else None,
        "stdev_definition": "sample standard deviation, divisor n - 1",
        "min": min(clean) if count else None,
        "max": max(clean) if count else None,
        "range": (max(clean) - min(clean)) if count else None,
    }
    if count < 2:
        result["stdev_note"] = (
            "null because fewer than 2 numeric samples; sample standard "
            "deviation requires n - 1 > 0"
        )
    return result


def summarize_shell_cpu(values: list[float | None]) -> dict:
    clean = [float(value) for value in values if value is not None]
    n = len(clean)
    result = {
        "n": n,
        "mean": statistics.fmean(clean) if n else None,
        "median": statistics.median(clean) if n else None,
        "stdev": statistics.stdev(clean) if n >= 2 else None,
        "stdev_definition": "sample standard deviation, divisor n - 1",
        "min": min(clean) if n else None,
        "max": max(clean) if n else None,
    }
    if n < 2:
        result["stdev_note"] = (
            "null because fewer than 2 numeric samples; sample standard "
            "deviation requires n - 1 > 0"
        )
    return result


def summarize_baseline(values: list[float | int | None]) -> dict:
    clean = [value for value in values if value is not None]
    n = len(clean)
    result = {
        "n": n,
        "mean": statistics.fmean(clean) if n else None,
        "median": statistics.median(clean) if n else None,
        "stdev": statistics.stdev(clean) if n >= 2 else None,
        "stdev_definition": "sample standard deviation, divisor n - 1",
        "min": min(clean) if n else None,
        "max": max(clean) if n else None,
    }
    if n < 2:
        result["stdev_note"] = (
            "null because fewer than 2 numeric samples; sample standard "
            "deviation requires n - 1 > 0"
        )
    return result


def summarize_metrics_scoreboard(
    records: list[dict],
    metrics: dict[str, str],
    extractor=None,
) -> dict:
    result = {}
    for metric, unit in metrics.items():
        if extractor is None:
            values = [record.get(metric) for record in records]
        else:
            values = [extractor(record, metric) for record in records]
        summary = summarize_scoreboard(values)
        summary["unit"] = unit
        result[metric] = summary
    return result


def summarize_metrics_tool_overhead(
    records: list[dict], metrics: dict[str, str], extractor=None
) -> dict:
    result = {}
    for metric, unit in metrics.items():
        if extractor is None:
            values = [record.get(metric) for record in records]
        else:
            values = [extractor(record, metric) for record in records]
        summary = summarize_baseline(values)
        summary["unit"] = unit
        result[metric] = summary
    return result


def summarize_metrics_shell_cpu(
    records: list[dict], metrics: dict[str, str]
) -> dict:
    result = {}
    for metric, unit in metrics.items():
        values = [
            record.get("summary_values", {}).get(metric)
            for record in records
        ]
        summary = summarize_shell_cpu(values)
        summary["unit"] = unit
        result[metric] = summary
    return result


def record_failure_accuracy(
    failures: list[dict],
    phase: str,
    case: str | None,
    tool: str | None,
    index: int | None,
    detail: str,
    invocation: dict | None = None,
) -> None:
    failures.append(
        {
            "phase": phase,
            "case": case,
            "tool": tool,
            "index": index,
            "timed_out": invocation.get("timed_out") if invocation else None,
            "exit_code": invocation.get("exit_code") if invocation else None,
            "failure_detail": detail,
        }
    )


def record_failure_scoreboard(
    failures: list[dict],
    phase: str,
    tool: str | None,
    workload_id: str | None,
    index: int | None,
    detail: str,
    invocation: dict | None = None,
) -> None:
    failures.append(
        {
            "phase": phase,
            "tool": tool,
            "workload": workload_id,
            "index": index,
            "timed_out": invocation.get("timed_out") if invocation else None,
            "exit_code": invocation.get("exit_code") if invocation else None,
            "failure_detail": detail,
        }
    )


def _record_failure_block(
    failures: list[dict],
    block: str,
    tool: str,
    index: int | None,
    detail: str,
    invocation: dict | None,
) -> None:
    failures.append(
        {
            "phase": block,
            "tool": tool,
            "index": index,
            "timed_out": invocation.get("timed_out") if invocation else None,
            "exit_code": invocation.get("exit_code") if invocation else None,
            "failure_detail": detail,
        }
    )


def record_failure_block(
    failures: list[dict],
    block: str,
    tool: str,
    index: int | None,
    detail: str,
    invocation: dict | None = None,
) -> None:
    _record_failure_block(failures, block, tool, index, detail, invocation)


def record_failure_block_tool_overhead(
    failures: list[dict],
    block: str,
    tool: str,
    index: int,
    detail: str,
    invocation: dict | None = None,
) -> None:
    _record_failure_block(failures, block, tool, index, detail, invocation)


def run_command_accuracy(
    argv: list[str],
    timeout: float = 30.0,
    environment: dict[str, str] | None = None,
) -> dict:
    try:
        completed = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=environment,
        )
        return {
            "command": argv,
            "command_string": shlex.join(argv),
            "exit_code": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
    except FileNotFoundError as exc:
        return {
            "command": argv,
            "command_string": shlex.join(argv),
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": f"command not found: {exc}",
        }
    except subprocess.TimeoutExpired:
        return {
            "command": argv,
            "command_string": shlex.join(argv),
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": f"command timed out after {timeout} seconds",
        }
    except OSError as exc:
        return {
            "command": argv,
            "command_string": shlex.join(argv),
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": str(exc),
        }


def run_command_with_environment(
    argv: list[str],
    timeout: float = 15.0,
    environment: dict[str, str] | None = None,
) -> dict:
    try:
        completed = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=environment,
        )
        return {
            "command": argv,
            "exit_code": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
    except FileNotFoundError as exc:
        return {
            "command": argv,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": f"command not found: {exc}",
        }
    except subprocess.TimeoutExpired:
        return {
            "command": argv,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": f"command timed out after {timeout} seconds",
        }
    except OSError as exc:
        return {
            "command": argv,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": str(exc),
        }


def run_command(argv: list[str], timeout: float = 15.0) -> dict:
    """Run a short read-only system command and capture its result."""
    try:
        completed = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "command": argv,
            "exit_code": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
    except FileNotFoundError as exc:
        return {
            "command": argv,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": f"command not found: {exc}",
        }
    except subprocess.TimeoutExpired:
        return {
            "command": argv,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": f"command timed out after {timeout} seconds",
        }
    except OSError as exc:
        return {
            "command": argv,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": str(exc),
        }


def instrument_description_baseline(args: argparse.Namespace) -> dict:
    return {
        "timestamp_source": (
            "time.monotonic_ns() read immediately before os.posix_spawn and "
            "immediately after os.wait4 returns; wall_seconds is the "
            "difference divided by 1e9."
        ),
        "process_calls": (
            "os.posix_spawn(tool_path, argv, environment, file_actions=..., "
            "setsid=True) with stdout and stderr duplicated to /dev/null; "
            "os.wait4(pid, 0) retried on InterruptedError."
        ),
        "resource_calls": (
            "wait4 rusage fields ru_utime and ru_stime in seconds; Linux "
            "ru_maxrss in KiB multiplied by 1024 to bytes."
        ),
        "summary_calls": (
            "statistics.fmean, statistics.median, statistics.stdev (sample "
            "standard deviation, divisor n - 1), min, and max."
        ),
        "units": {
            "wall_seconds": "seconds",
            "user_seconds": "seconds",
            "system_seconds": "seconds",
            "peak_rss_bytes": "bytes",
            "ru_maxrss_kib": "KiB",
            "wall_ns": "nanoseconds",
        },
        "timeout_handling": (
            f"A daemon threading.Timer started after spawn sends SIGKILL to the "
            f"child process group (os.killpg(pid, SIGKILL); the child runs in "
            f"its own session from setsid=True) after the per-invocation "
            f"timeout of {args.timeout_seconds} seconds. wait4 still reaps the "
            f"child and the invocation records timed_out and failure fields. "
            f"The global time budget is {args.max_total_seconds} seconds."
        ),
        "stdout_stderr_policy": (
            "Timed and warmup invocations redirect tool stdout and stderr to "
            "/dev/null so output handling does not dominate the measurement. "
            "The CSV observation invocations write the requested CSV export "
            "file and redirect stdout and stderr to /dev/null."
        ),
        "sampling": {
            "samples_per_workload_per_tool": args.samples,
            "warmup_invocations_per_workload_per_tool": args.warmup_invocations,
            "interleaving_policy": (
                "Alternating by sample index: candidate-first for even sample "
                "indexes and reference-first for odd sample indexes; warmup "
                "invocations use the same alternating order."
            ),
            "timeout_seconds": args.timeout_seconds,
            "max_total_seconds": args.max_total_seconds,
        },
        "wait4_cpu_and_memory_semantics": (
            "wait4 CPU totals include CPU used by benchmark children that the "
            "tool reaped, so this measurement cannot separate tool-only CPU "
            "from child CPU, especially in shell mode. Peak RSS is the tool "
            "process's ru_maxrss, not a separate measurement of descendant "
            "peak RSS."
        ),
        "peak_rss_inherited_parent_floor": (
            "On Linux the spawned tool's ru_maxrss includes pages inherited "
            "from the spawning Python process before exec. When the inherited "
            "resident set is larger than the tool's own peak, the recorded "
            "peak_rss_bytes is the parent's resident floor and cannot resolve "
            "tool-specific peak RSS differences. The host section records the "
            "measurement process VmRSS and VmHWM for comparison."
        ),
        "wall_time_semantics": (
            "Wall time includes Python spawn and wait overhead and tool "
            "startup; differences near that overhead cannot be resolved by "
            "this instrument."
        ),
        "hardware_counters": (
            "The measurement reads no hardware counters or instruction counts."
        ),
        "host_conditions": (
            "The host is shared. Load average and readable CPU frequency are "
            "recorded, and no CPU governor, frequency, perf_event_paranoid, or "
            "cache state is changed."
        ),
        "page_cache": (
            "Page cache is warm after the discarded warmup invocations. "
            "drop_caches is not used because it requires privilege and would "
            "change the system state."
        ),
        "platform_scope": (
            "No macOS host or macOS reference binary is available; no macOS "
            "result is claimed. Windows and hardware-counter measurements are "
            "out of scope."
        ),
        "resolution_limit": (
            "Small workloads such as true approach process and scheduler "
            "resolution; dispersion is reported rather than treating a single "
            "run as a claim."
        ),
    }


def instrument_description_shell_cpu(
    derived_child_label: str, args: argparse.Namespace
) -> dict:
    return {
        "external_cpu_instrument": (
            "time.monotonic_ns() before os.posix_spawn and after os.wait4; "
            "wait4 rusage ru_utime and ru_stime in seconds; Linux ru_maxrss "
            "in KiB converted to bytes. stdout and stderr are redirected to "
            "/dev/null. The invocation appends --export-csv <fresh temp "
            "path> and uses the existing tool-overhead workload argument "
            "construction."
        ),
        "parent_cpu_instrument": (
            "perf stat -j --no-inherit -e task-clock:u,cycles:u,"
            "instructions:u <tool workload argv>. perf stderr is captured to "
            "a temporary file, stdout is /dev/null. Only JSON lines are "
            "parsed; non-JSON warning lines are recorded separately. Exactly "
            "the three expected events are required, task-clock msec is "
            "converted to seconds, and the invocation must exit 0. "
            "--no-inherit reports parent-only user-space counters and "
            "excludes waited descendants."
        ),
        "derived_child_cpu_definition": (
            "external wait4 total CPU minus parent perf task-clock, computed "
            "per sample across the two separate invocations and left "
            "unclamped."
        ),
        "derived_child_cpu_label": derived_child_label,
        "locale_control": (
            "The measured environment removes LC_ALL if present and sets "
            "LC_NUMERIC=C while keeping LANG and other locale variables "
            "inherited. The locale control measures 70 direct /bin/sh spawns "
            "(50 -c '' plus 20 -c true) under inherited locale, "
            "LC_NUMERIC=C alone, and LC_ALL=C."
        ),
        "controls": {
            "busy_grandchild": (
                "A direct Python child forks and waits for a busy grandchild "
                "of about 0.15 s; external wait4 CPU includes the grandchild "
                "while perf stat --no-inherit task-clock stays parent-only."
            ),
            "no_child_debug": (
                "Candidate --debug-mode --runs 50 --style none 'sleep 0.001' "
                "launches no child; external wait4 CPU and parent perf "
                "task-clock must agree within sub-millisecond resolution."
            ),
        },
        "sampling": {
            "samples_per_workload_per_tool": args.samples,
            "interleaving_policy": (
                "Alternating by sample index: candidate-first on even sample "
                "indexes and reference-first on odd sample indexes."
            ),
            "invocations_per_sample": 2,
            "timeout_seconds": args.timeout_seconds,
            "max_total_seconds": args.max_total_seconds,
        },
        "confounder_control": (
            "The measured environment and binaries are unchanged across "
            "workloads; load averages before and after each workload and at "
            "host capture are recorded. No CPU governor, frequency, "
            "perf_event_paranoid, or cache state is changed. drop_caches is "
            "not used and taskset is not used."
        ),
        "instrument_limits": [
            "External wait4 CPU of the tool process includes CPU used by "
            "waited shell and benchmark descendants, verified by the "
            "busy-grandchild control, so unseparated external total CPU "
            "cannot attribute tool CPU.",
            "Parent perf task-clock includes scheduling and syscall time, is "
            "quantized by the perf output resolution (0.001 ms in msec JSON), "
            "and excludes descendants; cycles and instructions are parent "
            "user-space counters without call graphs.",
            "Derived child CPU spans two instruments and two separate "
            "invocations per sample; it is an estimate of shell/child CPU, "
            "includes accounting mismatch and timer granularity, and is not "
            "clamped.",
            "CSV export work is included in parent tool CPU because both "
            "invocations append --export-csv with fresh temporary paths.",
            "The host is shared; load averages are recorded but no CPU "
            "affinity or frequency control is applied.",
            "The result applies only to the recorded workloads, host, locale, "
            "and invocation definition; no general superiority claim is made.",
            "Linux x86_64 only; no macOS or Windows result is claimed.",
            "Shell-mode derived child CPU is not directly observed by a "
            "single instrument; its accuracy is bounded by the difference "
            "between wait4 descendant-inclusive CPU and perf parent-only "
            "task-clock.",
        ],
        "stdout_stderr_policy": (
            "External tool stdout and stderr are /dev/null. perf invocation "
            "stdout is /dev/null and stderr is captured for JSON parsing and "
            "non-JSON warning records."
        ),
    }


def instrument_description_tool_overhead(
    gnu_time_path: str,
    min_spawner_floor_runs: int,
    residual_label: str,
    shell_non_separable_reason: str,
    args: argparse.Namespace,
) -> dict:
    return {
        "external_cpu_instrument": (
            "time.monotonic_ns() before os.posix_spawn and after os.wait4; "
            "wait4 rusage ru_utime and ru_stime in seconds; Linux ru_maxrss "
            "in KiB converted to bytes. The same invocation writes a CSV file "
            "through the tool's --export-csv option and the script parses the "
            "single CSV row with csv.DictReader."
        ),
        "tool_process_rss_instrument": (
            f"{gnu_time_path} -o <temp-report> -v <tool> <same args>; the "
            "script parses Maximum resident set size (kbytes), Exit status, "
            "User time, System time, and Elapsed, then converts KiB to bytes. "
            "The second invocation uses a different temporary CSV path."
        ),
        "spawner_floor": (
            f"The {gnu_time_path} parent's own peak RSS floor is measured with "
            f"at least {min_spawner_floor_runs} runs of "
            f"{gnu_time_path} -o <temp-report> -v /bin/true before the "
            "workloads. A tool-process peak RSS value near that floor is not "
            "resolvable."
        ),
        "instrument_limits": [
            "The /usr/bin/time parent sets an inherited-parent RSS floor; "
            "tool-process peak RSS near that floor is not resolvable.",
            "Tool-process peak RSS from /usr/bin/time is not a measurement of "
            "descendant peak RSS and does not claim that tool-process RSS "
            "equals child memory.",
            "Tool-reported memory_peak_resident_mean from the tool CSV is a "
            "separate quantity from /usr/bin/time tool-process peak RSS.",
            "External wait4 CPU totals are distinct from the tool-reported "
            "child CPU means; wait4 totals include CPU used by reaped "
            "benchmark children and kernel accounting.",
            "The direct-mode residual is an estimate that includes tool CPU, "
            "CSV export work in the measured invocation, process spawn/exec "
            "and kernel accounting not represented in recorded child rusage, "
            "and timer granularity.",
            "Residuals are not clamped; negative residuals are recorded as "
            "observed and can arise from timer granularity and attribution "
            "differences.",
            "Shell-mode tool-only CPU is not measured or claimed because 50 "
            "shell-calibration launches and calibrated startup subtraction "
            "are excluded from recorded CSV means.",
            "No hardware counters or instruction counts are read.",
            "The host is shared; load averages and readable CPU frequency are "
            "recorded, and no CPU governor, frequency, perf_event_paranoid, "
            "or cache state is changed. drop_caches is not used.",
            "Linux x86_64 only; no macOS or Windows result is claimed.",
        ],
        "sampling": {
            "samples_per_workload_per_tool": args.samples,
            "interleaving_policy": (
                "Alternating by sample index: candidate-first on even sample "
                "indexes and reference-first on odd sample indexes."
            ),
            "invocations_per_sample": 2,
            "timeout_seconds": args.timeout_seconds,
            "max_total_seconds": args.max_total_seconds,
        },
        "direct_residual_label": residual_label,
        "shell_mode_tool_only_cpu_separable": False,
        "shell_mode_reason": shell_non_separable_reason,
        "stdout_stderr_policy": (
            "Tool stdout and stderr are redirected to /dev/null in every "
            "measured invocation; tool console output is suppressed with "
            "--style none."
        ),
    }


def version_record_accuracy(run_command_fn, argv: list[str]) -> dict:
    result = run_command_fn(argv, timeout=15.0)
    stdout = result.get("stdout", "")
    stderr = result.get("stderr", "")
    combined = (stdout or stderr).strip()
    lines = combined.splitlines()
    return {
        "command": result.get("command_string"),
        "exit_code": result.get("exit_code"),
        "first_line": lines[0].strip() if lines else None,
        "full_output": combined,
        "stdout": stdout.rstrip("\n"),
        "stderr": stderr.rstrip("\n"),
        "error": result.get("error"),
    }


def version_record_baseline(
    run_command_fn, name: str, argv: list[str]
) -> dict:
    result = run_command_fn(argv)
    stdout = result.get("stdout", "")
    stderr = result.get("stderr", "")
    lines = stdout.splitlines()
    record = {
        "command": " ".join(shlex.quote(arg) for arg in argv),
        "exit_code": result.get("exit_code"),
        "first_line": lines[0].strip() if lines else None,
        "full_output": stdout.rstrip("\n"),
    }
    if stderr:
        record["stderr"] = stderr.rstrip("\n")
    if result.get("error"):
        record["error"] = result["error"]
    return record


def version_record_scoreboard(run_command_fn, argv: list[str]) -> dict:
    result = run_command_fn(argv)
    stdout = result.get("stdout", "")
    stderr = result.get("stderr", "")
    combined = (stdout or stderr).strip()
    lines = combined.splitlines()
    return {
        "command": shlex.join(argv),
        "exit_code": result.get("exit_code"),
        "first_line": lines[0].strip() if lines else None,
        "full_output": combined,
        "stdout": stdout.rstrip("\n"),
        "stderr": stderr.rstrip("\n"),
        "error": result.get("error"),
    }


def version_record_conditional(run_command_fn, argv: list[str]) -> dict:
    result = run_command_fn(argv)
    stdout = result.get("stdout", "")
    stderr = result.get("stderr", "")
    combined = (stdout or stderr).strip()
    lines = combined.splitlines()
    record = {
        "command": " ".join(shlex.quote(arg) for arg in argv),
        "exit_code": result.get("exit_code"),
        "first_line": lines[0].strip() if lines else None,
        "full_output": combined,
    }
    if stdout:
        record["stdout"] = stdout.rstrip("\n")
    if stderr:
        record["stderr"] = stderr.rstrip("\n")
    if result.get("error"):
        record["error"] = result["error"]
    return record


def read_cpu_model() -> str | None:
    try:
        text = Path("/proc/cpuinfo").read_text(encoding="utf-8")
    except OSError:
        return None
    for line in text.splitlines():
        if line.startswith("model name") and ":" in line:
            return line.split(":", 1)[1].strip()
    return None


def read_cpu_frequency() -> dict | None:
    scaling_path = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq")
    try:
        raw = scaling_path.read_text(encoding="utf-8").strip()
        khz = int(raw)
        return {
            "source": str(scaling_path),
            "raw": raw,
            "unit": "kHz",
            "khz": khz,
            "mhz": khz / 1000.0,
        }
    except (OSError, ValueError):
        pass
    try:
        text = Path("/proc/cpuinfo").read_text(encoding="utf-8")
    except OSError:
        return None
    for line in text.splitlines():
        if line.startswith("cpu MHz") and ":" in line:
            raw = line.split(":", 1)[1].strip()
            try:
                mhz = float(raw)
            except ValueError:
                continue
            return {
                "source": "/proc/cpuinfo",
                "raw": raw,
                "unit": "MHz",
                "mhz": mhz,
                "khz": int(round(mhz * 1000.0)),
            }
    return None


def read_total_memory() -> dict | None:
    try:
        lines = Path("/proc/meminfo").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        if line.startswith("MemTotal:"):
            parts = line.split()
            if len(parts) >= 2:
                try:
                    kib = int(parts[1])
                except ValueError:
                    return None
                return {
                    "source": "/proc/meminfo",
                    "raw": line.strip(),
                    "kib": kib,
                    "bytes": kib * 1024,
                }
    return None


def read_loadavg() -> dict | None:
    try:
        raw = Path("/proc/loadavg").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    parts = raw.split()
    record = {"raw": raw}
    try:
        record["load_1min"] = float(parts[0])
        record["load_5min"] = float(parts[1])
        record["load_15min"] = float(parts[2])
    except (IndexError, ValueError):
        return record
    if len(parts) > 3 and "/" in parts[3]:
        running, total = parts[3].split("/", 1)
        try:
            record["running_entities"] = int(running)
            record["total_entities"] = int(total)
        except ValueError:
            pass
    if len(parts) > 4:
        try:
            record["last_pid"] = int(parts[4])
        except ValueError:
            pass
    return record


def read_perf_event_paranoid() -> dict | None:
    path = Path("/proc/sys/kernel/perf_event_paranoid")
    try:
        raw = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    try:
        value = int(raw)
    except ValueError:
        value = None
    return {"path": str(path), "raw": raw, "value": value}


def read_self_status_memory() -> dict | None:
    try:
        lines = Path("/proc/self/status").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    values = {}
    for line in lines:
        if line.startswith("VmRSS:") or line.startswith("VmHWM:"):
            parts = line.split()
            if len(parts) >= 2:
                key = parts[0].rstrip(":").lower()
                try:
                    kib = int(parts[1])
                except ValueError:
                    continue
                values[f"{key}_kib"] = kib
                values[f"{key}_bytes"] = kib * 1024
    return values or None


def describe_binary_accuracy(run_command_fn, version_record_fn, path: Path) -> dict:
    resolved = path.resolve()
    version = version_record_fn([str(resolved), "--version"])
    file_result = run_command_fn(["file", str(resolved)], timeout=15.0)
    file_output = file_result.get("stdout", "").strip()
    return {
        "requested_path": str(path),
        "resolved_path": str(resolved),
        "size_bytes": resolved.stat().st_size,
        "sha256": sha256_file(resolved),
        "file_output": file_output,
        "file_exit_code": file_result.get("exit_code"),
        "stripped_state": parse_stripped_state(file_output),
        "version_output": (version.get("first_line") or "").strip(),
        "version_exit_code": version.get("exit_code"),
        "version_command": version.get("command"),
    }


def describe_binary_baseline(
    run_command_fn, version_record_fn, path: Path, version_command: str
) -> dict:
    resolved = path.resolve()
    size_bytes = resolved.stat().st_size
    version = version_record_fn("version", [str(resolved), "--version"])
    file_result = run_command_fn(["file", str(resolved)])
    file_output = file_result.get("stdout", "").strip()
    return {
        "requested_path": str(path),
        "resolved_path": str(resolved),
        "size_bytes": size_bytes,
        "sha256": sha256_file(resolved),
        "file_output": file_output,
        "file_exit_code": file_result.get("exit_code"),
        "stripped_state": parse_stripped_state(file_output),
        "version_output": (version.get("first_line") or "").strip(),
        "version_exit_code": version.get("exit_code"),
        "version_stdout": version.get("full_output"),
        "version_stderr": version.get("stderr"),
        "version_command": version_command,
    }


def describe_binary_scoreboard(run_command_fn, version_record_fn, path: Path) -> dict:
    resolved = path.resolve()
    size_bytes = resolved.stat().st_size
    version = version_record_fn([str(resolved), "--version"])
    file_result = run_command_fn(["file", str(resolved)])
    file_output = file_result.get("stdout", "").strip()
    return {
        "requested_path": str(path),
        "resolved_path": str(resolved),
        "size_bytes": size_bytes,
        "sha256": sha256_file(resolved),
        "file_output": file_output,
        "file_exit_code": file_result.get("exit_code"),
        "stripped_state": parse_stripped_state(file_output),
        "version_output": (version.get("first_line") or "").strip(),
        "version_exit_code": version.get("exit_code"),
        "version_stdout": version.get("full_output"),
        "version_stderr": version.get("stderr"),
        "version_command": version.get("command"),
    }


def describe_binary_shell_cpu(
    run_command_fn, version_record_fn, path: Path
) -> dict:
    resolved = path.resolve()
    size_bytes = resolved.stat().st_size
    version = version_record_fn([str(resolved), "--version"])
    file_result = run_command_fn(["file", str(resolved)])
    file_output = file_result.get("stdout", "").strip()
    return {
        "requested_path": str(path),
        "resolved_path": str(resolved),
        "size_bytes": size_bytes,
        "sha256": sha256_file(resolved),
        "file_output": file_output,
        "file_exit_code": file_result.get("exit_code"),
        "stripped_state": parse_stripped_state(file_output),
        "version_output": (version.get("first_line") or "").strip(),
        "version_exit_code": version.get("exit_code"),
        "version_stdout": version.get("full_output"),
        "version_stderr": version.get("stderr"),
    }


def describe_binary_tool_overhead(
    run_command_fn, version_record_fn, path: Path, version_command: str
) -> dict:
    resolved = path.resolve()
    size_bytes = resolved.stat().st_size
    version = version_record_fn([str(resolved), "--version"])
    file_result = run_command_fn(["file", str(resolved)])
    file_output = file_result.get("stdout", "").strip()
    return {
        "requested_path": str(path),
        "resolved_path": str(resolved),
        "size_bytes": size_bytes,
        "sha256": sha256_file(resolved),
        "file_output": file_output,
        "file_exit_code": file_result.get("exit_code"),
        "stripped_state": parse_stripped_state(file_output),
        "version_output": (version.get("first_line") or "").strip(),
        "version_exit_code": version.get("exit_code"),
        "version_stdout": version.get("full_output"),
        "version_stderr": version.get("stderr"),
        "version_command": version_command,
    }


def describe_binary_adopted_build(
    path: Path, version_label: str, module
) -> dict:
    record = module.describe_binary(path, version_label)
    record["stripped_state"] = parse_stripped_state(record.get("file_output", ""))
    return record


describe_binary_build_variants = describe_binary_adopted_build


def collect_locale_record_accuracy(
    run_command_fn,
    original_environment: dict[str, str],
    effective_environment: dict[str, str],
) -> dict:
    original_locale = run_command_fn(["locale"], timeout=15.0)
    effective_locale = run_command_fn(
        ["locale"], timeout=15.0, environment=effective_environment
    )
    return {
        "policy": (
            "Remove LC_ALL when present, set LC_NUMERIC=C, and keep LANG and "
            "other locale variables inherited. LC_ALL=C is not set."
        ),
        "original": locale_snapshot(original_environment),
        "effective": locale_snapshot(effective_environment),
        "locale_command_original": {
            "exit_code": original_locale.get("exit_code"),
            "stdout": original_locale.get("stdout", ""),
            "stderr": original_locale.get("stderr", ""),
        },
        "locale_command_effective": {
            "exit_code": effective_locale.get("exit_code"),
            "stdout": effective_locale.get("stdout", ""),
            "stderr": effective_locale.get("stderr", ""),
        },
    }


def collect_locale_record_scoreboard(
    run_command_fn,
    original_environment: dict[str, str],
    effective_environment: dict[str, str],
) -> dict:
    original_locale = run_command_fn(
        ["locale"], environment=original_environment
    )
    effective_locale = run_command_fn(
        ["locale"], environment=effective_environment
    )
    return {
        "policy": (
            "Remove LC_ALL when present, set LC_NUMERIC=C, and keep LANG and "
            "other locale variables inherited. LC_ALL=C is not set."
        ),
        "original": locale_snapshot(original_environment),
        "effective": locale_snapshot(effective_environment),
        "original_path": original_environment.get("PATH"),
        "effective_path": effective_environment.get("PATH"),
        "locale_command_original": {
            "exit_code": original_locale.get("exit_code"),
            "stdout": original_locale.get("stdout", "").rstrip("\n"),
            "stderr": original_locale.get("stderr", "").rstrip("\n"),
        },
        "locale_command_effective": {
            "exit_code": effective_locale.get("exit_code"),
            "stdout": effective_locale.get("stdout", "").rstrip("\n"),
            "stderr": effective_locale.get("stderr", "").rstrip("\n"),
        },
        "rationale": (
            "perf stat -j emits decimal values according to LC_NUMERIC, so "
            "LC_NUMERIC=C produces dot-decimal JSON. Setting LC_ALL=C would "
            "also move child shells into the C locale and change child shell "
            "CPU; LC_NUMERIC=C alone fixes perf decimal parsing while "
            "preserving inherited-locale child shell CPU."
        ),
    }


def collect_locale_record_shell_cpu(
    run_command_fn,
    original_environment: dict[str, str],
    effective_environment: dict[str, str],
) -> dict:
    original_locale = run_command_fn(
        ["locale"], environment=original_environment
    )
    effective_locale = run_command_fn(
        ["locale"], environment=effective_environment
    )
    return {
        "policy": (
            "Remove LC_ALL when present, set LC_NUMERIC=C, and keep LANG and "
            "other locale variables inherited. LC_ALL=C is not set."
        ),
        "original": locale_snapshot(original_environment),
        "effective": locale_snapshot(effective_environment),
        "original_path": original_environment.get("PATH"),
        "effective_path": effective_environment.get("PATH"),
        "locale_command_original": {
            "exit_code": original_locale.get("exit_code"),
            "stdout": original_locale.get("stdout", "").rstrip("\n"),
            "stderr": original_locale.get("stderr", "").rstrip("\n"),
        },
        "locale_command_effective": {
            "exit_code": effective_locale.get("exit_code"),
            "stdout": effective_locale.get("stdout", "").rstrip("\n"),
            "stderr": effective_locale.get("stderr", "").rstrip("\n"),
        },
        "rationale": (
            "perf stat -j emits decimal values according to LC_NUMERIC, so "
            "LC_NUMERIC=C produces dot-decimal JSON. Setting LC_ALL=C would "
            "also move child shells into the faster C locale and change child "
            "shell CPU (about 25 ms versus about 34 ms for 70 /bin/sh spawns "
            "in the pre-charter audit), breaking comparability with the "
            "existing tool-overhead protocol. LC_NUMERIC=C alone fixes perf "
            "decimal parsing while preserving inherited-locale child shell "
            "CPU."
        ),
    }


def collect_candidate_provenance_scoreboard(
    args, candidate: dict
) -> dict:
    return {
        "candidate_path": candidate.get("resolved_path"),
        "candidate_version": candidate.get("version_output"),
        "expected_version": args.expected_candidate_version,
        "version_matches_expected": (
            candidate.get("version_output") == args.expected_candidate_version
        ),
        "expected_size_bytes": args.expected_candidate_size,
        "expected_sha256": args.expected_candidate_sha256,
        "size_matches_expected": (
            candidate.get("size_bytes") == args.expected_candidate_size
        ),
        "sha256_matches_expected": (
            candidate.get("sha256") == args.expected_candidate_sha256
        ),
    }


def collect_candidate_provenance_shell_cpu(
    args, candidate: dict
) -> dict:
    return {
        "candidate_path": candidate.get("resolved_path"),
        "candidate_version": candidate.get("version_output"),
        "expected_size_bytes": args.expected_candidate_size,
        "expected_sha256": args.expected_candidate_sha256,
        "size_matches_expected": (
            candidate.get("size_bytes") == args.expected_candidate_size
        ),
        "sha256_matches_expected": (
            candidate.get("sha256") == args.expected_candidate_sha256
        ),
    }


def _python_runtime_record() -> dict:
    return {
        "version": platform.python_version(),
        "implementation": platform.python_implementation(),
        "full_version": sys.version,
        "executable": sys.executable,
    }


def _uname_srmo(
    run_command_fn, timeout: float | None = None
) -> str | None:
    if timeout is None:
        result = run_command_fn(["uname", "-srmo"])
    else:
        result = run_command_fn(["uname", "-srmo"], timeout=timeout)
    return result.get("stdout", "").strip() or None


def _resolved_tool_paths(names: tuple[str, ...]) -> dict:
    return {name: shutil.which(name) for name in names}


def collect_host_accuracy(
    run_command_fn, read_memory_state_fn, read_text_file_fn
) -> dict:
    uname_srmo = _uname_srmo(run_command_fn, 15.0)
    return {
        "captured_utc": utc_now(),
        "uname_srmo": uname_srmo,
        "kernel_release": platform.release(),
        "machine": platform.machine(),
        "hostname": platform.node(),
        "platform": platform.platform(),
        "libc_version": list(platform.libc_ver()),
        "os_release": parse_os_release(),
        "cpu_model": read_cpu_model(),
        "logical_cpu_count": os.cpu_count(),
        "cpu_frequency": read_cpu_frequency(),
        "total_memory": read_total_memory(),
        "memory_state": read_memory_state_fn(),
        "perf_event_paranoid": read_perf_event_paranoid(),
        "measurement_process_memory": read_self_status_memory(),
        "path_environment": os.environ.get("PATH"),
        "resolved_tool_paths": _resolved_tool_paths(
            (
                "gcc",
                "python3",
                "true",
                "sleep",
                "sh",
                "time",
                "file",
                "git",
            )
        ),
        "transparent_hugepage": {
            "enabled": read_text_file_fn(
                "/sys/kernel/mm/transparent_hugepage/enabled"
            ),
            "defrag": read_text_file_fn(
                "/sys/kernel/mm/transparent_hugepage/defrag"
            ),
        },
        "loadavg_before_run": read_loadavg(),
        "loadavg_after_run": None,
        "command_lines": [],
    }


def collect_host_baseline(run_command_fn) -> dict:
    uname_srmo = _uname_srmo(run_command_fn)
    return {
        "captured_utc": utc_now(),
        "uname_srmo": uname_srmo,
        "loadavg_at_capture": read_loadavg(),
        "measurement_process_memory": read_self_status_memory(),
        "platform": platform.platform(),
        "libc_version": list(platform.libc_ver()),
        "os_release": parse_os_release(),
        "cpu_model": read_cpu_model(),
        "logical_cpu_count": os.cpu_count(),
        "cpu_frequency": read_cpu_frequency(),
        "total_memory": read_total_memory(),
        "perf_event_paranoid": read_perf_event_paranoid(),
        "path_environment": os.environ.get("PATH"),
        "resolved_tool_paths": _resolved_tool_paths(
            ("true", "sleep", "sh")
        ),
        "hostname": platform.node(),
    }


def collect_host_scoreboard(run_command_fn) -> dict:
    uname_srmo = _uname_srmo(run_command_fn)
    return {
        "captured_utc": utc_now(),
        "uname_srmo": uname_srmo,
        "kernel_release": platform.release(),
        "machine": platform.machine(),
        "hostname": platform.node(),
        "platform": platform.platform(),
        "libc_version": list(platform.libc_ver()),
        "os_release": parse_os_release(),
        "cpu_model": read_cpu_model(),
        "logical_cpu_count": os.cpu_count(),
        "cpu_frequency": read_cpu_frequency(),
        "total_memory": read_total_memory(),
        "perf_event_paranoid": read_perf_event_paranoid(),
        "measurement_process_memory": read_self_status_memory(),
        "path_environment": os.environ.get("PATH"),
        "resolved_tool_paths": _resolved_tool_paths(
            ("true", "sleep", "sh", "valgrind", "perf", "time")
        ),
        "loadavg_before_run": read_loadavg(),
        "loadavg_after_run": None,
    }


def collect_host_shell_cpu(run_command_fn) -> dict:
    uname_srmo = _uname_srmo(run_command_fn)
    return {
        "captured_utc": utc_now(),
        "uname_srmo": uname_srmo,
        "kernel_release": platform.release(),
        "machine": platform.machine(),
        "loadavg_at_capture": read_loadavg(),
        "platform": platform.platform(),
        "libc_version": list(platform.libc_ver()),
        "os_release": parse_os_release(),
        "cpu_model": read_cpu_model(),
        "logical_cpu_count": os.cpu_count(),
        "total_memory": read_total_memory(),
        "perf_event_paranoid": read_perf_event_paranoid(),
        "path_environment": os.environ.get("PATH"),
        "resolved_tool_paths": _resolved_tool_paths(
            ("perf", "true", "sleep", "sh")
        ),
        "hostname": platform.node(),
    }


def collect_host_tool_overhead(run_command_fn) -> dict:
    uname_srmo = _uname_srmo(run_command_fn)
    return {
        "captured_utc": utc_now(),
        "uname_srmo": uname_srmo,
        "kernel_release": platform.release(),
        "machine": platform.machine(),
        "loadavg_at_capture": read_loadavg(),
        "measurement_process_memory": read_self_status_memory(),
        "platform": platform.platform(),
        "libc_version": list(platform.libc_ver()),
        "os_release": parse_os_release(),
        "cpu_model": read_cpu_model(),
        "logical_cpu_count": os.cpu_count(),
        "cpu_frequency": read_cpu_frequency(),
        "total_memory": read_total_memory(),
        "perf_event_paranoid": read_perf_event_paranoid(),
        "path_environment": os.environ.get("PATH"),
        "resolved_tool_paths": _resolved_tool_paths(
            ("time", "true", "sleep", "sh")
        ),
        "hostname": platform.node(),
    }


def collect_toolchain_accuracy(
    version_record_fn, gnu_time_path: str
) -> dict:
    commands = {
        "gfortran": ["gfortran", "--version"],
        "gcc": ["gcc", "--version"],
        "make": ["make", "--version"],
        "file": ["file", "--version"],
        "gnu_time": [gnu_time_path, "--version"],
    }
    return {
        "versions": {
            name: version_record_fn(argv)
            for name, argv in commands.items()
        },
        "python": _python_runtime_record(),
        "clock_ticks_per_second": os.sysconf("SC_CLK_TCK")
        if hasattr(os, "sysconf")
        else None,
    }


def collect_toolchain_baseline(version_record_fn) -> dict:
    commands = {
        "gfortran": ["gfortran", "--version"],
        "gcc": ["gcc", "--version"],
        "make": ["make", "--version"],
        "strip": ["strip", "--version"],
        "file": ["file", "--version"],
    }
    versions = {
        name: version_record_fn(name, argv)
        for name, argv in commands.items()
    }
    return {
        "versions": versions,
        "python": _python_runtime_record(),
    }


def collect_toolchain_scoreboard(
    version_record_fn, gnu_time_path: str
) -> dict:
    commands = {
        "gfortran": ["gfortran", "--version"],
        "gcc": ["gcc", "--version"],
        "make": ["make", "--version"],
        "file": ["file", "--version"],
        "valgrind": ["valgrind", "--version"],
        "perf": ["perf", "--version"],
        "gnu_time": [gnu_time_path, "--version"],
    }
    return {
        "versions": {
            name: version_record_fn(argv)
            for name, argv in commands.items()
        },
        "python": _python_runtime_record(),
    }


def collect_toolchain_shell_cpu(version_record_fn) -> dict:
    commands = {
        "gfortran": ["gfortran", "--version"],
        "gcc": ["gcc", "--version"],
        "make": ["make", "--version"],
        "strip": ["strip", "--version"],
        "file": ["file", "--version"],
        "locale": ["locale"],
    }
    return {
        "versions": {
            name: version_record_fn(argv)
            for name, argv in commands.items()
        },
        "python": _python_runtime_record(),
    }


def collect_toolchain_tool_overhead(version_record_fn) -> dict:
    commands = {
        "gfortran": ["gfortran", "--version"],
        "gcc": ["gcc", "--version"],
        "make": ["make", "--version"],
        "strip": ["strip", "--version"],
        "file": ["file", "--version"],
    }
    return {
        "versions": {
            name: version_record_fn(argv)
            for name, argv in commands.items()
        },
        "python": _python_runtime_record(),
    }


def _reference_source_dir(args) -> Path:
    reference_parents = Path(args.reference).resolve().parents
    return (
        reference_parents[2]
        if len(reference_parents) > 2
        else reference_parents[-1]
    )


def require_reference_binary(
    reference_path,
    script: str,
    expected_version: str,
    expected_size_bytes: int,
    expected_sha256: str,
    pin: str,
    supports_override: bool = True,
) -> Path:
    path = Path(reference_path)
    if path.is_file() and os.access(path, os.X_OK):
        return path
    override_hint = (
        " Use --reference PATH to select another reference binary."
        if supports_override
        else ""
    )
    sys.stderr.write(
        f"{script}: reference binary not found or not executable: {path}\n"
        f"{script}: expected {expected_version}, expected size "
        f"{expected_size_bytes:,} bytes, expected sha256 "
        f"{expected_sha256}, expected pin {pin}.\n"
        f"{script}: rebuild procedure is documented in "
        f"{REFERENCE_REBUILD_DOC} under Reference provenance and settled "
        f"facts and CI verification and refresh policy.{override_hint}\n"
    )
    raise SystemExit(2)


def collect_reference_provenance_baseline(
    args,
    reference: dict,
    run_command_fn,
    expected_reference_version: str,
) -> dict:
    source_dir = _reference_source_dir(args)
    source_commit = None
    git_available = (source_dir / ".git").exists()
    if git_available:
        git_result = run_command_fn(
            ["git", "-C", str(source_dir), "rev-parse", "HEAD"]
        )
        if git_result.get("exit_code") == 0:
            source_commit = git_result.get("stdout", "").strip()
    cargo_profile = None
    cargo_toml = source_dir / "Cargo.toml"
    if cargo_toml.is_file():
        profile_lines = []
        in_release = False
        try:
            for line in cargo_toml.read_text(
                encoding="utf-8"
            ).splitlines():
                stripped = line.strip()
                if stripped.startswith("[") and stripped.endswith("]"):
                    in_release = stripped == "[profile.release]"
                    continue
                if (
                    in_release
                    and stripped
                    and not stripped.startswith("#")
                ):
                    profile_lines.append(stripped)
        except OSError:
            profile_lines = []
        cargo_profile = profile_lines
    version_matches = (
        reference.get("version_output") == expected_reference_version
    )
    return {
        "reference_path": reference.get("resolved_path"),
        "reference_version": reference.get("version_output"),
        "expected_version": expected_reference_version,
        "version_matches_expected": version_matches,
        "pin": args.reference_pin,
        "source_checkout": (
            str(source_dir)
            if git_available or cargo_toml.is_file()
            else None
        ),
        "source_commit": source_commit,
        "source_commit_matches_pin": (
            source_commit == args.reference_pin
            if source_commit is not None
            else None
        ),
        "build_command": args.reference_build_command,
        "rust_toolchain": args.reference_toolchain,
        "cargo_toml_release_profile_lines": cargo_profile,
        "expected_size_bytes": args.expected_reference_size,
        "expected_sha256": args.expected_reference_sha256,
        "size_matches_expected": (
            reference.get("size_bytes") == args.expected_reference_size
        ),
        "sha256_matches_expected": (
            reference.get("sha256") == args.expected_reference_sha256
        ),
    }


def collect_reference_provenance_scoreboard(
    args,
    reference: dict,
    run_command_fn,
    expected_reference_version: str,
) -> dict:
    source_dir = _reference_source_dir(args)
    source_commit = None
    source_status = None
    git_available = (source_dir / ".git").exists()
    if git_available:
        commit_result = run_command_fn(
            ["git", "-C", str(source_dir), "rev-parse", "HEAD"]
        )
        if commit_result.get("exit_code") == 0:
            source_commit = commit_result.get("stdout", "").strip()
        status_result = run_command_fn(
            ["git", "-C", str(source_dir), "status", "--porcelain"]
        )
        if status_result.get("exit_code") == 0:
            source_status = status_result.get("stdout", "").strip()
    return {
        "reference_path": reference.get("resolved_path"),
        "reference_version": reference.get("version_output"),
        "expected_version": expected_reference_version,
        "version_matches_expected": (
            reference.get("version_output") == expected_reference_version
        ),
        "pin": args.reference_pin,
        "source_checkout": str(source_dir) if git_available else None,
        "source_commit": source_commit,
        "source_commit_matches_pin": (
            source_commit == args.reference_pin
            if source_commit is not None
            else None
        ),
        "source_checkout_status_porcelain": source_status,
        "source_checkout_clean": (
            source_status == "" if source_status is not None else None
        ),
        "build_command": args.reference_build_command,
        "rust_toolchain": args.reference_toolchain,
        "expected_size_bytes": args.expected_reference_size,
        "expected_sha256": args.expected_reference_sha256,
        "size_matches_expected": (
            reference.get("size_bytes") == args.expected_reference_size
        ),
        "sha256_matches_expected": (
            reference.get("sha256") == args.expected_reference_sha256
        ),
        "stripped_matches_expected": reference.get("stripped_state")
        == "stripped",
    }


def collect_reference_provenance_shell_cpu(
    args,
    reference: dict,
    run_command_fn,
    expected_reference_version: str,
) -> dict:
    source_dir = _reference_source_dir(args)
    source_commit = None
    git_available = (source_dir / ".git").exists()
    if git_available:
        git_result = run_command_fn(
            ["git", "-C", str(source_dir), "rev-parse", "HEAD"]
        )
        if git_result.get("exit_code") == 0:
            source_commit = git_result.get("stdout", "").strip()
    return {
        "reference_path": reference.get("resolved_path"),
        "reference_version": reference.get("version_output"),
        "expected_version": expected_reference_version,
        "version_matches_expected": (
            reference.get("version_output") == expected_reference_version
        ),
        "pin": args.reference_pin,
        "source_checkout": str(source_dir) if git_available else None,
        "source_commit": source_commit,
        "source_commit_matches_pin": (
            source_commit == args.reference_pin
            if source_commit is not None
            else None
        ),
        "build_command": args.reference_build_command,
        "rust_toolchain": args.reference_toolchain,
        "expected_size_bytes": args.expected_reference_size,
        "expected_sha256": args.expected_reference_sha256,
        "size_matches_expected": (
            reference.get("size_bytes") == args.expected_reference_size
        ),
        "sha256_matches_expected": (
            reference.get("sha256") == args.expected_reference_sha256
        ),
        "stripped_matches_expected": reference.get("stripped_state")
        == "stripped",
    }


class ExperimentError(RuntimeError):
    pass


def extract_link_command(output: str) -> str | None:
    lines = [
        line.strip()
        for line in output.splitlines()
        if " -o bin/hyperfart" in line and not line.strip().startswith("make")
    ]
    return lines[-1] if lines else None


def load_baseline_module(module_name: str, error_prefix: str):
    spec = importlib.util.spec_from_file_location(module_name, BASELINE_SCRIPT)
    if spec is None or spec.loader is None:
        raise ExperimentError(f"{error_prefix}{BASELINE_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_read_command(
    argv: list[str], timeout: float, timeout_message: bool
) -> dict:
    try:
        completed = subprocess.run(
            argv,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "command": argv,
            "exit_code": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
    except subprocess.TimeoutExpired as exc:
        error = (
            f"command timed out after {timeout} seconds"
            if timeout_message
            else str(exc)
        )
        return {
            "command": argv,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": error,
        }
    except OSError as exc:
        return {
            "command": argv,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": str(exc),
        }


def run_read_command_adopted(argv: list[str], timeout: float = 30.0) -> dict:
    return _run_read_command(argv, timeout, False)


def run_read_command_build_variants(
    argv: list[str], timeout: float = 30.0
) -> dict:
    return _run_read_command(argv, timeout, True)


def run_shell_adopted(command: str, timeout: float) -> dict:
    started = time.monotonic()
    try:
        completed = subprocess.run(
            ["bash", "-c", command],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "command": command,
            "exit_code": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
            "timed_out": False,
            "duration_seconds": time.monotonic() - started,
        }
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        stderr = exc.stderr or ""
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")
        return {
            "command": command,
            "exit_code": None,
            "stdout": stdout,
            "stderr": stderr,
            "timed_out": True,
            "duration_seconds": time.monotonic() - started,
        }


def run_shell_build_variants(command: str, timeout: float) -> dict:
    started = time.monotonic()
    try:
        completed = subprocess.run(
            ["bash", "-c", command],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "command": command,
            "exit_code": completed.returncode,
            "output": completed.stdout + completed.stderr,
            "timed_out": False,
            "duration_seconds": time.monotonic() - started,
        }
    except subprocess.TimeoutExpired as exc:
        output = exc.stdout or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
        error = exc.stderr or ""
        if isinstance(error, bytes):
            error = error.decode("utf-8", errors="replace")
        return {
            "command": command,
            "exit_code": None,
            "output": output + error,
            "timed_out": True,
            "duration_seconds": time.monotonic() - started,
        }


def run_measurement_pass_adopted(
    baseline_script: Path,
    measurement_timeout_seconds: float,
    reference_pin: str,
    reference_build_command: str,
    reference_toolchain: str,
    reference_sha256: str,
    reference_size_bytes: int,
    effective_makefile_variables_fn,
    state_name: str,
    pass_index: int,
    spec: dict,
    args: argparse.Namespace,
    module,
    build_record: dict,
) -> dict:
    with tempfile.TemporaryDirectory(
        prefix=f"hyperfart-adopted-{state_name}-pass{pass_index}-"
    ) as tmp:
        pass_output = Path(tmp) / "pass.json"
        gate_summary = (
            f"build exit {build_record['build_exit_code']}, "
            f"gate exit {build_record['gate']['exit_code']}, "
            f"build warnings "
            f"{build_record['build_compiler_diagnostics']['warning_line_count']}, "
            f"gate warnings "
            f"{build_record['gate']['compiler_diagnostics']['warning_line_count']}"
        )
        argv = [
            sys.executable,
            str(baseline_script),
            "--candidate",
            "./bin/hyperfart",
            "--reference",
            str(args.reference),
            "--output",
            str(pass_output),
            "--samples",
            str(args.samples),
            "--warmup-invocations",
            str(args.warmup_invocations),
            "--timeout-seconds",
            str(args.timeout_seconds),
            "--max-total-seconds",
            str(args.max_total_seconds),
            "--build-command",
            build_record["build_command"],
            "--build-gate-result",
            gate_summary,
            "--reference-pin",
            reference_pin,
            "--reference-build-command",
            reference_build_command,
            "--reference-toolchain",
            reference_toolchain,
            "--expected-reference-sha256",
            reference_sha256,
            "--expected-reference-size",
            str(reference_size_bytes),
        ]
        started = time.monotonic()
        completed = subprocess.run(
            argv,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=measurement_timeout_seconds,
            check=False,
        )
        duration = time.monotonic() - started
        if completed.returncode != 0:
            raise ExperimentError(
                f"baseline measurement pass failed for {state_name} pass "
                f"{pass_index}: exit {completed.returncode}: "
                f"{completed.stderr.strip()}"
            )
        evidence = json.loads(pass_output.read_text(encoding="utf-8"))
    makefile_snapshot = evidence.get("build")
    evidence["build"] = {
        "script_runs_build": False,
        "state": state_name,
        "state_flags": spec["flags"],
        "fflags_override_used": spec["override_fflags"],
        "build_command": build_record["build_command"],
        "build_gate_result": gate_summary,
        "variables": effective_makefile_variables_fn(
            module, spec["flags"], spec["override_fflags"]
        ),
        "makefile_snapshot_as_read_by_baseline_script": makefile_snapshot,
        "notes": (
            "The wrapper builds and gates the state before starting this "
            "pass. The baseline script measures the candidate path without "
            "rebuilding it."
        ),
    }
    evidence["wrapper"] = {
        "script": "bench/adopted-build-linux-x86_64.py",
        "state": state_name,
        "pass_index": pass_index,
        "measurement_argv": argv,
        "measurement_duration_seconds": duration,
        "measurement_stderr": completed.stderr,
        "measurement_exit_code": completed.returncode,
    }
    return evidence


def run_measurement_pass_build_variants(
    reference_path: str,
    measurement_timeout_seconds: float,
    state: dict,
    binary_path: Path,
    output_path: Path,
    build_command_text: str,
    gate_result_text: str,
) -> dict:
    argv = [
        sys.executable,
        "bench/baseline-linux-x86_64.py",
        "--candidate",
        str(binary_path),
        "--reference",
        reference_path,
        "--output",
        str(output_path),
        "--samples",
        "15",
        "--warmup-invocations",
        "2",
        "--timeout-seconds",
        "30",
        "--max-total-seconds",
        "300",
        "--build-command",
        build_command_text,
        "--build-gate-result",
        gate_result_text,
    ]
    started = time.monotonic()
    try:
        completed = subprocess.run(
            argv,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=measurement_timeout_seconds,
            check=False,
        )
        exit_code = completed.returncode
        stdout = completed.stdout
        stderr = completed.stderr
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        exit_code = None
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")
        timed_out = True
    duration = time.monotonic() - started
    record = {
        "state": state["id"],
        "variant": state["variant"],
        "stripping_state": state["stripping_state"],
        "candidate_path": str(binary_path),
        "candidate_size_bytes": binary_path.stat().st_size
        if binary_path.is_file()
        else None,
        "candidate_sha256": sha256_file(binary_path)
        if binary_path.is_file()
        else None,
        "command": shlex.join(argv),
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_seconds": duration,
        "stdout": stdout,
        "stderr": stderr,
        "build_command_text": build_command_text,
        "build_gate_result_text": gate_result_text,
        "evidence": None,
    }
    if output_path.is_file():
        try:
            record["evidence"] = json.loads(output_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            record["parse_error"] = str(exc)
    return record


def _run_bounded_invocation(
    argv: list[str],
    timeout_seconds: float,
    environment: dict[str, str],
    deadline: float,
    stderr_path: Path | None,
    include_captured_stderr_path: bool,
) -> dict:
    base = {
        "argv": argv,
        "argv_string": shlex.join(argv),
        "started_utc": utc_now(),
        "timed_out": False,
        "failure": False,
        "failure_detail": None,
    }
    if include_captured_stderr_path:
        base["captured_stderr_path"] = str(stderr_path) if stderr_path else None
    if time.monotonic() > deadline:
        base.update(
            {
                "wall_seconds": None,
                "wall_ns": None,
                "user_seconds": None,
                "system_seconds": None,
                "cpu_total_seconds": None,
                "peak_rss_bytes": None,
                "ru_maxrss_kib": None,
                "exit_code": None,
                "failure": True,
                "deadline_exceeded": True,
                "failure_detail": "global time budget exceeded before spawn",
            }
        )
        return base

    wall_start_ns = time.monotonic_ns()
    devnull_fd = os.open(os.devnull, os.O_WRONLY)
    stderr_fd = devnull_fd
    if stderr_path is not None:
        stderr_fd = os.open(
            stderr_path,
            os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
            0o600,
        )
    file_actions = [
        (os.POSIX_SPAWN_DUP2, devnull_fd, 1),
        (os.POSIX_SPAWN_DUP2, stderr_fd, 2),
    ]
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
        os.close(devnull_fd)
        if stderr_fd != devnull_fd:
            os.close(stderr_fd)
        base.update(
            {
                "wall_seconds": (wall_end_ns - wall_start_ns) / 1e9,
                "wall_ns": wall_end_ns - wall_start_ns,
                "user_seconds": None,
                "system_seconds": None,
                "cpu_total_seconds": None,
                "peak_rss_bytes": None,
                "ru_maxrss_kib": None,
                "exit_code": None,
                "spawn_error": str(exc),
                "failure": True,
                "failure_detail": f"spawn failed: {exc}",
            }
        )
        return base
    os.close(devnull_fd)
    if stderr_fd != devnull_fd:
        os.close(stderr_fd)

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
                _, status, usage = os.wait4(pid, 0)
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
                "user_seconds": None,
                "system_seconds": None,
                "cpu_total_seconds": None,
                "peak_rss_bytes": None,
                "ru_maxrss_kib": None,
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
        failure_detail = f"invocation timed out after {timeout_seconds} seconds"
    elif signaled:
        failure_detail = f"terminated by signal {os.WTERMSIG(status)}"
    elif exit_code != 0:
        failure_detail = f"exited with status {exit_code}"

    base.update(
        {
            "wall_seconds": (wall_end_ns - wall_start_ns) / 1e9,
            "wall_ns": wall_end_ns - wall_start_ns,
            "user_seconds": float(usage.ru_utime),
            "system_seconds": float(usage.ru_stime),
            "cpu_total_seconds": float(usage.ru_utime + usage.ru_stime),
            "peak_rss_bytes": int(usage.ru_maxrss) * 1024,
            "ru_maxrss_kib": int(usage.ru_maxrss),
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


def run_bounded_invocation_shell_cpu(
    argv: list[str],
    timeout_seconds: float,
    environment: dict[str, str],
    deadline: float,
    stderr_path: Path | None = None,
) -> dict:
    """Spawn argv, redirect streams, and reap with wait4."""
    return _run_bounded_invocation(
        argv,
        timeout_seconds,
        environment,
        deadline,
        stderr_path,
        True,
    )


def run_bounded_invocation_tool_overhead(
    argv: list[str],
    timeout_seconds: float,
    environment: dict[str, str],
    deadline: float,
) -> dict:
    """Spawn argv, redirect stdout/stderr to /dev/null, and reap with wait4."""
    return _run_bounded_invocation(
        argv,
        timeout_seconds,
        environment,
        deadline,
        None,
        False,
    )


def run_workload_baseline(
    run_timed_invocation_fn,
    record_invocation_failure_fn,
    summarize_invocations_fn,
    workload: dict,
    tools: dict[str, Path],
    args: argparse.Namespace,
    environment: dict[str, str],
    deadline: float,
    failures: list[dict],
    abort_state: dict,
) -> dict:
    block = {
        "id": workload["id"],
        "description": workload["description"],
        "args": workload["args"],
        "samples_requested": args.samples,
        "warmup_invocations_requested": args.warmup_invocations,
        "loadavg_before": read_loadavg(),
        "warmup": {
            "order_policy": (
                "Alternating by warmup index: candidate-first on even indexes, "
                "reference-first on odd indexes."
            ),
            "order_sequence": [],
            "invocations": [],
            "failures": [],
        },
        "timed": {
            "sample_count_requested": args.samples,
            "order_policy": (
                "Alternating by sample index: candidate-first on even indexes, "
                "reference-first on odd indexes."
            ),
            "order_sequence": [],
            "invocations": {"candidate": [], "reference": []},
            "summaries": {},
            "failures": [],
            "aborted": False,
            "abort_reason": None,
        },
    }

    for warmup_index in range(args.warmup_invocations):
        if abort_state["abort"]:
            break
        order = order_for_index(warmup_index)
        block["warmup"]["order_sequence"].append(order)
        for position, tool in enumerate(order):
            if abort_state["abort"]:
                break
            invocation = run_timed_invocation_fn(
                tools[tool],
                workload["args"],
                args.timeout_seconds,
                environment,
                deadline,
            )
            invocation["tool"] = tool
            invocation["warmup_index"] = warmup_index
            invocation["position_in_pair"] = position
            invocation["pair_order"] = order_name(order)
            block["warmup"]["invocations"].append(invocation)
            if invocation["failure"]:
                record_invocation_failure_fn(
                    failures, f"{workload['id']}.warmup", tool, warmup_index, invocation
                )
                block["warmup"]["failures"].append(
                    {
                        "tool": tool,
                        "warmup_index": warmup_index,
                        "failure_detail": invocation["failure_detail"],
                    }
                )
                if invocation.get("timed_out") or invocation.get("spawn_error") or invocation.get("wait_error") or invocation.get("deadline_exceeded"):
                    abort_state["abort"] = True
                    abort_state["reason"] = invocation["failure_detail"]

    for sample_index in range(args.samples):
        if abort_state["abort"]:
            break
        order = order_for_index(sample_index)
        block["timed"]["order_sequence"].append(order)
        for position, tool in enumerate(order):
            if abort_state["abort"]:
                break
            invocation = run_timed_invocation_fn(
                tools[tool],
                workload["args"],
                args.timeout_seconds,
                environment,
                deadline,
            )
            invocation["tool"] = tool
            invocation["sample_index"] = sample_index
            invocation["position_in_pair"] = position
            invocation["pair_order"] = order_name(order)
            block["timed"]["invocations"][tool].append(invocation)
            if invocation["failure"]:
                record_invocation_failure_fn(
                    failures,
                    f"{workload['id']}.timed",
                    tool,
                    sample_index,
                    invocation,
                )
                block["timed"]["failures"].append(
                    {
                        "tool": tool,
                        "sample_index": sample_index,
                        "failure_detail": invocation["failure_detail"],
                    }
                )
                if invocation.get("timed_out") or invocation.get("spawn_error") or invocation.get("wait_error") or invocation.get("deadline_exceeded"):
                    abort_state["abort"] = True
                    abort_state["reason"] = invocation["failure_detail"]

    if abort_state["abort"]:
        block["timed"]["aborted"] = True
        block["timed"]["abort_reason"] = abort_state["reason"]

    for tool in ("candidate", "reference"):
        invocations = block["timed"]["invocations"][tool]
        block["timed"]["summaries"][tool] = summarize_invocations_fn(invocations)
    block["loadavg_after"] = read_loadavg()
    return block


def run_workload_shell_cpu(
    metrics_list,
    perf_event_spec,
    workload_template_fn,
    derived_child_label,
    parse_perf_result_fn,
    record_failure_fn,
    run_bounded_invocation_fn,
    summarize_samples_fn,
    paired_comparisons_fn,
    workload: dict,
    tools: dict[str, Path],
    args: argparse.Namespace,
    environment: dict[str, str],
    perf_path: str,
    tmpdir: Path,
    deadline: float,
    failures: list[dict],
    abort_state: dict,
) -> dict:
    block = {
        "id": workload["id"],
        "description": workload["description"],
        "mode": workload["mode"],
        "recorded_runs": workload["runs"],
        "args": workload["args"],
        "metrics_list": metrics_list,
        "perf_event_spec": perf_event_spec,
        "argv_templates": {
            "candidate": workload_template_fn("candidate", workload),
            "reference": workload_template_fn("reference", workload),
        },
        "samples_requested": args.samples,
        "order_policy": (
            "Alternating by sample index: candidate-first on even sample "
            "indexes and reference-first on odd sample indexes."
        ),
        "two_invocation_policy": (
            "Each sample runs two bounded invocations per tool: an external "
            "posix_spawn/wait4 invocation and a perf stat --no-inherit "
            "invocation, each with its own fresh temporary CSV path and the "
            "same tool/workload arguments."
        ),
        "loadavg_before": read_loadavg(),
        "order_sequence": [],
        "samples": {"candidate": [], "reference": []},
        "summaries": {},
        "paired_comparisons": {},
        "acceptance": None,
        "failures": [],
        "aborted": False,
        "abort_reason": None,
    }

    for sample_index in range(args.samples):
        if abort_state["abort"]:
            break
        order = order_for_index(sample_index)
        block["order_sequence"].append(order)
        for position, tool in enumerate(order):
            if abort_state["abort"]:
                break
            tool_path = tools[tool]
            external_csv = (
                tmpdir / f"{workload['id']}-{tool}-s{sample_index}-external.csv"
            )
            perf_csv = (
                tmpdir / f"{workload['id']}-{tool}-s{sample_index}-perf.csv"
            )
            external_argv = workload_argv(tool_path, workload, external_csv)
            perf_argv = [
                perf_path,
                "stat",
                "-j",
                "--no-inherit",
                "-e",
                perf_event_spec,
                *workload_argv(tool_path, workload, perf_csv),
            ]
            external = run_bounded_invocation_fn(
                external_argv,
                args.timeout_seconds,
                environment,
                deadline,
            )
            stderr_path = (
                tmpdir
                / f"{workload['id']}-{tool}-s{sample_index}-perf.stderr"
            )
            perf_external = run_bounded_invocation_fn(
                perf_argv,
                args.timeout_seconds,
                environment,
                deadline,
                stderr_path,
            )
            stderr_text = (
                stderr_path.read_text(encoding="utf-8", errors="replace")
                if stderr_path.is_file()
                else ""
            )
            perf_result = parse_perf_result_fn(
                perf_external, stderr_text, stderr_path
            )
            perf_record = dict(perf_external)
            perf_record.update(perf_result)
            external_record = dict(external)
            external_record["csv_path"] = str(external_csv)
            external_record["csv_export_created"] = external_csv.is_file()

            failure_details = []
            if external["failure"]:
                failure_details.append(external["failure_detail"])
                record_failure_fn(
                    failures,
                    f"{workload['id']}.external_cpu",
                    tool,
                    sample_index,
                    external["failure_detail"],
                    external,
                )
                block["failures"].append(
                    {
                        "tool": tool,
                        "sample_index": sample_index,
                        "phase": "external_cpu",
                        "failure_detail": external["failure_detail"],
                    }
                )
            if perf_external["failure"]:
                failure_details.append(perf_external["failure_detail"])
                record_failure_fn(
                    failures,
                    f"{workload['id']}.parent_perf",
                    tool,
                    sample_index,
                    perf_external["failure_detail"],
                    perf_external,
                )
                block["failures"].append(
                    {
                        "tool": tool,
                        "sample_index": sample_index,
                        "phase": "parent_perf",
                        "failure_detail": perf_external["failure_detail"],
                    }
                )
            if perf_result["parse_failure"] is not None:
                failure_details.append(perf_result["parse_failure"])
                record_failure_fn(
                    failures,
                    f"{workload['id']}.perf_parse",
                    tool,
                    sample_index,
                    perf_result["parse_failure"],
                    perf_external,
                )
                block["failures"].append(
                    {
                        "tool": tool,
                        "sample_index": sample_index,
                        "phase": "perf_parse",
                        "failure_detail": perf_result["parse_failure"],
                    }
                )
            if perf_result["parse_failure"] is not None or any(
                perf_external.get(key)
                for key in (
                    "timed_out",
                    "spawn_error",
                    "wait_error",
                    "deadline_exceeded",
                )
            ):
                abort_state["abort"] = True
                abort_state["reason"] = (
                    perf_result["parse_failure"]
                    or perf_external.get("failure_detail")
                )
            if external["failure"]:
                abort_state["abort"] = True
                abort_state["reason"] = (
                    abort_state["reason"] or external.get("failure_detail")
                )

            derived_child = None
            if (
                external.get("cpu_total_seconds") is not None
                and perf_result["task_clock_seconds"] is not None
            ):
                derived_child = (
                    external["cpu_total_seconds"]
                    - perf_result["task_clock_seconds"]
                )
            summary_values = {
                "wall_seconds": external.get("wall_seconds"),
                "external_user_seconds": external.get("user_seconds"),
                "external_system_seconds": external.get("system_seconds"),
                "external_total_cpu_seconds": external.get("cpu_total_seconds"),
                "parent_task_clock_seconds": perf_result[
                    "task_clock_seconds"
                ],
                "parent_cycles": perf_result["cycles"],
                "parent_instructions": perf_result["instructions"],
                "derived_child_cpu_seconds": derived_child,
            }
            sample = {
                "sample_index": sample_index,
                "tool": tool,
                "position_in_pair": position,
                "pair_order": order_name(order),
                "external_invocation": external_record,
                "perf_invocation": perf_record,
                "derived_child_cpu_seconds": derived_child,
                "derived_child_cpu_label": derived_child_label,
                "summary_values": summary_values,
                "failure": bool(failure_details),
                "failure_detail": (
                    "; ".join(failure_details) if failure_details else None
                ),
            }
            block["samples"][tool].append(sample)

    if abort_state["abort"]:
        block["aborted"] = True
        block["abort_reason"] = abort_state["reason"]

    for tool in ("candidate", "reference"):
        records = block["samples"][tool]
        block["summaries"][tool] = summarize_samples_fn(records)
    block["paired_comparisons"] = paired_comparisons_fn(block["samples"])
    acceptance = {}
    for tool in ("candidate", "reference"):
        records = block["samples"][tool]
        external_ok = bool(records) and all(
            record["external_invocation"].get("exit_code") == 0
            and not record["external_invocation"].get("failure")
            for record in records
        )
        perf_ok = bool(records) and all(
            record["perf_invocation"].get("exit_code") == 0
            and record["perf_invocation"].get("parse_failure") is None
            and not record["perf_invocation"].get("failure")
            for record in records
        )
        acceptance[tool] = {
            "sample_count": len(records),
            "external_invocations_exit_zero": external_ok,
            "perf_invocations_exit_zero_and_parsed": perf_ok,
        }
    acceptance["accepted_by_both"] = all(
        acceptance[tool]["external_invocations_exit_zero"]
        and acceptance[tool]["perf_invocations_exit_zero_and_parsed"]
        for tool in ("candidate", "reference")
    )
    block["acceptance"] = acceptance
    block["loadavg_after"] = read_loadavg()
    return block


def run_workload_scoreboard(
    valgrind_traces_per_tool,
    materialize_args_fn,
    run_process_fn,
    read_text_if_exists_fn,
    run_perf_sample_fn,
    run_gnu_time_sample_fn,
    run_valgrind_trace_fn,
    build_tool_block_fn,
    fill_workload_deltas_fn,
    workload_argv_template_fn,
    record_failure_fn,
    workload: dict,
    tools: dict[str, Path],
    binaries: dict[str, dict],
    provenance: dict,
    perf_path: str | None,
    valgrind_path: str,
    tmpdir: Path,
    environment: dict[str, str],
    args: argparse.Namespace,
    deadline: float,
    failures: list[dict],
    abort_state: dict,
) -> dict:
    load_before = read_loadavg()
    workload_deadline = min(
        deadline, time.monotonic() + args.workload_timeout_seconds
    )
    collected = {
        label: {
            "external": [],
            "perf": [],
            "gnu_time": [],
            "valgrind": [],
        }
        for label in ("candidate", "reference")
    }
    warmup_records = []
    suffix = workload.get("export_suffix", ".none")
    for warmup_index in range(args.warmup_invocations):
        if abort_state["abort"] or time.monotonic() > workload_deadline:
            break
        order = (
            ["candidate", "reference"]
            if warmup_index % 2 == 0
            else ["reference", "candidate"]
        )
        for label in order:
            if abort_state["abort"]:
                break
            warmup_export = (
                tmpdir
                / f"{workload['id']}-{label}-warmup{warmup_index}{suffix}"
            )
            warmup_stderr = (
                tmpdir
                / f"{workload['id']}-{label}-warmup{warmup_index}.stderr"
            )
            warmup_argv = [
                str(tools[label]),
                *materialize_args_fn(workload, warmup_export),
            ]
            warmup_invocation = run_process_fn(
                warmup_argv,
                args.timeout_seconds,
                environment,
                workload_deadline,
                stderr_path=warmup_stderr,
            )
            warmup_records.append(
                {
                    "warmup_index": warmup_index,
                    "tool": label,
                    "argv_string": shlex.join(warmup_argv),
                    "exit_code": warmup_invocation.get("exit_code"),
                    "wall_seconds": warmup_invocation.get("wall_seconds"),
                    "failure": warmup_invocation.get("failure"),
                    "failure_detail": warmup_invocation.get(
                        "failure_detail"
                    ),
                }
            )
            if warmup_invocation.get("failure"):
                record_failure_fn(
                    failures,
                    f"{workload['id']}.warmup",
                    label,
                    workload["id"],
                    warmup_index,
                    warmup_invocation.get("failure_detail")
                    or "warmup invocation failed",
                    warmup_invocation,
                )
                abort_state["abort"] = True
                abort_state["reason"] = (
                    warmup_invocation.get("failure_detail")
                    or f"{workload['id']} warmup invocation failed"
                )
    sample_order = []
    for sample_index in range(args.samples):
        if abort_state["abort"] or time.monotonic() > workload_deadline:
            if time.monotonic() > workload_deadline and not abort_state["abort"]:
                detail = (
                    f"workload {workload['id']} exceeded per-workload budget "
                    f"{args.workload_timeout_seconds} seconds"
                )
                record_failure_fn(
                    failures,
                    f"{workload['id']}.workload_timeout",
                    None,
                    workload["id"],
                    sample_index,
                    detail,
                )
                abort_state["abort"] = True
                abort_state["reason"] = detail
            break
        order = (
            ["candidate", "reference"]
            if sample_index % 2 == 0
            else ["reference", "candidate"]
        )
        sample_order.append(
            {
                "sample_index": sample_index,
                "order": order,
                "order_name": (
                    "candidate_first"
                    if order[0] == "candidate"
                    else "reference_first"
                ),
            }
        )
        suffix = workload.get("export_suffix", ".none")
        for label in order:
            if abort_state["abort"]:
                break
            tool_path = tools[label]
            ext_path = tmpdir / f"{workload['id']}-{label}-s{sample_index}-external{suffix}"
            perf_path_out = (
                tmpdir / f"{workload['id']}-{label}-s{sample_index}-perf{suffix}"
            )
            time_path_out = (
                tmpdir / f"{workload['id']}-{label}-s{sample_index}-time{suffix}"
            )
            stderr_path = (
                tmpdir / f"{workload['id']}-{label}-s{sample_index}-external.stderr"
            )
            external_argv = [
                str(tool_path),
                *materialize_args_fn(workload, ext_path),
            ]
            external_invocation = run_process_fn(
                external_argv,
                args.timeout_seconds,
                environment,
                workload_deadline,
                stderr_path=stderr_path,
            )
            external_record = {
                "sample_index": sample_index,
                "tool": label,
                "position_in_pair": order.index(label),
                "pair_order": (
                    "candidate_first"
                    if order[0] == "candidate"
                    else "reference_first"
                ),
                "export_path": (
                    str(ext_path) if workload.get("export_suffix") else None
                ),
                **external_invocation,
            }
            if external_invocation.get("failure"):
                external_record["stderr"] = read_text_if_exists_fn(stderr_path)
                record_failure_fn(
                    failures,
                    f"{workload['id']}.external",
                    label,
                    workload["id"],
                    sample_index,
                    external_invocation.get("failure_detail")
                    or "external invocation failed",
                    external_invocation,
                )
                abort_state["abort"] = True
                abort_state["reason"] = (
                    external_invocation.get("failure_detail")
                    or f"{workload['id']} external invocation failed"
                )
            collected[label]["external"].append(external_record)

            perf_stderr_path = (
                tmpdir / f"{workload['id']}-{label}-s{sample_index}-perf.stderr"
            )
            perf_record = run_perf_sample_fn(
                perf_path,
                tool_path,
                label,
                workload,
                perf_path_out,
                perf_stderr_path,
                environment,
                args,
                workload_deadline,
                sample_index,
                failures,
            )
            if perf_record.get("status") == "measured" and perf_record.get(
                "parse_failure"
            ):
                abort_state["abort"] = True
                abort_state["reason"] = (
                    perf_record.get("parse_failure")
                    or f"{workload['id']} perf parse failed"
                )
            collected[label]["perf"].append(perf_record)

            time_report_path = (
                tmpdir / f"{workload['id']}-{label}-s{sample_index}.time"
            )
            gnu_time_record = run_gnu_time_sample_fn(
                tool_path,
                label,
                workload,
                time_report_path,
                time_path_out,
                environment,
                args,
                workload_deadline,
                sample_index,
                failures,
            )
            if gnu_time_record.get("failure") or gnu_time_record.get(
                "parse_failure"
            ):
                abort_state["abort"] = True
                abort_state["reason"] = (
                    gnu_time_record.get("parse_failure")
                    or gnu_time_record.get("failure_detail")
                    or f"{workload['id']} gnu time failed"
                )
            collected[label]["gnu_time"].append(gnu_time_record)

    for trace_index in range(valgrind_traces_per_tool):
        if abort_state["abort"] or time.monotonic() > workload_deadline:
            if time.monotonic() > workload_deadline and not abort_state["abort"]:
                detail = (
                    f"workload {workload['id']} exceeded per-workload budget "
                    f"{args.workload_timeout_seconds} seconds before valgrind"
                )
                record_failure_fn(
                    failures,
                    f"{workload['id']}.workload_timeout",
                    None,
                    workload["id"],
                    trace_index,
                    detail,
                )
                abort_state["abort"] = True
                abort_state["reason"] = detail
            break
        order = (
            ["candidate", "reference"]
            if trace_index % 2 == 0
            else ["reference", "candidate"]
        )
        suffix = workload.get("export_suffix", ".none")
        for label in order:
            if abort_state["abort"]:
                break
            log_path = (
                tmpdir / f"{workload['id']}-{label}-vg{trace_index}.log"
            )
            vg_stderr = (
                tmpdir / f"{workload['id']}-{label}-vg{trace_index}.stderr"
            )
            vg_export = (
                tmpdir / f"{workload['id']}-{label}-vg{trace_index}{suffix}"
            )
            trace_record = run_valgrind_trace_fn(
                valgrind_path,
                tools[label],
                label,
                workload,
                log_path,
                vg_stderr,
                vg_export,
                environment,
                args,
                workload_deadline,
                trace_index,
                failures,
            )
            if trace_record.get("parse_failure"):
                abort_state["abort"] = True
                abort_state["reason"] = (
                    trace_record.get("parse_failure")
                    or f"{workload['id']} valgrind trace failed"
                )
            collected[label]["valgrind"].append(trace_record)

    tool_blocks = {}
    for label in ("candidate", "reference"):
        tool_blocks[label] = build_tool_block_fn(
            label,
            workload,
            collected[label],
            binaries[label],
            provenance[label]["provenance"],
            provenance["checks"],
            load_before,
            load_after=None,
        )

    fill_workload_deltas_fn(tool_blocks["candidate"], tool_blocks["reference"])
    load_after = read_loadavg()
    for label in ("candidate", "reference"):
        tool_blocks[label]["loadavg_after"] = load_after

    return {
        "id": workload["id"],
        "description": workload["description"],
        "args": workload["args"],
        "args_template_string": shlex.join(workload["args"]),
        "export_suffix": workload.get("export_suffix"),
        "argv_templates": {
            "candidate": workload_argv_template_fn("candidate", workload),
            "reference": workload_argv_template_fn("reference", workload),
        },
        "samples_requested": args.samples,
        "warmup_invocations_requested": args.warmup_invocations,
        "warmup_invocations": warmup_records,
        "warmup_policy": (
            "Discarded external wait4 invocations before the sample loop: "
            "candidate and reference each run the same workload argv once "
            "before timed samples begin."
        ),
        "valgrind_traces_per_tool": valgrind_traces_per_tool,
        "sample_order": sample_order,
        "order_policy": (
            "Alternating by sample index and trace index: candidate-first on "
            "even indexes and reference-first on odd indexes."
        ),
        "loadavg_before": load_before,
        "loadavg_after": load_after,
        "candidate": tool_blocks["candidate"],
        "reference": tool_blocks["reference"],
        "aborted": abort_state["abort"],
        "abort_reason": abort_state["reason"],
    }


def run_workload_tool_overhead(
    make_direct_residual_fn,
    make_shell_residual_record_fn,
    parse_csv_report_fn,
    parse_time_report_fn,
    record_failure_fn,
    run_bounded_invocation_fn,
    summarize_metrics_fn,
    external_metrics,
    tool_process_metrics,
    direct_residual_metrics,
    gnu_time_path,
    residual_label,
    shell_non_separable_reason,
    workload: dict,
    tools: dict[str, Path],
    args: argparse.Namespace,
    environment: dict[str, str],
    tmpdir: Path,
    deadline: float,
    failures: list[dict],
    abort_state: dict,
) -> dict:
    block = {
        "id": workload["id"],
        "description": workload["description"],
        "mode": workload["mode"],
        "args": workload["args"],
        "recorded_runs": workload["runs"],
        "samples_requested": args.samples,
        "order_policy": (
            "Alternating by sample index: candidate-first on even sample "
            "indexes and reference-first on odd sample indexes."
        ),
        "two_invocation_policy": (
            "Each sample runs two bounded invocations per tool with the same "
            "tool/workload arguments and different temporary CSV paths: one "
            "external wait4/CSV invocation and one /usr/bin/time tool-process "
            "peak-RSS invocation."
        ),
        "direct_mode_tool_only_cpu_separable": workload["mode"] == "direct",
        "tool_only_cpu_note": (
            residual_label
            if workload["mode"] == "direct"
            else shell_non_separable_reason
        ),
        "loadavg_before": read_loadavg(),
        "order_sequence": [],
        "samples": {"candidate": [], "reference": []},
        "summaries": {},
        "failures": [],
        "aborted": False,
        "abort_reason": None,
    }

    for sample_index in range(args.samples):
        if abort_state["abort"]:
            break
        order = order_for_index(sample_index)
        block["order_sequence"].append(order)
        for position, tool in enumerate(order):
            if abort_state["abort"]:
                break
            tool_path = tools[tool]
            external_csv = (
                tmpdir / f"{workload['id']}-{tool}-s{sample_index}-external.csv"
            )
            time_csv = (
                tmpdir / f"{workload['id']}-{tool}-s{sample_index}-time.csv"
            )
            time_report = (
                tmpdir / f"{workload['id']}-{tool}-s{sample_index}.time"
            )
            external = run_bounded_invocation_fn(
                workload_argv(tool_path, workload, external_csv),
                args.timeout_seconds,
                environment,
                deadline,
            )
            csv_report, csv_failure, _ = parse_csv_report_fn(external_csv)
            external_record = dict(external)
            external_record.update(
                {
                    "csv_path": str(external_csv),
                    "reported_csv": csv_report,
                    "csv_parse_failure": csv_failure,
                }
            )
            if external["failure"]:
                record_failure_fn(
                    failures,
                    f"{workload['id']}.external_cpu",
                    tool,
                    sample_index,
                    external["failure_detail"],
                    external,
                )
                block["failures"].append(
                    {
                        "tool": tool,
                        "sample_index": sample_index,
                        "phase": "external_cpu",
                        "failure_detail": external["failure_detail"],
                    }
                )
                if (
                    external.get("timed_out")
                    or external.get("spawn_error")
                    or external.get("wait_error")
                    or external.get("deadline_exceeded")
                ):
                    abort_state["abort"] = True
                    abort_state["reason"] = external["failure_detail"]
            if csv_failure is not None:
                record_failure_fn(
                    failures,
                    f"{workload['id']}.external_csv_parse",
                    tool,
                    sample_index,
                    csv_failure,
                    external,
                )
                block["failures"].append(
                    {
                        "tool": tool,
                        "sample_index": sample_index,
                        "phase": "external_csv_parse",
                        "failure_detail": csv_failure,
                    }
                )

            time_argv = [
                gnu_time_path,
                "-o",
                str(time_report),
                "-v",
                *workload_argv(tool_path, workload, time_csv),
            ]
            time_external = run_bounded_invocation_fn(
                time_argv,
                args.timeout_seconds,
                environment,
                deadline,
            )
            time_parsed = None
            time_parse_failure = None
            if time_report.is_file():
                try:
                    time_parsed = parse_time_report_fn(
                        time_report.read_text(encoding="utf-8")
                    )
                    if time_parsed["exit_status"] != 0:
                        time_parse_failure = (
                            "time report Exit status is "
                            f"{time_parsed['exit_status']}"
                        )
                    elif (
                        time_external["exit_code"] is not None
                        and time_external["exit_code"] != 0
                    ):
                        time_parse_failure = (
                            f"/usr/bin/time invocation exited with status "
                            f"{time_external['exit_code']}"
                        )
                except (OSError, ValueError) as exc:
                    time_parse_failure = f"time report parse failed: {exc}"
            else:
                time_parse_failure = "time report file was not created"

            time_csv_report, time_csv_failure, _ = parse_csv_report_fn(time_csv)
            time_record = dict(time_external)
            time_record.update(
                {
                    "time_report_path": str(time_report),
                    "parsed_time_report": time_parsed,
                    "time_report_parse_failure": time_parse_failure,
                    "csv_path": str(time_csv),
                    "reported_csv": time_csv_report,
                    "csv_parse_failure": time_csv_failure,
                    "tool_reported_child_memory_peak_resident_mean": (
                        time_csv_report["memory_peak_resident_mean"]
                        if time_csv_report
                        else None
                    ),
                    "tool_reported_child_memory_peak_resident_unit": (
                        time_csv_report["memory_peak_resident_unit"]
                        if time_csv_report
                        else None
                    ),
                }
            )
            if time_external["failure"]:
                record_failure_fn(
                    failures,
                    f"{workload['id']}.tool_process_rss",
                    tool,
                    sample_index,
                    time_external["failure_detail"],
                    time_external,
                )
                block["failures"].append(
                    {
                        "tool": tool,
                        "sample_index": sample_index,
                        "phase": "tool_process_rss",
                        "failure_detail": time_external["failure_detail"],
                    }
                )
                if (
                    time_external.get("timed_out")
                    or time_external.get("spawn_error")
                    or time_external.get("wait_error")
                    or time_external.get("deadline_exceeded")
                ):
                    abort_state["abort"] = True
                    abort_state["reason"] = time_external["failure_detail"]
            if time_parse_failure is not None:
                record_failure_fn(
                    failures,
                    f"{workload['id']}.time_report_parse",
                    tool,
                    sample_index,
                    time_parse_failure,
                    time_external,
                )
                block["failures"].append(
                    {
                        "tool": tool,
                        "sample_index": sample_index,
                        "phase": "time_report_parse",
                        "failure_detail": time_parse_failure,
                    }
                )
            if time_csv_failure is not None:
                record_failure_fn(
                    failures,
                    f"{workload['id']}.time_csv_parse",
                    tool,
                    sample_index,
                    time_csv_failure,
                    time_external,
                )
                block["failures"].append(
                    {
                        "tool": tool,
                        "sample_index": sample_index,
                        "phase": "time_csv_parse",
                        "failure_detail": time_csv_failure,
                    }
                )

            if workload["mode"] == "direct" and csv_report is not None:
                residual = make_direct_residual_fn(
                    external, csv_report, workload["runs"]
                )
            elif workload["mode"] == "shell" and csv_report is not None:
                residual = make_shell_residual_record_fn(external, csv_report)
            else:
                residual = None

            sample_failure_details = [
                detail
                for detail in (
                    external["failure_detail"],
                    time_external["failure_detail"],
                    csv_failure,
                    time_parse_failure,
                    time_csv_failure,
                )
                if detail is not None
            ]
            sample = {
                "sample_index": sample_index,
                "tool": tool,
                "position_in_pair": position,
                "pair_order": order_name(order),
                "external_cpu_invocation": external_record,
                "direct_cpu_residual": residual,
                "tool_process_rss_invocation": time_record,
                "failure": bool(sample_failure_details),
                "failure_detail": (
                    "; ".join(sample_failure_details)
                    if sample_failure_details
                    else None
                ),
            }
            block["samples"][tool].append(sample)

    if abort_state["abort"]:
        block["aborted"] = True
        block["abort_reason"] = abort_state["reason"]

    for tool in ("candidate", "reference"):
        records = block["samples"][tool]
        summaries = {
            "external_wait4": summarize_metrics_fn(
                records,
                external_metrics,
                extractor=lambda record, metric: record[
                    "external_cpu_invocation"
                ].get(metric),
            ),
            "reported_csv_external_invocation": summarize_metrics_fn(
                records,
                {
                    "time_wall_clock_mean": "tool CSV unit",
                    "time_cpu_mean": "tool CSV unit",
                    "time_user_mean": "tool CSV unit",
                    "time_system_mean": "tool CSV unit",
                    "memory_peak_resident_mean": "tool CSV unit",
                },
                extractor=lambda record, metric: (
                    (record["external_cpu_invocation"].get("reported_csv") or {})
                    .get(metric)
                ),
            ),
            "tool_process_rss_invocation": summarize_metrics_fn(
                records,
                {
                    **tool_process_metrics,
                    "tool_reported_child_memory_peak_resident_mean": "B",
                },
                extractor=lambda record, metric: (
                    record["tool_process_rss_invocation"]["parsed_time_report"].get(
                        metric
                    )
                    if metric in tool_process_metrics
                    and record["tool_process_rss_invocation"].get(
                        "parsed_time_report"
                    )
                    else record["tool_process_rss_invocation"].get(metric)
                    if metric == "tool_reported_child_memory_peak_resident_mean"
                    else None
                ),
            ),
        }
        if workload["mode"] == "direct":
            summaries["direct_cpu_residuals"] = summarize_metrics_fn(
                records,
                direct_residual_metrics,
                extractor=lambda record, metric: (
                    (record.get("direct_cpu_residual") or {}).get(metric)
                ),
            )
        else:
            summaries["direct_cpu_residuals"] = None
            summaries["shell_mode_reported_adjusted_cpu"] = summarize_metrics_fn(
                records,
                {
                    "reported_adjusted_time_user_mean": "tool CSV unit",
                    "reported_adjusted_time_system_mean": "tool CSV unit",
                    "reported_adjusted_time_cpu_mean": "tool CSV unit",
                },
                extractor=lambda record, metric: (
                    (record.get("direct_cpu_residual") or {}).get(metric)
                ),
            )
        block["summaries"][tool] = summaries

    block["loadavg_after"] = read_loadavg()
    return block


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


def add_binary_arguments(
    parser: argparse.ArgumentParser,
    default_reference: str,
    pinned: bool = False,
    include_candidate: bool = True,
) -> None:
    if include_candidate:
        parser.add_argument(
            "--candidate",
            default="./bin/hyperfart",
            help="Candidate binary path (default: ./bin/hyperfart).",
        )
    label = "Pinned reference" if pinned else "Reference"
    parser.add_argument(
        "--reference",
        default=default_reference,
        help=f"{label} binary path (default: {default_reference}).",
    )


def add_timeout_seconds_argument(
    parser: argparse.ArgumentParser,
    default: float = 30.0,
    help: str | None = None,
) -> None:
    if help is None:
        help = f"Per-invocation timeout in seconds (default: {default:g})."
    parser.add_argument("--timeout-seconds", type=float, default=default, help=help)


def add_reference_identity_options(
    parser: argparse.ArgumentParser,
    reference_pin: str,
    reference_build_command: str,
    reference_toolchain: str,
) -> None:
    parser.add_argument(
        "--reference-pin",
        default=reference_pin,
        help="Pinned reference source commit recorded in the evidence.",
    )
    parser.add_argument(
        "--reference-build-command",
        default=reference_build_command,
        help="Reference build command recorded in the evidence.",
    )
    parser.add_argument(
        "--reference-toolchain",
        default=reference_toolchain,
        help="Reference Rust toolchain recorded in the evidence.",
    )


def add_reference_expected_options(
    parser: argparse.ArgumentParser,
    reference_sha256: str,
    reference_size_bytes: int,
) -> None:
    parser.add_argument(
        "--expected-reference-sha256",
        default=reference_sha256,
        help="Expected reference binary sha256.",
    )
    parser.add_argument(
        "--expected-reference-size",
        type=int,
        default=reference_size_bytes,
        help="Expected reference binary size in bytes.",
    )
