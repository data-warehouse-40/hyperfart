#!/usr/bin/env python3
"""Separate shell-mode parent tool CPU from shell/child CPU on Linux x86_64.

The script measures the hyperfart candidate and a pinned hyperfine 2.0.0
reference binary on two shell-mode workloads.  External total CPU comes from
os.posix_spawn plus os.wait4 rusage, which includes CPU used by waited
descendants.  Parent-only tool CPU comes from
`perf stat -j --no-inherit -e task-clock:u,cycles:u,instructions:u`, which
excludes descendants.  Derived child CPU is the unclamped difference between
the two separate invocations.

The script uses only the Python 3 standard library plus the system perf
utility.  It does not build or modify the candidate or reference binary.

Usage:
  python3 bench/shell-cpu-separation-linux-x86_64.py \
    --samples 20 --output bench/shell-cpu-separation-linux-x86_64.json
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import os
import platform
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


CANDIDATE_SHA256 = "aba5c16f011be749ece02b67e94c6e3bf61636d46684d383cb7294523b6f1ff8"
CANDIDATE_SIZE_BYTES = 390088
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
PERF_EVENTS = ("task-clock:u", "cycles:u", "instructions:u")
PERF_EVENT_SPEC = ",".join(PERF_EVENTS)

WORKLOADS = [
    {
        "id": "shell_true_r20",
        "mode": "shell",
        "runs": 20,
        "args": ["-S", "--warmup", "0", "--runs", "20", "true"],
        "description": (
            "Shell mode (-S), 20 runs of true, no warmup, with explicit "
            "metrics and CSV export, using the existing tool-overhead "
            "protocol argument construction."
        ),
    },
    {
        "id": "shell_sleep005_r10",
        "mode": "shell",
        "runs": 10,
        "args": ["-S", "--warmup", "0", "--runs", "10", "sleep 0.05"],
        "description": (
            "Shell mode (-S), 10 runs of one positional command argument "
            "'sleep 0.05' with no warmup, with explicit metrics and CSV "
            "export, using the existing tool-overhead protocol argument "
            "construction."
        ),
    },
]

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

LOCALE_CONTROL_REPETITIONS = 5
LOCALE_CONTROL_EMPTY_SHELLS = 50
LOCALE_CONTROL_TRUE_SHELLS = 20
BUSY_GRANDCHILD_SECONDS = 0.15
BUSY_GRANDCHILD_REPETITIONS = 3
NO_CHILD_DEBUG_REPETITIONS = 3
NO_CHILD_DEBUG_ARGV = [
    "--debug-mode",
    "--runs",
    "50",
    "--style",
    "none",
    "sleep 0.001",
]

DERIVED_CHILD_LABEL = (
    "Derived child CPU is an estimate, not a pure decomposition: it is the "
    "difference between external wait4 total CPU and parent-only perf "
    "task-clock from two separate invocations. It includes shell and child "
    "CPU plus any wait4-versus-task-clock accounting mismatch and timer "
    "granularity. CSV export work is included in the parent tool CPU. Values "
    "are unclamped; negative values are recorded as observed."
)

SUMMARY_METRICS = {
    "wall_seconds": "s",
    "external_user_seconds": "s",
    "external_system_seconds": "s",
    "external_total_cpu_seconds": "s",
    "parent_task_clock_seconds": "s",
    "parent_cycles": "count",
    "parent_instructions": "count",
    "derived_child_cpu_seconds": "s",
}

PAIRED_METRICS = {
    "parent_task_clock_seconds": "s",
    "parent_cycles": "count",
    "parent_instructions": "count",
    "external_total_cpu_seconds": "s",
    "derived_child_cpu_seconds": "s",
}


def utc_now() -> str:
    return (
        datetime.datetime.now(datetime.timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def run_command(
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


def version_record(argv: list[str]) -> dict:
    result = run_command(argv)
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


def describe_binary(path: Path) -> dict:
    resolved = path.resolve()
    size_bytes = resolved.stat().st_size
    version = version_record([str(resolved), "--version"])
    file_result = run_command(["file", str(resolved)])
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


def parse_os_release() -> dict | None:
    path = Path("/etc/os-release")
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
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


def read_cpu_model() -> str | None:
    try:
        text = Path("/proc/cpuinfo").read_text(encoding="utf-8")
    except OSError:
        return None
    for line in text.splitlines():
        if line.startswith("model name") and ":" in line:
            return line.split(":", 1)[1].strip()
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


def collect_host() -> dict:
    uname_result = run_command(["uname", "-srmo"])
    uname_output = uname_result.get("stdout", "").strip()
    return {
        "captured_utc": utc_now(),
        "uname_srmo": uname_output or None,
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
        "resolved_tool_paths": {
            "perf": shutil.which("perf"),
            "true": shutil.which("true"),
            "sleep": shutil.which("sleep"),
            "sh": shutil.which("sh"),
        },
        "hostname": platform.node(),
    }


def collect_toolchain() -> dict:
    commands = {
        "gfortran": ["gfortran", "--version"],
        "gcc": ["gcc", "--version"],
        "make": ["make", "--version"],
        "strip": ["strip", "--version"],
        "file": ["file", "--version"],
        "locale": ["locale"],
    }
    versions = {name: version_record(argv) for name, argv in commands.items()}
    return {
        "versions": versions,
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "full_version": sys.version,
            "executable": sys.executable,
        },
    }


def check_platform_and_perf() -> dict:
    if platform.system() != "Linux" or platform.machine() not in (
        "x86_64",
        "amd64",
    ):
        raise RuntimeError(
            "this measurement script requires Linux x86_64; observed "
            f"{platform.system()} {platform.machine()}"
        )
    perf_path = shutil.which("perf")
    if perf_path is None:
        raise RuntimeError("perf was not found on PATH")
    resolved = Path(perf_path).resolve()
    if not resolved.is_file() or not os.access(resolved, os.X_OK):
        raise RuntimeError(f"perf is missing or not executable: {resolved}")
    version = version_record([str(resolved), "--version"])
    if version.get("exit_code") != 0:
        raise RuntimeError(
            f"perf --version failed: {version.get('full_output')!r}"
        )
    return {
        "path": perf_path,
        "resolved_path": str(resolved),
        "version": version,
        "version_first_line": version.get("first_line"),
        "perf_event_paranoid": read_perf_event_paranoid(),
    }


def locale_snapshot(environment: dict[str, str]) -> dict:
    return {
        name: {
            "present": name in environment,
            "value": environment.get(name),
        }
        for name in LOCALE_VARIABLES
    }


def build_effective_environment(original: dict[str, str]) -> dict[str, str]:
    environment = dict(original)
    environment.pop("LC_ALL", None)
    environment["LC_NUMERIC"] = "C"
    return environment


def collect_locale_record(
    original_environment: dict[str, str],
    effective_environment: dict[str, str],
) -> dict:
    original_locale = run_command(["locale"], environment=original_environment)
    effective_locale = run_command(["locale"], environment=effective_environment)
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


def collect_reference_provenance(args: argparse.Namespace, reference: dict) -> dict:
    reference_parents = Path(args.reference).resolve().parents
    source_dir = (
        reference_parents[2]
        if len(reference_parents) > 2
        else reference_parents[-1]
    )
    source_commit = None
    git_available = (source_dir / ".git").exists()
    if git_available:
        git_result = run_command(
            ["git", "-C", str(source_dir), "rev-parse", "HEAD"]
        )
        if git_result.get("exit_code") == 0:
            source_commit = git_result.get("stdout", "").strip()
    return {
        "reference_path": reference.get("resolved_path"),
        "reference_version": reference.get("version_output"),
        "expected_version": REFERENCE_VERSION,
        "version_matches_expected": (
            reference.get("version_output") == REFERENCE_VERSION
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
        "stripped_matches_expected": reference.get("stripped_state") == "stripped",
    }


def collect_candidate_provenance(args: argparse.Namespace, candidate: dict) -> dict:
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


def instrument_description(args: argparse.Namespace) -> dict:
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
        "derived_child_cpu_label": DERIVED_CHILD_LABEL,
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


def summarize(values: list[float | None]) -> dict:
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


def summarize_metrics(records: list[dict], metrics: dict[str, str]) -> dict:
    result = {}
    for metric, unit in metrics.items():
        values = [
            record.get("summary_values", {}).get(metric)
            for record in records
        ]
        summary = summarize(values)
        summary["unit"] = unit
        result[metric] = summary
    return result


def paired_comparison(
    candidate: list[float | None],
    reference: list[float | None],
    unit: str,
) -> dict:
    pairs = [
        (float(c), float(r))
        for c, r in zip(candidate, reference)
        if c is not None and r is not None
    ]
    n = len(pairs)
    differences = [c - r for c, r in pairs]
    result = {
        "unit": unit,
        "n_pairs": n,
        "difference_definition": "candidate minus reference per sample index",
        "paired_sd_definition": "sample standard deviation of differences, divisor n - 1",
        "candidate_mean": statistics.fmean(c for c, _ in pairs) if n else None,
        "reference_mean": statistics.fmean(r for _, r in pairs) if n else None,
        "mean_difference": statistics.fmean(differences) if n else None,
        "paired_sd": statistics.stdev(differences) if n >= 2 else None,
        "standard_error": None,
        "t": None,
        "percent_change": None,
    }
    if n >= 2 and result["paired_sd"] is not None:
        standard_error = result["paired_sd"] / math.sqrt(n)
        result["standard_error"] = standard_error
        if standard_error > 0:
            result["t"] = result["mean_difference"] / standard_error
        if result["reference_mean"]:
            result["percent_change"] = (
                result["mean_difference"] / result["reference_mean"] * 100.0
            )
    return result


def run_bounded_invocation(
    argv: list[str],
    timeout_seconds: float,
    environment: dict[str, str],
    deadline: float,
    stderr_path: Path | None = None,
) -> dict:
    """Spawn argv, redirect streams, and reap with wait4."""
    base = {
        "argv": argv,
        "argv_string": shlex.join(argv),
        "started_utc": utc_now(),
        "timed_out": False,
        "failure": False,
        "failure_detail": None,
        "captured_stderr_path": str(stderr_path) if stderr_path else None,
    }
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
            json_errors.append(f"JSON line lacks event or counter-value: {line[:200]}")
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


def parse_perf_result(
    perf_external: dict,
    stderr_text: str,
    stderr_path: Path | None,
) -> dict:
    parsed = parse_perf_stderr(stderr_text)
    result = {
        "events": parsed["events"],
        "json_errors": parsed["json_errors"],
        "non_json_lines": parsed["non_json_lines"],
        "parse_failure": None,
        "task_clock_seconds": None,
        "cycles": None,
        "instructions": None,
    }
    if stderr_path is not None and not stderr_path.is_file():
        result["parse_failure"] = "perf stderr capture file was not created"
        return result
    failures: list[str] = []
    if parsed["json_errors"]:
        failures.extend(parsed["json_errors"])
    observed_events = set(parsed["events"])
    expected_events = set(PERF_EVENTS)
    if observed_events != expected_events:
        failures.append(
            "perf events mismatch: expected "
            f"{sorted(expected_events)}, observed {sorted(observed_events)}"
        )
    if perf_external.get("exit_code") != 0:
        failures.append(
            f"perf invocation exit status is {perf_external.get('exit_code')}"
        )
    if failures:
        result["parse_failure"] = "; ".join(failures)
        return result
    try:
        task_clock_obj = parsed["events"]["task-clock:u"]
        task_clock_unit = task_clock_obj.get("unit")
        if task_clock_unit != "msec":
            raise ValueError(
                f"task-clock unit is {task_clock_unit!r}, expected 'msec'"
            )
        task_clock_msec = float(task_clock_obj["counter-value"])
        cycles = float(parsed["events"]["cycles:u"]["counter-value"])
        instructions = float(
            parsed["events"]["instructions:u"]["counter-value"]
        )
    except (TypeError, ValueError, KeyError) as exc:
        result["parse_failure"] = f"perf value parse failed: {exc}"
        return result
    result["task_clock_seconds"] = task_clock_msec / 1000.0
    result["cycles"] = cycles
    result["instructions"] = instructions
    return result


def record_failure(
    failures: list[dict],
    block: str,
    tool: str,
    index: int | None,
    detail: str,
    invocation: dict | None = None,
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


def workload_argv(
    tool_path: Path,
    workload: dict,
    csv_path: Path | None,
) -> list[str]:
    args = list(workload["args"])
    command = args[-1:]
    leading = args[:-1]
    argv = [str(tool_path), "--style", "none", "--metrics", METRICS_LIST]
    argv.extend(leading)
    if csv_path is not None:
        argv.extend(["--export-csv", str(csv_path)])
    argv.extend(command)
    return argv


def workload_template(tool_label: str, workload: dict) -> dict:
    tool_token = f"<{tool_label} path>"
    args = list(workload["args"])
    command = args[-1:]
    leading = args[:-1]
    base = [tool_token, "--style", "none", "--metrics", METRICS_LIST]
    base.extend(leading)
    base.extend(["--export-csv", "<fresh-temp-csv>"])
    base.extend(command)
    perf_argv = [
        "<perf path>",
        "stat",
        "-j",
        "--no-inherit",
        "-e",
        PERF_EVENT_SPEC,
        *base,
    ]
    return {
        "tool": tool_label,
        "measurement_argv_template": base,
        "measurement_argv_string": shlex.join(base),
        "perf_argv_template": perf_argv,
        "perf_argv_string": shlex.join(perf_argv),
    }


def order_for_index(index: int) -> list[str]:
    if index % 2 == 0:
        return ["candidate", "reference"]
    return ["reference", "candidate"]


def order_name(order: list[str]) -> str:
    return "candidate_first" if order[0] == "candidate" else "reference_first"


def busy_grandchild_snippet() -> str:
    return (
        "import os,time\n"
        "pid=os.fork()\n"
        "if pid==0:\n"
        f" end=time.monotonic()+{BUSY_GRANDCHILD_SECONDS}\n"
        " x=0\n"
        " while time.monotonic()<end:\n"
        "  x+=1\n"
        " os._exit(0)\n"
        "os.waitpid(pid,0)\n"
    )


def run_busy_grandchild_control(
    perf_path: str,
    environment: dict[str, str],
    timeout_seconds: float,
    deadline: float,
    tmpdir: Path,
    failures: list[dict],
    abort_state: dict,
) -> dict:
    snippet = busy_grandchild_snippet()
    python_argv = [sys.executable, "-c", snippet]
    externals = []
    parents = []
    records = []
    for index in range(BUSY_GRANDCHILD_REPETITIONS):
        if abort_state["abort"]:
            break
        external_argv = python_argv
        perf_argv = [
            perf_path,
            "stat",
            "-j",
            "--no-inherit",
            "-e",
            "task-clock:u",
            *python_argv,
        ]
        external = run_bounded_invocation(
            external_argv, timeout_seconds, environment, deadline
        )
        stderr_path = tmpdir / f"busy-grandchild-perf-{index}.stderr"
        perf_external = run_bounded_invocation(
            perf_argv, timeout_seconds, environment, deadline, stderr_path
        )
        stderr_text = (
            stderr_path.read_text(encoding="utf-8", errors="replace")
            if stderr_path.is_file()
            else ""
        )
        perf_parse = parse_perf_stderr(stderr_text)
        task_clock = None
        parse_failure = None
        task_clock_obj = perf_parse["events"].get("task-clock:u")
        if perf_external.get("exit_code") != 0:
            parse_failure = (
                f"perf busy-grandchild invocation exit status "
                f"{perf_external.get('exit_code')}"
            )
        elif perf_parse["json_errors"]:
            parse_failure = "; ".join(perf_parse["json_errors"])
        elif task_clock_obj is None:
            parse_failure = "perf busy-grandchild task-clock:u missing"
        else:
            try:
                obj = task_clock_obj
                if obj.get("unit") != "msec":
                    raise ValueError(
                        f"task-clock unit is {obj.get('unit')!r}, expected 'msec'"
                    )
                task_clock = float(obj["counter-value"]) / 1000.0
            except (TypeError, ValueError, KeyError) as exc:
                parse_failure = f"perf busy-grandchild parse failed: {exc}"
        detail_parts = [
            item
            for item in (
                external.get("failure_detail"),
                perf_external.get("failure_detail"),
                parse_failure,
            )
            if item
        ]
        if detail_parts:
            detail = "; ".join(detail_parts)
            record_failure(
                failures,
                "controls.busy_grandchild",
                "python",
                index,
                detail,
                external,
            )
            abort_state["abort"] = True
            abort_state["reason"] = detail
        record = {
            "index": index,
            "external_wait4_invocation": external,
            "perf_invocation": perf_external,
            "perf_non_json_lines": perf_parse["non_json_lines"],
            "perf_parse_failure": parse_failure,
            "external_wait4_cpu_seconds": external.get("cpu_total_seconds"),
            "parent_perf_task_clock_seconds": task_clock,
            "busy_grandchild_duration_seconds": BUSY_GRANDCHILD_SECONDS,
        }
        if (
            record["external_wait4_cpu_seconds"] is not None
            and task_clock is not None
        ):
            externals.append(record["external_wait4_cpu_seconds"])
            parents.append(task_clock)
            record["external_to_parent_task_clock_ratio"] = (
                record["external_wait4_cpu_seconds"] / task_clock
                if task_clock > 0
                else None
            )
        records.append(record)

    external_summary = summarize(externals)
    parent_summary = summarize(parents)
    passed = False
    reason = None
    if len(externals) == BUSY_GRANDCHILD_REPETITIONS and len(parents) == (
        BUSY_GRANDCHILD_REPETITIONS
    ):
        external_mean = external_summary["mean"]
        parent_mean = parent_summary["mean"]
        passed = (
            external_mean >= 0.08
            and parent_mean < 0.05
            and external_mean > 2.0 * parent_mean
        )
        if not passed:
            reason = (
                "busy-grandchild control contradicted descendant-inclusive and "
                "parent-only semantics: external wait4 mean "
                f"{external_mean} s, parent perf task-clock mean "
                f"{parent_mean} s"
            )
    else:
        reason = "busy-grandchild control did not complete all repetitions"
    if not passed and reason:
        record_failure(
            failures, "controls.busy_grandchild", "python", None, reason
        )
        abort_state["abort"] = True
        abort_state["reason"] = reason
    return {
        "description": (
            "A direct Python child forks and waits for a busy grandchild of "
            f"about {BUSY_GRANDCHILD_SECONDS} s. wait4 rusage includes the "
            "waited grandchild; perf stat --no-inherit task-clock reports "
            "the direct Python child only."
        ),
        "python_executable": sys.executable,
        "snippet": snippet,
        "repetitions_requested": BUSY_GRANDCHILD_REPETITIONS,
        "samples": records,
        "summary": {
            "external_wait4_cpu_seconds": external_summary,
            "parent_perf_task_clock_seconds": parent_summary,
        },
        "pass_criteria": (
            "External wait4 mean >= 0.08 s, parent perf task-clock mean < "
            "0.05 s, and external mean > 2 * parent mean, with all "
            "invocations exiting 0 and all perf JSON lines parsing."
        ),
        "passed": passed,
        "failure_detail": reason,
    }


def run_no_child_debug_control(
    candidate_path: Path,
    perf_path: str,
    environment: dict[str, str],
    timeout_seconds: float,
    deadline: float,
    tmpdir: Path,
    failures: list[dict],
    abort_state: dict,
) -> dict:
    argv = [str(candidate_path), *NO_CHILD_DEBUG_ARGV]
    externals = []
    parents = []
    differences = []
    records = []
    for index in range(NO_CHILD_DEBUG_REPETITIONS):
        if abort_state["abort"]:
            break
        perf_argv = [
            perf_path,
            "stat",
            "-j",
            "--no-inherit",
            "-e",
            "task-clock:u",
            *argv,
        ]
        external = run_bounded_invocation(
            argv, timeout_seconds, environment, deadline
        )
        stderr_path = tmpdir / f"no-child-debug-perf-{index}.stderr"
        perf_external = run_bounded_invocation(
            perf_argv, timeout_seconds, environment, deadline, stderr_path
        )
        stderr_text = (
            stderr_path.read_text(encoding="utf-8", errors="replace")
            if stderr_path.is_file()
            else ""
        )
        perf_parse = parse_perf_stderr(stderr_text)
        task_clock = None
        parse_failure = None
        task_clock_obj = perf_parse["events"].get("task-clock:u")
        if perf_external.get("exit_code") != 0:
            parse_failure = (
                "perf no-child control invocation exit status "
                f"{perf_external.get('exit_code')}"
            )
        elif perf_parse["json_errors"]:
            parse_failure = "; ".join(perf_parse["json_errors"])
        elif task_clock_obj is None:
            parse_failure = "perf no-child control task-clock:u missing"
        else:
            try:
                if task_clock_obj.get("unit") != "msec":
                    raise ValueError(
                        "task-clock unit is "
                        f"{task_clock_obj.get('unit')!r}, expected 'msec'"
                    )
                task_clock = float(task_clock_obj["counter-value"]) / 1000.0
            except (TypeError, ValueError, KeyError) as exc:
                parse_failure = f"perf no-child control parse failed: {exc}"
        detail_parts = [
            item
            for item in (
                external.get("failure_detail"),
                perf_external.get("failure_detail"),
                parse_failure,
            )
            if item
        ]
        if detail_parts:
            detail = "; ".join(detail_parts)
            record_failure(
                failures,
                "controls.no_child_debug",
                "candidate",
                index,
                detail,
                external,
            )
            abort_state["abort"] = True
            abort_state["reason"] = detail
        record = {
            "index": index,
            "measurement_argv": argv,
            "measurement_argv_string": shlex.join(argv),
            "external_wait4_invocation": external,
            "perf_invocation": perf_external,
            "perf_non_json_lines": perf_parse["non_json_lines"],
            "perf_parse_failure": parse_failure,
            "external_wait4_cpu_seconds": external.get("cpu_total_seconds"),
            "parent_perf_task_clock_seconds": task_clock,
        }
        if (
            record["external_wait4_cpu_seconds"] is not None
            and task_clock is not None
        ):
            external_value = record["external_wait4_cpu_seconds"]
            difference = abs(external_value - task_clock)
            record["absolute_difference_seconds"] = difference
            externals.append(external_value)
            parents.append(task_clock)
            differences.append(difference)
        records.append(record)

    external_summary = summarize(externals)
    parent_summary = summarize(parents)
    difference_summary = summarize(differences)
    passed = False
    reason = None
    if len(differences) == NO_CHILD_DEBUG_REPETITIONS:
        passed = all(value < 0.001 for value in differences)
        if not passed:
            reason = (
                "no-child debug control exceeded sub-millisecond agreement: "
                f"absolute differences {differences}"
            )
    else:
        reason = "no-child debug control did not complete all repetitions"
    if not passed and reason:
        record_failure(
            failures, "controls.no_child_debug", "candidate", None, reason
        )
        abort_state["abort"] = True
        abort_state["reason"] = reason
    return {
        "description": (
            "Candidate debug mode with --runs 50 and sleep 0.001 launches no "
            "child process; external wait4 CPU and parent perf task-clock "
            "must agree within 1 ms."
        ),
        "measurement_argv": argv,
        "measurement_argv_string": shlex.join(argv),
        "repetitions_requested": NO_CHILD_DEBUG_REPETITIONS,
        "samples": records,
        "summary": {
            "external_wait4_cpu_seconds": external_summary,
            "parent_perf_task_clock_seconds": parent_summary,
            "absolute_difference_seconds": difference_summary,
        },
        "pass_criteria": (
            "Every repetition has |external wait4 CPU - parent perf "
            "task-clock| < 0.001 s, with all invocations exiting 0 and all "
            "perf JSON lines parsing."
        ),
        "passed": passed,
        "failure_detail": reason,
    }


def measure_shell_batch_cpu(
    environment: dict[str, str],
    timeout_seconds: float,
    deadline: float,
) -> tuple[float | None, str | None]:
    total_cpu = 0.0
    argvs = [
        ["/bin/sh", "-c", ""] for _ in range(LOCALE_CONTROL_EMPTY_SHELLS)
    ] + [
        ["/bin/sh", "-c", "true"] for _ in range(LOCALE_CONTROL_TRUE_SHELLS)
    ]
    for index, argv in enumerate(argvs):
        if time.monotonic() > deadline:
            return None, "global time budget exceeded during locale control shell batch"
        invocation = run_bounded_invocation(
            argv, timeout_seconds, environment, deadline
        )
        if invocation["failure"]:
            return None, (
                f"locale control shell spawn {index} failed: "
                f"{invocation['failure_detail']}"
            )
        total_cpu += invocation["cpu_total_seconds"]
    return total_cpu, None


def run_locale_control(
    original_environment: dict[str, str],
    timeout_seconds: float,
    deadline: float,
    failures: list[dict],
    abort_state: dict,
) -> dict:
    mode_environments = {
        "inherited": dict(original_environment),
        "lc_numeric_c": build_effective_environment(original_environment),
        "lc_all_c": {
            key: value
            for key, value in original_environment.items()
            if key != "LC_ALL"
        },
    }
    mode_environments["lc_all_c"]["LC_ALL"] = "C"
    values: dict[str, list[float]] = {
        mode: [] for mode in mode_environments
    }
    records = []
    for repetition in range(LOCALE_CONTROL_REPETITIONS):
        if abort_state["abort"]:
            break
        modes = list(mode_environments)
        rotation = repetition % len(modes)
        ordered_modes = modes[rotation:] + modes[:rotation]
        for mode in ordered_modes:
            if abort_state["abort"]:
                break
            total_cpu, error = measure_shell_batch_cpu(
                mode_environments[mode], timeout_seconds, deadline
            )
            if error:
                record_failure(
                    failures, "controls.locale", "sh", repetition, error
                )
                abort_state["abort"] = True
                abort_state["reason"] = error
                records.append(
                    {
                        "repetition": repetition,
                        "mode": mode,
                        "total_cpu_seconds": None,
                        "failure": error,
                    }
                )
                continue
            values[mode].append(total_cpu)
            records.append(
                {
                    "repetition": repetition,
                    "mode": mode,
                    "total_cpu_seconds": total_cpu,
                    "shell_count": (
                        LOCALE_CONTROL_EMPTY_SHELLS
                        + LOCALE_CONTROL_TRUE_SHELLS
                    ),
                }
            )
    summaries = {
        mode: summarize(mode_values)
        for mode, mode_values in values.items()
    }
    inherited_mean = summaries["inherited"]["mean"]
    lc_numeric_mean = summaries["lc_numeric_c"]["mean"]
    lc_all_mean = summaries["lc_all_c"]["mean"]
    ratios = {}
    passed = False
    reason = None
    if (
        len(values["inherited"]) == LOCALE_CONTROL_REPETITIONS
        and len(values["lc_numeric_c"]) == LOCALE_CONTROL_REPETITIONS
        and len(values["lc_all_c"]) == LOCALE_CONTROL_REPETITIONS
        and inherited_mean
        and lc_numeric_mean is not None
        and lc_all_mean is not None
    ):
        ratios = {
            "lc_numeric_c_over_inherited": lc_numeric_mean / inherited_mean,
            "lc_all_c_over_inherited": lc_all_mean / inherited_mean,
        }
        passed = (
            lc_all_mean < 0.85 * inherited_mean
            and abs(lc_numeric_mean - inherited_mean) <= 0.10 * inherited_mean
        )
        if not passed:
            reason = (
                "locale control did not match the expected pattern: "
                f"inherited {inherited_mean} s, LC_NUMERIC=C "
                f"{lc_numeric_mean} s, LC_ALL=C {lc_all_mean} s"
            )
    else:
        reason = "locale control did not complete all repetitions"
    if not passed and reason:
        record_failure(failures, "controls.locale", "sh", None, reason)
        abort_state["abort"] = True
        abort_state["reason"] = reason
    return {
        "description": (
            "Measure total wait4 CPU of a sequential batch of 70 /bin/sh "
            "spawns (50 -c '' plus 20 -c true) under the inherited host "
            "locale, LC_NUMERIC=C alone, and LC_ALL=C."
        ),
        "repetitions_requested": LOCALE_CONTROL_REPETITIONS,
        "empty_shell_count": LOCALE_CONTROL_EMPTY_SHELLS,
        "true_shell_count": LOCALE_CONTROL_TRUE_SHELLS,
        "samples": records,
        "summary": summaries,
        "ratios": ratios,
        "interpretation": (
            "A lower LC_ALL=C batch CPU than inherited locale shows that "
            "LC_ALL=C changes child shell CPU. LC_NUMERIC=C alone preserves "
            "inherited-locale child shell CPU and fixes perf decimal output."
        ),
        "pass_criteria": (
            "LC_ALL=C mean is below 85% of inherited mean and LC_NUMERIC=C "
            "mean is within 10% of inherited mean."
        ),
        "passed": passed,
        "failure_detail": reason,
    }


def run_controls(
    candidate_path: Path,
    perf_path: str,
    original_environment: dict[str, str],
    effective_environment: dict[str, str],
    timeout_seconds: float,
    deadline: float,
    tmpdir: Path,
    failures: list[dict],
    abort_state: dict,
) -> dict:
    controls = {
        "busy_grandchild": run_busy_grandchild_control(
            perf_path,
            effective_environment,
            timeout_seconds,
            deadline,
            tmpdir,
            failures,
            abort_state,
        )
    }
    if not abort_state["abort"]:
        controls["no_child_debug"] = run_no_child_debug_control(
            candidate_path,
            perf_path,
            effective_environment,
            timeout_seconds,
            deadline,
            tmpdir,
            failures,
            abort_state,
        )
    else:
        controls["no_child_debug"] = None
    if not abort_state["abort"]:
        controls["locale"] = run_locale_control(
            original_environment,
            timeout_seconds,
            deadline,
            failures,
            abort_state,
        )
    else:
        controls["locale"] = None
    return controls


def summarize_samples(records: list[dict]) -> dict:
    return summarize_metrics(records, SUMMARY_METRICS)


def paired_comparisons(samples: dict[str, list[dict]]) -> dict:
    candidate_by_index = {
        record["sample_index"]: record for record in samples["candidate"]
    }
    reference_by_index = {
        record["sample_index"]: record for record in samples["reference"]
    }
    indices = sorted(set(candidate_by_index) & set(reference_by_index))
    result = {}
    for metric, unit in PAIRED_METRICS.items():
        candidate_values = [
            candidate_by_index[index].get("summary_values", {}).get(metric)
            for index in indices
        ]
        reference_values = [
            reference_by_index[index].get("summary_values", {}).get(metric)
            for index in indices
        ]
        result[metric] = paired_comparison(
            candidate_values, reference_values, unit
        )
    return result


def run_workload(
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
        "metrics_list": METRICS_LIST,
        "perf_event_spec": PERF_EVENT_SPEC,
        "argv_templates": {
            "candidate": workload_template("candidate", workload),
            "reference": workload_template("reference", workload),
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
                PERF_EVENT_SPEC,
                *workload_argv(tool_path, workload, perf_csv),
            ]
            external = run_bounded_invocation(
                external_argv,
                args.timeout_seconds,
                environment,
                deadline,
            )
            stderr_path = (
                tmpdir
                / f"{workload['id']}-{tool}-s{sample_index}-perf.stderr"
            )
            perf_external = run_bounded_invocation(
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
            perf_result = parse_perf_result(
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
                record_failure(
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
                record_failure(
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
                record_failure(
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
                "derived_child_cpu_label": DERIVED_CHILD_LABEL,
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
        block["summaries"][tool] = summarize_samples(records)
    block["paired_comparisons"] = paired_comparisons(block["samples"])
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


def comparison_for(workload_result: dict, metric: str) -> dict:
    return workload_result.get("paired_comparisons", {}).get(metric, {})


def evaluate_hypotheses(workload_results: list[dict], aborted: bool) -> dict:
    by_id = {block["id"]: block for block in workload_results}
    expected_ids = [workload["id"] for workload in WORKLOADS]
    complete = (not aborted) and all(
        workload_id in by_id for workload_id in expected_ids
    )
    h1_measurements = {}
    h2_measurements = {}
    h3_measurements = {}

    for workload_id in expected_ids:
        block = by_id.get(workload_id)
        if block is None:
            continue
        for metric in ("parent_task_clock_seconds", "parent_instructions"):
            comparison = comparison_for(block, metric)
            h1_measurements[f"{workload_id}.{metric}"] = {
                "candidate_mean": comparison.get("candidate_mean"),
                "reference_mean": comparison.get("reference_mean"),
                "mean_difference": comparison.get("mean_difference"),
                "paired_sd": comparison.get("paired_sd"),
                "standard_error": comparison.get("standard_error"),
                "t": comparison.get("t"),
                "percent_change": comparison.get("percent_change"),
                "criterion_met": bool(
                    comparison.get("mean_difference") is not None
                    and comparison.get("mean_difference") < 0
                    and comparison.get("paired_sd") is not None
                    and abs(comparison["mean_difference"])
                    > comparison["paired_sd"]
                    and comparison.get("t") is not None
                    and abs(comparison["t"]) > 2.0
                ),
            }
        candidate_summary = block["summaries"].get("candidate", {})
        reference_summary = block["summaries"].get("reference", {})
        derived_difference = comparison_for(block, "derived_child_cpu_seconds")
        parent_difference = comparison_for(block, "parent_task_clock_seconds")
        external_difference = comparison_for(block, "external_total_cpu_seconds")
        candidate_external_mean = candidate_summary.get(
            "external_total_cpu_seconds", {}
        ).get("mean")
        candidate_derived_mean = candidate_summary.get(
            "derived_child_cpu_seconds", {}
        ).get("mean")
        reference_external_mean = reference_summary.get(
            "external_total_cpu_seconds", {}
        ).get("mean")
        reference_derived_mean = reference_summary.get(
            "derived_child_cpu_seconds", {}
        ).get("mean")
        candidate_derived_sd = candidate_summary.get(
            "derived_child_cpu_seconds", {}
        ).get("stdev")
        reference_derived_sd = reference_summary.get(
            "derived_child_cpu_seconds", {}
        ).get("stdev")
        fractions = {
            "candidate": (
                candidate_derived_mean / candidate_external_mean
                if candidate_derived_mean is not None
                and candidate_external_mean
                else None
            ),
            "reference": (
                reference_derived_mean / reference_external_mean
                if reference_derived_mean is not None
                and reference_external_mean
                else None
            ),
        }
        h2_measurements[workload_id] = {
            "derived_fraction_of_external": fractions,
            "candidate_derived_mean_seconds": candidate_derived_mean,
            "reference_derived_mean_seconds": reference_derived_mean,
            "derived_difference_mean_seconds": derived_difference.get(
                "mean_difference"
            ),
            "derived_difference_t": derived_difference.get("t"),
            "parent_task_clock_difference_mean_seconds": parent_difference.get(
                "mean_difference"
            ),
            "external_total_difference_mean_seconds": external_difference.get(
                "mean_difference"
            ),
        }
        h3_measurements[workload_id] = {
            "derived_fraction_of_external": fractions,
            "derived_difference_mean_seconds": derived_difference.get(
                "mean_difference"
            ),
            "derived_difference_t": derived_difference.get("t"),
            "external_minus_parent_seconds": {
                "candidate": (
                    candidate_external_mean
                    - candidate_summary.get(
                        "parent_task_clock_seconds", {}
                    ).get("mean")
                    if candidate_external_mean is not None
                    and candidate_summary.get(
                        "parent_task_clock_seconds", {}
                    ).get("mean") is not None
                    else None
                ),
                "reference": (
                    reference_external_mean
                    - reference_summary.get(
                        "parent_task_clock_seconds", {}
                    ).get("mean")
                    if reference_external_mean is not None
                    and reference_summary.get(
                        "parent_task_clock_seconds", {}
                    ).get("mean") is not None
                    else None
                ),
            },
        }

    h1_held = complete and bool(h1_measurements) and all(
        item["criterion_met"] for item in h1_measurements.values()
    )
    h1_outcome = (
        "inconclusive"
        if not complete
        else ("held" if h1_held else "refuted")
    )
    h1 = {
        "id": "H1",
        "statement": (
            "Candidate parent-only task-clock and parent instructions are "
            "lower than reference on both shell workloads by margins "
            "exceeding paired variance."
        ),
        "pre_audit_expectation": (
            "Parent task-clock about 28-30% lower and instructions about "
            "57-61% lower than reference on both shell workloads."
        ),
        "falsifier": (
            "Paired candidate-minus-reference difference within paired sample "
            "variance or opposite sign on either workload for task-clock or "
            "instructions."
        ),
        "criterion": (
            "For both workloads and both metrics: mean_difference < 0, "
            "|mean_difference| > paired_sd, and |t| > 2.0."
        ),
        "measurements": h1_measurements,
        "outcome": h1_outcome,
    }

    if complete:
        h2_criteria = {}
        for workload_id in expected_ids:
            item = h2_measurements[workload_id]
            fractions = item["derived_fraction_of_external"]
            candidate_derived = item["candidate_derived_mean_seconds"]
            reference_derived = item["reference_derived_mean_seconds"]
            candidate_sd = (
                by_id[workload_id]["summaries"]["candidate"][
                    "derived_child_cpu_seconds"
                ]["stdev"]
            )
            reference_sd = (
                by_id[workload_id]["summaries"]["reference"][
                    "derived_child_cpu_seconds"
                ]["stdev"]
            )
            derived_diff = item["derived_difference_mean_seconds"]
            parent_diff = item[
                "parent_task_clock_difference_mean_seconds"
            ]
            magnitude_ok = bool(
                candidate_derived is not None
                and reference_derived is not None
                and derived_diff is not None
                and parent_diff is not None
                and candidate_derived > 0
                and reference_derived > 0
                and candidate_sd is not None
                and reference_sd is not None
                and candidate_derived > 2.0 * candidate_sd
                and reference_derived > 2.0 * reference_sd
                and abs(derived_diff)
                < min(candidate_derived, reference_derived)
                and abs(parent_diff) > abs(derived_diff)
            )
            fraction_ok = bool(
                fractions["candidate"] is not None
                and fractions["reference"] is not None
                and fractions["candidate"] >= 0.90
                and fractions["reference"] >= 0.90
            )
            h2_criteria[workload_id] = {
                "derived_fraction_at_least_90_percent": fraction_ok,
                "derived_positive_and_larger_than_2_sd": bool(
                    candidate_derived is not None
                    and reference_derived is not None
                    and candidate_sd is not None
                    and reference_sd is not None
                    and candidate_derived > 0
                    and reference_derived > 0
                    and candidate_derived > 2.0 * candidate_sd
                    and reference_derived > 2.0 * reference_sd
                ),
                "derived_difference_smaller_than_child_magnitude_and_parent_difference": magnitude_ok,
            }
        h2_held = all(
            all(flags.values()) for flags in h2_criteria.values()
        )
        h3_criteria = {}
        for workload_id in expected_ids:
            item = h3_measurements[workload_id]
            fractions = item["derived_fraction_of_external"]
            parent_comparison = comparison_for(
                by_id[workload_id], "parent_task_clock_seconds"
            )
            parent_resolved = bool(
                parent_comparison.get("mean_difference") is not None
                and parent_comparison["mean_difference"] < 0
                and parent_comparison.get("paired_sd") is not None
                and abs(parent_comparison["mean_difference"])
                > parent_comparison["paired_sd"]
                and parent_comparison.get("t") is not None
                and abs(parent_comparison["t"]) > 2.0
            )
            h3_criteria[workload_id] = {
                "derived_fraction_at_least_90_percent": bool(
                    fractions["candidate"] is not None
                    and fractions["reference"] is not None
                    and fractions["candidate"] >= 0.90
                    and fractions["reference"] >= 0.90
                ),
                "parent_tool_difference_resolved": parent_resolved,
            }
        h3_held = all(
            all(flags.values()) for flags in h3_criteria.values()
        )
    else:
        h2_criteria = {}
        h3_criteria = {}
        h2_held = False
        h3_held = False

    h2 = {
        "id": "H2",
        "statement": (
            "Derived shell/child CPU is the majority of external total CPU "
            "(about 90% or more under these workloads) and the "
            "candidate-reference difference in derived child CPU is smaller "
            "than the child CPU magnitude; separation attributes the main "
            "externally visible parent difference to parent tool CPU."
        ),
        "pre_audit_expectation": (
            "Derived child CPU is about 90% or more of external total CPU and "
            "the derived child difference is smaller than the child CPU "
            "magnitude."
        ),
        "falsifier": (
            "Derived child CPU negative or dominated by noise, or derived "
            "child difference as large as the parent difference."
        ),
        "criterion": (
            "For both workloads and both tools: derived child mean is "
            "positive, exceeds 2 sample standard deviations, and is at least "
            "90% of external total CPU; |derived difference| is below the "
            "smaller child mean and below |parent task-clock difference|."
        ),
        "measurements": h2_measurements,
        "criteria": h2_criteria,
        "outcome": (
            "inconclusive" if not complete else ("held" if h2_held else "refuted")
        ),
    }

    h3 = {
        "id": "H3",
        "statement": (
            "Unseparated external wait4 total alone cannot attribute the "
            "difference because child shell CPU dominates; the separated "
            "parent measurement resolves the tool CPU contribution."
        ),
        "pre_audit_expectation": (
            "Derived child CPU is at least 90% of external total CPU, and "
            "external total CPU does not agree with parent task-clock within "
            "variance."
        ),
        "falsifier": (
            "External total CPU and parent task-clock agree within variance, "
            "making child CPU negligible."
        ),
        "criterion": (
            "For both workloads: derived child CPU is at least 90% of "
            "external total CPU for both tools and the candidate parent "
            "task-clock difference is resolved (negative, larger than paired "
            "SD, |t| > 2.0)."
        ),
        "measurements": h3_measurements,
        "criteria": h3_criteria,
        "outcome": (
            "inconclusive" if not complete else ("held" if h3_held else "refuted")
        ),
    }
    return {
        "H1": h1,
        "H2": h2,
        "H3": h3,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Measure shell-mode parent tool CPU, external total CPU, and "
            "derived shell/child CPU for hyperfart and a pinned hyperfine "
            "2.0.0 reference binary."
        )
    )
    parser.add_argument(
        "--candidate",
        default="./bin/hyperfart",
        help="Candidate binary path (default: ./bin/hyperfart).",
    )
    parser.add_argument(
        "--reference",
        default="/tmp/hf-ref-impl/target/release/hyperfine",
        help=(
            "Reference binary path (default: "
            "/tmp/hf-ref-impl/target/release/hyperfine)."
        ),
    )
    parser.add_argument(
        "--output",
        default="bench/shell-cpu-separation-linux-x86_64.json",
        help=(
            "Evidence JSON output path (default: "
            "bench/shell-cpu-separation-linux-x86_64.json)."
        ),
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=20,
        help="Sample pairs per workload and tool (default: 20, minimum: 10).",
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
        default=120.0,
        help="Global measurement time budget in seconds (default: 120).",
    )
    parser.add_argument(
        "--expected-candidate-sha256",
        default=CANDIDATE_SHA256,
        help="Expected candidate binary sha256.",
    )
    parser.add_argument(
        "--expected-candidate-size",
        type=int,
        default=CANDIDATE_SIZE_BYTES,
        help="Expected candidate binary size in bytes.",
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
    args = parser.parse_args(argv)
    if args.samples < 10:
        parser.error("--samples must be at least 10")
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive")
    if args.max_total_seconds <= 0:
        parser.error("--max-total-seconds must be positive")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        perf_support = check_platform_and_perf()
    except RuntimeError as exc:
        sys.stderr.write(f"shell-cpu-separation: {exc}\n")
        return 2

    start_utc = utc_now()
    start_monotonic = time.monotonic()
    failures: list[dict] = []
    candidate_path = Path(args.candidate)
    reference_path = Path(args.reference)
    original_environment = dict(os.environ)
    effective_environment = build_effective_environment(original_environment)
    perf_path = perf_support["resolved_path"]
    evidence = {
        "schema": 1,
        "kind": "hyperfart-linux-x86_64-shell-cpu-separation",
        "run": {
            "start_utc": start_utc,
            "end_utc": None,
            "duration_seconds": None,
            "script": "bench/shell-cpu-separation-linux-x86_64.py",
            "argv": [sys.executable, *sys.argv],
            "parameters": {
                "candidate": args.candidate,
                "reference": args.reference,
                "output": args.output,
                "samples": args.samples,
                "timeout_seconds": args.timeout_seconds,
                "max_total_seconds": args.max_total_seconds,
                "metrics_list": METRICS_LIST,
                "perf_event_spec": PERF_EVENT_SPEC,
                "warmup": 0,
                "expected_candidate_sha256": args.expected_candidate_sha256,
                "expected_candidate_size": args.expected_candidate_size,
                "expected_reference_sha256": args.expected_reference_sha256,
                "expected_reference_size": args.expected_reference_size,
                "reference_pin": args.reference_pin,
                "reference_build_command": args.reference_build_command,
                "reference_toolchain": args.reference_toolchain,
            },
        },
        "host": collect_host(),
        "toolchain": collect_toolchain(),
        "locale": collect_locale_record(
            original_environment, effective_environment
        ),
        "perf": perf_support,
        "workload_definitions": [
            {
                "id": workload["id"],
                "mode": workload["mode"],
                "runs": workload["runs"],
                "args": workload["args"],
                "description": workload["description"],
                "metrics_list": METRICS_LIST,
                "perf_event_spec": PERF_EVENT_SPEC,
                "argv_templates": {
                    "candidate": workload_template("candidate", workload),
                    "reference": workload_template("reference", workload),
                },
            }
            for workload in WORKLOADS
        ],
        "instrument": instrument_description(args),
        "binaries": {},
        "candidate_provenance": {},
        "reference_provenance": {},
        "provenance_checks": [],
        "controls": {},
        "workloads": [],
        "hypotheses": {},
        "failures": failures,
        "aborted": False,
        "abort_reason": None,
        "temporary_directory": None,
        "temporary_directory_removed": None,
        "exit_status": None,
    }

    workload_results: list[dict] = []

    with tempfile.TemporaryDirectory(
        prefix="hyperfart-shell-cpu-separation-"
    ) as tmp:
        tmpdir = Path(tmp)
        tmpdir_path = str(tmpdir)
        evidence["temporary_directory"] = tmpdir_path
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
        for label, path in (
            ("candidate", candidate_path),
            ("reference", reference_path),
        ):
            if path.is_file() and os.access(path, os.X_OK):
                binaries[label] = describe_binary(path)
        evidence["binaries"] = binaries

        if "candidate" in binaries:
            candidate_provenance = collect_candidate_provenance(
                args, binaries["candidate"]
            )
            evidence["candidate_provenance"] = candidate_provenance
            candidate_checks = [
                (
                    "candidate_size",
                    args.expected_candidate_size,
                    binaries["candidate"]["size_bytes"],
                    candidate_provenance["size_matches_expected"],
                ),
                (
                    "candidate_sha256",
                    args.expected_candidate_sha256,
                    binaries["candidate"]["sha256"],
                    candidate_provenance["sha256_matches_expected"],
                ),
            ]
            for name, expected, observed, passed in candidate_checks:
                evidence["provenance_checks"].append(
                    {
                        "name": name,
                        "expected": expected,
                        "observed": observed,
                        "passed": passed,
                    }
                )
                if not passed:
                    record_failure(
                        failures,
                        "candidate.provenance",
                        "candidate",
                        None,
                        f"{name} observed {observed!r} does not match expected "
                        f"{expected!r}",
                    )
                    preflight_failed = True

        if "reference" in binaries:
            provenance = collect_reference_provenance(
                args, binaries["reference"]
            )
            evidence["reference_provenance"] = provenance
            reference_checks = [
                (
                    "reference_size",
                    args.expected_reference_size,
                    binaries["reference"]["size_bytes"],
                    provenance["size_matches_expected"],
                ),
                (
                    "reference_sha256",
                    args.expected_reference_sha256,
                    binaries["reference"]["sha256"],
                    provenance["sha256_matches_expected"],
                ),
                (
                    "reference_version",
                    REFERENCE_VERSION,
                    binaries["reference"]["version_output"],
                    provenance["version_matches_expected"],
                ),
                (
                    "reference_source_commit",
                    args.reference_pin,
                    provenance["source_commit"],
                    provenance["source_commit_matches_pin"] is True,
                ),
                (
                    "reference_stripped_state",
                    "stripped",
                    binaries["reference"]["stripped_state"],
                    provenance["stripped_matches_expected"],
                ),
            ]
            for name, expected, observed, passed in reference_checks:
                evidence["provenance_checks"].append(
                    {
                        "name": name,
                        "expected": expected,
                        "observed": observed,
                        "passed": passed,
                    }
                )
                if not passed:
                    record_failure(
                        failures,
                        "reference.provenance",
                        "reference",
                        None,
                        f"{name} observed {observed!r} does not match expected "
                        f"{expected!r}",
                    )
                    preflight_failed = True

        if preflight_failed:
            evidence["aborted"] = True
            evidence["abort_reason"] = (
                "preflight or provenance verification failed"
            )
            abort_state["abort"] = True
            abort_state["reason"] = evidence["abort_reason"]
        else:
            evidence["controls"] = run_controls(
                Path(binaries["candidate"]["resolved_path"]),
                perf_path,
                original_environment,
                effective_environment,
                args.timeout_seconds,
                deadline,
                tmpdir,
                failures,
                abort_state,
            )
            if not abort_state["abort"]:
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
                            effective_environment,
                            perf_path,
                            tmpdir,
                            deadline,
                            failures,
                            abort_state,
                        )
                    )
            evidence["aborted"] = abort_state["abort"]
            evidence["abort_reason"] = abort_state["reason"]

        evidence["workloads"] = workload_results

    evidence["temporary_directory_removed"] = not Path(tmpdir_path).exists()
    evidence["hypotheses"] = evaluate_hypotheses(
        workload_results, bool(evidence["aborted"])
    )
    evidence["run"]["end_utc"] = utc_now()
    evidence["run"]["duration_seconds"] = time.monotonic() - start_monotonic
    evidence["exit_status"] = 1 if failures else 0

    output_path = Path(args.output)
    if output_path.parent and str(output_path.parent):
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    if failures:
        sys.stderr.write(
            f"shell-cpu-separation: {len(failures)} failure(s); evidence "
            f"written to {output_path}\n"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
