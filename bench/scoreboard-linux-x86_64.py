#!/usr/bin/env python3
"""Record a precision and host-imprint scoreboard on Linux x86_64.

The script runs a fixed workload set through the hyperfart candidate and a
pinned hyperfine 2.0.0 reference binary.  For each tool and workload it records
external wait4 wall time and resource usage, parent-only perf counters, GNU
time tool-process peak RSS, valgrind lackey syscall counts, descriptor
high-water mark, child process count, page faults, block I/O, and context
switches.  It also measures the true wall time of a direct `sleep 0.05` child
with CLOCK_MONOTONIC and records that calibration with the artifact.

The script uses only the Python 3 standard library and the recorded system
tools (file, perf, valgrind, /usr/bin/time).  It does not build or modify the
candidate or reference binary, and it asserts provenance, structural
completeness, and successful exit codes rather than performance thresholds.

Usage:
  python3 bench/scoreboard-linux-x86_64.py \
    --output bench/scoreboard-linux-x86_64.json

Options:
  --candidate PATH              Candidate binary (default: ./bin/hyperfart).
  --reference PATH              Reference binary (default:
                                /tmp/hf-ref-impl/target/release/hyperfine).
  --output FILE                 Evidence JSON path (default:
                                bench/scoreboard-linux-x86_64.json).
  --samples N                   Measurement samples per workload and tool
                                (default: 10).
  --warmup-invocations N        Discarded external warmup invocations per
                                workload and tool (default: 1).
  --timeout-seconds SECONDS     Per-invocation timeout (default: 30).
  --workload-timeout-seconds S  Per-workload time budget (default: 180).
  --max-total-seconds SECONDS   Whole-run time budget (default: 900).
  --temp-dir DIR                Parent directory for the script-owned temporary
                                directory; created there and removed on exit
                                (default: system temp directory).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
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
from collections import Counter, defaultdict, deque
from pathlib import Path


CANDIDATE_SHA256 = "ce7b966c2cbcfe72cef2014c311ca013ae9dd042369b05a3edde5f133543651d"
CANDIDATE_SIZE_BYTES = 394320
CANDIDATE_VERSION = "hyperfart 0.1.0"
REFERENCE_SHA256 = "81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf"
REFERENCE_SIZE_BYTES = 1390536
REFERENCE_VERSION = "hyperfine 2.0.0"
REFERENCE_PIN = "c5161524980522320c7d3425e714cc0965a869a5"
REFERENCE_BUILD_COMMAND = "cargo +1.99.1 build --release --locked"
REFERENCE_TOOLCHAIN = (
    "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
)
GNU_TIME_PATH = "/usr/bin/time"
GNU_TIME_FLOOR_RUNS = 5
PERF_EVENTS = ("task-clock:u", "cycles:u", "instructions:u")
PERF_EVENT_SPEC = ",".join(PERF_EVENTS)
VALGRIND_TRACES_PER_TOOL = 2
WARMUP_INVOCATIONS = 1
CALIBRATION_WARMUP = 2
CALIBRATION_SAMPLES = 20
CALIBRATION_SLEEP = "0.05"
SIGKILL = signal.SIGKILL

WORKLOADS = [
    {
        "id": "direct_true_r20",
        "args": ["--warmup", "0", "--runs", "20", "true"],
        "description": "Direct mode, 20 runs of true, no warmup.",
    },
    {
        "id": "direct_sleep005_r10",
        "args": ["--warmup", "1", "--runs", "10", "sleep 0.05"],
        "description": "Direct mode, 10 runs of 'sleep 0.05', 1 warmup.",
    },
    {
        "id": "shell_sleep005_r10",
        "args": ["-S", "--warmup", "1", "--runs", "10", "sleep 0.05"],
        "description": "Shell mode (-S), 10 runs of 'sleep 0.05', 1 warmup.",
    },
    {
        "id": "parameter_scan_r2",
        "args": [
            "--warmup",
            "0",
            "--runs",
            "2",
            "-P",
            "n",
            "1",
            "2",
            "sleep 0.0{n}",
        ],
        "description": "Parameter scan n=1,2 with 2 runs of 'sleep 0.0{n}'.",
    },
    {
        "id": "export_json",
        "args": [
            "--warmup",
            "0",
            "--runs",
            "1",
            "--style",
            "none",
            "--export-json",
            "<temp>/out.json",
            "true",
        ],
        "export_suffix": ".json",
        "description": "One direct run of true with JSON export.",
    },
    {
        "id": "export_csv",
        "args": [
            "--warmup",
            "0",
            "--runs",
            "1",
            "--style",
            "none",
            "--export-csv",
            "<temp>/out.csv",
            "true",
        ],
        "export_suffix": ".csv",
        "description": "One direct run of true with CSV export.",
    },
    {
        "id": "export_markdown",
        "args": [
            "--warmup",
            "0",
            "--runs",
            "1",
            "--style",
            "none",
            "--export-markdown",
            "<temp>/out.md",
            "true",
        ],
        "export_suffix": ".md",
        "description": "One direct run of true with Markdown export.",
    },
    {
        "id": "export_asciidoc",
        "args": [
            "--warmup",
            "0",
            "--runs",
            "1",
            "--style",
            "none",
            "--export-asciidoc",
            "<temp>/out.adoc",
            "true",
        ],
        "export_suffix": ".adoc",
        "description": "One direct run of true with AsciiDoc export.",
    },
    {
        "id": "export_orgmode",
        "args": [
            "--warmup",
            "0",
            "--runs",
            "1",
            "--style",
            "none",
            "--export-orgmode",
            "<temp>/out.org",
            "true",
        ],
        "export_suffix": ".org",
        "description": "One direct run of true with org-mode export.",
    },
    {
        "id": "debug_report",
        "args": [
            "--debug-mode",
            "--warmup",
            "0",
            "--runs",
            "50",
            "--style",
            "full",
            "sleep 0.001",
        ],
        "description": "Debug mode, 50 runs of 'sleep 0.001', full style.",
    },
]

REQUIRED_DIMENSIONS = (
    "binary_metadata",
    "wall_time_and_total_cpu",
    "parent_vs_child_cpu",
    "tool_only_peak_rss",
    "syscall_counts",
    "descriptor_high_water",
    "child_process_count",
    "page_faults_disk_io_context_switches",
    "instructions_and_hardware_counters",
)

PERF_DENIAL_MARKERS = (
    "permission denied",
    "perf_event_paranoid",
    "no permission",
    "access to performance monitoring",
    "not permitted",
    "operation not permitted",
)

TRACKED_FD_SYSCALLS = (
    "open",
    "openat",
    "openat2",
    "creat",
    "close",
    "dup",
    "dup2",
    "dup3",
    "pipe",
    "pipe2",
    "socket",
    "accept",
    "accept4",
    "perf_event_open",
    "fcntl",
    "eventfd",
    "eventfd2",
    "epoll_create",
    "epoll_create1",
    "signalfd",
    "signalfd4",
    "timerfd_create",
    "memfd_create",
    "pidfd_open",
    "inotify_init",
    "inotify_init1",
    "userfaultfd",
)

FD_RETURN_SYSCALLS = (
    "open",
    "openat",
    "openat2",
    "creat",
    "socket",
    "accept",
    "accept4",
    "perf_event_open",
    "eventfd",
    "eventfd2",
    "epoll_create",
    "epoll_create1",
    "signalfd",
    "signalfd4",
    "timerfd_create",
    "memfd_create",
    "pidfd_open",
    "inotify_init",
    "inotify_init1",
    "userfaultfd",
)

PAIR_FD_SYSCALLS = ("pipe", "pipe2", "socketpair")
CHILD_PROCESS_SYSCALLS = ("clone", "clone3", "fork", "vfork")

SYSCALL_RE = re.compile(r"^SYSCALL\[(\d+),(\d+)\]\((\d+)\) (.*)$")
COMMAND_RE = re.compile(r"^==(\d+)== Command: ")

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

EXTERNAL_SUMMARY_METRICS = {
    "wall_seconds": "seconds",
    "wall_ns": "nanoseconds",
    "user_seconds": "seconds",
    "system_seconds": "seconds",
    "cpu_total_seconds": "seconds",
    "peak_rss_bytes": "bytes",
    "ru_maxrss_kib": "KiB",
    "ru_minflt": "count",
    "ru_majflt": "count",
    "ru_inblock": "count",
    "ru_oublock": "count",
    "ru_nvcsw": "count",
    "ru_nivcsw": "count",
}

SHELL_CPU_DERIVED_LABEL = (
    "Derived child CPU is an estimate, not a pure decomposition: it is the "
    "difference between external wait4 total CPU and parent-only perf "
    "task-clock from two separate invocations. It includes shell and child "
    "CPU plus any wait4-versus-task-clock accounting mismatch and timer "
    "granularity. Export and reporting work is included in the parent tool "
    "CPU. Values are unclamped; negative values are recorded as observed."
)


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
    return {
        "command": shlex.join(argv),
        "exit_code": result.get("exit_code"),
        "first_line": lines[0].strip() if lines else None,
        "full_output": combined,
        "stdout": stdout.rstrip("\n"),
        "stderr": stderr.rstrip("\n"),
        "error": result.get("error"),
    }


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
        "version_command": version.get("command"),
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


def collect_host() -> dict:
    uname_result = run_command(["uname", "-srmo"])
    uname_output = uname_result.get("stdout", "").strip()
    return {
        "captured_utc": utc_now(),
        "uname_srmo": uname_output or None,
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
        "resolved_tool_paths": {
            "true": shutil.which("true"),
            "sleep": shutil.which("sleep"),
            "sh": shutil.which("sh"),
            "valgrind": shutil.which("valgrind"),
            "perf": shutil.which("perf"),
            "time": shutil.which("time"),
        },
        "loadavg_before_run": read_loadavg(),
        "loadavg_after_run": None,
    }


def collect_toolchain() -> dict:
    commands = {
        "gfortran": ["gfortran", "--version"],
        "gcc": ["gcc", "--version"],
        "make": ["make", "--version"],
        "file": ["file", "--version"],
        "valgrind": ["valgrind", "--version"],
        "perf": ["perf", "--version"],
        "gnu_time": [GNU_TIME_PATH, "--version"],
    }
    return {
        "versions": {
            name: version_record(argv) for name, argv in commands.items()
        },
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "full_version": sys.version,
            "executable": sys.executable,
        },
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
            "also move child shells into the C locale and change child shell "
            "CPU; LC_NUMERIC=C alone fixes perf decimal parsing while "
            "preserving inherited-locale child shell CPU."
        ),
    }


def materialize_args(workload: dict, export_path: Path | None) -> list[str]:
    args = []
    for arg in workload["args"]:
        if arg.startswith("<temp>/"):
            if export_path is None:
                raise ValueError(
                    f"workload {workload['id']} requires an export path"
                )
            args.append(str(export_path))
        else:
            args.append(arg)
    return args


def workload_argv_template(tool_label: str, workload: dict) -> list[str]:
    return [f"<{tool_label} path>", *workload["args"]]


def record_failure(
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


def run_process(
    argv: list[str],
    timeout_seconds: float,
    environment: dict[str, str],
    deadline: float,
    stdout_path: Path | None = None,
    stderr_path: Path | None = None,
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

    opened_fds: list[int] = []
    try:
        devnull_fd = os.open(os.devnull, os.O_WRONLY)
        opened_fds.append(devnull_fd)
        out_fd = devnull_fd
        if stdout_path is not None:
            out_fd = os.open(
                stdout_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600
            )
            opened_fds.append(out_fd)
        err_fd = devnull_fd
        if stderr_path is not None:
            err_fd = os.open(
                stderr_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600
            )
            opened_fds.append(err_fd)
        file_actions = [
            (os.POSIX_SPAWN_DUP2, out_fd, 1),
            (os.POSIX_SPAWN_DUP2, err_fd, 2),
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
                os.killpg(pid, SIGKILL)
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
            "ru_minflt": int(usage.ru_minflt),
            "ru_majflt": int(usage.ru_majflt),
            "ru_inblock": int(usage.ru_inblock),
            "ru_oublock": int(usage.ru_oublock),
            "ru_nvcsw": int(usage.ru_nvcsw),
            "ru_nivcsw": int(usage.ru_nivcsw),
            "wait_status_raw": int(status),
            "exit_code": int(exit_code),
            "terminated_by_signal": signaled,
            "signal": os.WTERMSIG(status) if signaled else None,
            "timed_out": timed_out,
            "failure": failure,
            "failure_detail": failure_detail,
            "completed_utc": utc_now(),
        }
    )
    return base


def truncate_text(text: str, limit: int = 4000) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n[truncated {len(text) - limit} characters]"


def read_text_if_exists(path: Path, limit: int = 4000) -> str | None:
    if not path.is_file():
        return None
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return f"[read failed: {exc}]"
    return truncate_text(text, limit)


def parse_elapsed(raw: str) -> float:
    parts = raw.strip().split(":")
    if len(parts) == 2:
        minutes, seconds = parts
        return int(minutes) * 60.0 + float(seconds)
    if len(parts) == 3:
        hours, minutes, seconds = parts
        return int(hours) * 3600.0 + int(minutes) * 60.0 + float(seconds)
    raise ValueError(f"unrecognized elapsed time format: {raw!r}")


def parse_time_report(text: str) -> dict:
    fields: dict[str, str] = {}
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


def check_gnu_time() -> dict:
    path = Path(GNU_TIME_PATH)
    if not path.is_file() or not os.access(path, os.X_OK):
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
        "resolved_path": str(path.resolve()),
        "version": version,
        "version_first_line": version.get("first_line"),
    }


def check_valgrind() -> dict:
    valgrind_path = shutil.which("valgrind")
    if valgrind_path is None:
        raise RuntimeError("valgrind was not found on PATH")
    resolved = Path(valgrind_path).resolve()
    version = version_record([valgrind_path, "--version"])
    if version.get("exit_code") != 0:
        raise RuntimeError(
            f"valgrind --version failed: {version.get('full_output')!r}"
        )
    return {
        "path": valgrind_path,
        "resolved_path": str(resolved),
        "version": version,
        "version_first_line": version.get("first_line"),
    }


def locate_perf() -> dict | None:
    perf_path = shutil.which("perf")
    if perf_path is None:
        return None
    resolved = Path(perf_path).resolve()
    version = version_record([perf_path, "--version"])
    return {
        "path": perf_path,
        "resolved_path": str(resolved),
        "version": version,
        "version_first_line": version.get("first_line"),
    }


def collect_reference_provenance(args: argparse.Namespace, reference: dict) -> dict:
    reference_parents = Path(args.reference).resolve().parents
    source_dir = (
        reference_parents[2]
        if len(reference_parents) > 2
        else reference_parents[-1]
    )
    source_commit = None
    source_status = None
    git_available = (source_dir / ".git").exists()
    if git_available:
        commit_result = run_command(
            ["git", "-C", str(source_dir), "rev-parse", "HEAD"]
        )
        if commit_result.get("exit_code") == 0:
            source_commit = commit_result.get("stdout", "").strip()
        status_result = run_command(
            ["git", "-C", str(source_dir), "status", "--porcelain"]
        )
        if status_result.get("exit_code") == 0:
            source_status = status_result.get("stdout", "").strip()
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


def collect_candidate_provenance(args: argparse.Namespace, candidate: dict) -> dict:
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


def provenance_checks(
    candidate_prov: dict,
    reference_prov: dict,
    candidate: dict,
    reference: dict,
) -> list[dict]:
    return [
        {
            "name": "candidate_size",
            "expected": candidate_prov["expected_size_bytes"],
            "observed": candidate["size_bytes"],
            "passed": candidate_prov["size_matches_expected"],
        },
        {
            "name": "candidate_sha256",
            "expected": candidate_prov["expected_sha256"],
            "observed": candidate["sha256"],
            "passed": candidate_prov["sha256_matches_expected"],
        },
        {
            "name": "candidate_version",
            "expected": candidate_prov["expected_version"],
            "observed": candidate["version_output"],
            "passed": candidate_prov["version_matches_expected"],
        },
        {
            "name": "reference_size",
            "expected": reference_prov["expected_size_bytes"],
            "observed": reference["size_bytes"],
            "passed": reference_prov["size_matches_expected"],
        },
        {
            "name": "reference_sha256",
            "expected": reference_prov["expected_sha256"],
            "observed": reference["sha256"],
            "passed": reference_prov["sha256_matches_expected"],
        },
        {
            "name": "reference_version",
            "expected": reference_prov["expected_version"],
            "observed": reference["version_output"],
            "passed": reference_prov["version_matches_expected"],
        },
        {
            "name": "reference_source_commit",
            "expected": reference_prov["pin"],
            "observed": reference_prov["source_commit"],
            "passed": reference_prov["source_commit_matches_pin"] is True,
        },
        {
            "name": "reference_source_checkout_clean",
            "expected": True,
            "observed": reference_prov["source_checkout_clean"],
            "passed": reference_prov["source_checkout_clean"] is True,
        },
        {
            "name": "reference_stripped_state",
            "expected": "stripped",
            "observed": reference["stripped_state"],
            "passed": reference_prov["stripped_matches_expected"],
        },
    ]


def summarize(values: list[float | int | None]) -> dict:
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


def summarize_metrics(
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
        summary = summarize(values)
        summary["unit"] = unit
        result[metric] = summary
    return result


def summary_deltas(
    candidate_summary: dict,
    reference_summary: dict,
    metric_names: list[str] | tuple[str, ...],
    nested: bool = False,
) -> dict:
    result = {
        "sign_convention": (
            "candidate minus reference; positive means the candidate value "
            "is larger than the reference value"
        ),
        "metrics": {},
    }
    for name in metric_names:
        if nested:
            cand = candidate_summary.get(name, {})
            ref = reference_summary.get(name, {})
        else:
            cand = candidate_summary.get(name, {})
            ref = reference_summary.get(name, {})
        cand_mean = cand.get("mean")
        ref_mean = ref.get("mean")
        cand_median = cand.get("median")
        ref_median = ref.get("median")
        mean_delta = (
            cand_mean - ref_mean
            if cand_mean is not None and ref_mean is not None
            else None
        )
        median_delta = (
            cand_median - ref_median
            if cand_median is not None and ref_median is not None
            else None
        )
        percent = (
            mean_delta / ref_mean * 100.0
            if mean_delta is not None and ref_mean not in (None, 0)
            else None
        )
        result["metrics"][name] = {
            "unit": cand.get("unit") or ref.get("unit"),
            "candidate_mean": cand_mean,
            "reference_mean": ref_mean,
            "mean_delta": mean_delta,
            "candidate_median": cand_median,
            "reference_median": ref_median,
            "median_delta": median_delta,
            "percent_delta_of_reference_mean": percent,
            "candidate_count": cand.get("count"),
            "reference_count": ref.get("count"),
        }
    return result


def run_preflight(
    tools: dict[str, Path],
    tmpdir: Path,
    environment: dict[str, str],
    args: argparse.Namespace,
    deadline: float,
    failures: list[dict],
) -> list[dict]:
    results = []
    for workload in WORKLOADS:
        for label in ("candidate", "reference"):
            suffix = workload.get("export_suffix", ".none")
            export_path = tmpdir / f"preflight-{workload['id']}-{label}{suffix}"
            argv = [
                str(tools[label]),
                *materialize_args(workload, export_path),
            ]
            stdout_path = tmpdir / f"preflight-{workload['id']}-{label}.stdout"
            stderr_path = tmpdir / f"preflight-{workload['id']}-{label}.stderr"
            invocation = run_process(
                argv,
                args.timeout_seconds,
                environment,
                min(deadline, time.monotonic() + args.workload_timeout_seconds),
                stdout_path=stdout_path,
                stderr_path=stderr_path,
            )
            result = {
                "workload": workload["id"],
                "tool": label,
                "argv": argv,
                "argv_string": shlex.join(argv),
                "exit_code": invocation.get("exit_code"),
                "timed_out": invocation.get("timed_out"),
                "wall_seconds": invocation.get("wall_seconds"),
                "failure": invocation.get("failure"),
                "failure_detail": invocation.get("failure_detail"),
                "stderr": read_text_if_exists(stderr_path),
                "stdout": read_text_if_exists(stdout_path),
            }
            results.append(result)
            if invocation.get("failure"):
                record_failure(
                    failures,
                    "preflight",
                    label,
                    workload["id"],
                    None,
                    invocation.get("failure_detail") or "preflight failed",
                    invocation,
                )
    return results


def measure_gnu_time_floor(
    tmpdir: Path,
    environment: dict[str, str],
    args: argparse.Namespace,
    deadline: float,
    failures: list[dict],
) -> dict:
    samples = []
    for index in range(GNU_TIME_FLOOR_RUNS):
        report_path = tmpdir / f"gnu-time-floor-{index}.time"
        argv = [GNU_TIME_PATH, "-o", str(report_path), "-v", "/bin/true"]
        invocation = run_process(
            argv,
            args.timeout_seconds,
            environment,
            min(deadline, time.monotonic() + args.workload_timeout_seconds),
        )
        record = {
            "index": index,
            "argv": argv,
            "external_wait4": invocation,
            "parsed": None,
            "parse_failure": None,
        }
        if invocation.get("failure"):
            record_failure(
                failures,
                "gnu_time_floor",
                "time",
                None,
                index,
                invocation.get("failure_detail") or "gnu time floor failed",
                invocation,
            )
            record["parse_failure"] = invocation.get("failure_detail")
        elif report_path.is_file():
            try:
                parsed = parse_time_report(
                    report_path.read_text(encoding="utf-8")
                )
                record["parsed"] = parsed
                if parsed["exit_status"] != 0:
                    record["parse_failure"] = (
                        f"/usr/bin/time /bin/true exit status "
                        f"{parsed['exit_status']}"
                    )
                    record_failure(
                        failures,
                        "gnu_time_floor",
                        "time",
                        None,
                        index,
                        record["parse_failure"],
                        invocation,
                    )
            except (OSError, ValueError) as exc:
                record["parse_failure"] = f"time report parse failed: {exc}"
                record_failure(
                    failures,
                    "gnu_time_floor",
                    "time",
                    None,
                    index,
                    record["parse_failure"],
                    invocation,
                )
        else:
            record["parse_failure"] = "time report file was not created"
            record_failure(
                failures,
                "gnu_time_floor",
                "time",
                None,
                index,
                record["parse_failure"],
                invocation,
            )
        samples.append(record)
    parsed_samples = [
        sample["parsed"] for sample in samples if sample["parsed"] is not None
    ]
    summary = summarize_metrics(
        parsed_samples,
        {
            "max_rss_bytes": "bytes",
            "max_rss_kib": "KiB",
            "user_seconds": "seconds",
            "system_seconds": "seconds",
            "major_faults": "count",
            "minor_faults": "count",
        },
    )
    return {
        "path": GNU_TIME_PATH,
        "runs_requested": GNU_TIME_FLOOR_RUNS,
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


def measure_sleep_calibration(
    tmpdir: Path,
    environment: dict[str, str],
    args: argparse.Namespace,
    deadline: float,
    failures: list[dict],
) -> dict:
    sleep_path = shutil.which("sleep") or "/usr/bin/sleep"
    load_before = read_loadavg()
    raw = []
    samples = []
    start_utc = utc_now()
    for index in range(CALIBRATION_WARMUP + CALIBRATION_SAMPLES):
        invocation = run_process(
            [sleep_path, CALIBRATION_SLEEP],
            args.timeout_seconds,
            environment,
            min(deadline, time.monotonic() + args.workload_timeout_seconds),
        )
        record = {
            "index": index,
            "warmup": index < CALIBRATION_WARMUP,
            "argv": invocation.get("argv"),
            "wall_seconds": invocation.get("wall_seconds"),
            "wall_ns": invocation.get("wall_ns"),
            "exit_code": invocation.get("exit_code"),
            "failure": invocation.get("failure"),
            "failure_detail": invocation.get("failure_detail"),
        }
        raw.append(record)
        if invocation.get("failure"):
            record_failure(
                failures,
                "calibration.sleep",
                "sleep",
                None,
                index,
                invocation.get("failure_detail") or "sleep calibration failed",
                invocation,
            )
            continue
        if not record["warmup"]:
            samples.append(record)
    summary = summarize([sample["wall_seconds"] for sample in samples])
    summary["unit"] = "seconds"
    nominal = float(CALIBRATION_SLEEP)
    measured_mean = summary.get("mean")
    return {
        "nominal_seconds": nominal,
        "true_value": {
            "definition": (
                "Measured wall time of a direct sleep 0.05 child around "
                "CLOCK_MONOTONIC, including spawn/exec and wait overhead."
            ),
            "wall_seconds": summary,
            "deviation_from_nominal_seconds": (
                measured_mean - nominal
                if measured_mean is not None
                else None
            ),
            "deviation_percent_of_nominal": (
                (measured_mean - nominal) / nominal * 100.0
                if measured_mean is not None
                else None
            ),
        },
        "instrument": (
            "Python os.posix_spawn plus os.wait4; time.monotonic_ns() read "
            "immediately before spawn and immediately after wait4 returns. "
            "The child is a direct sleep 0.05 process with stdout and stderr "
            "redirected to /dev/null."
        ),
        "command": [sleep_path, CALIBRATION_SLEEP],
        "command_string": shlex.join([sleep_path, CALIBRATION_SLEEP]),
        "sleep_path": sleep_path,
        "warmup_runs": CALIBRATION_WARMUP,
        "sample_count_requested": CALIBRATION_SAMPLES,
        "start_utc": start_utc,
        "end_utc": utc_now(),
        "loadavg_before": load_before,
        "loadavg_after": read_loadavg(),
        "conditions": {
            "environment": (
                "LC_ALL removed, LC_NUMERIC=C, other locale variables and "
                "PATH inherited from the host"
            ),
            "shared_host": True,
            "instrument_limit": (
                "Wall time includes Python spawn and wait overhead and direct "
                "sleep process startup; this is the measured true value used "
                "to bound the nominal 0.05 s calibrated short-sleep workloads, "
                "not a timer-resolution measurement."
            ),
        },
        "applies_to": ["direct_sleep005_r10", "shell_sleep005_r10"],
        "raw_samples": raw,
        "summary": summary,
    }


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


def perf_denial_text(exit_code: int | None, stderr_text: str) -> bool:
    if exit_code == 0:
        return False
    lowered = stderr_text.lower()
    return any(marker in lowered for marker in PERF_DENIAL_MARKERS)


def run_perf_sample(
    perf_path: str | None,
    tool_path: Path,
    tool_label: str,
    workload: dict,
    export_path: Path,
    stderr_path: Path,
    environment: dict[str, str],
    args: argparse.Namespace,
    deadline: float,
    sample_index: int,
    failures: list[dict],
) -> dict:
    if perf_path is None:
        return {
            "sample_index": sample_index,
            "tool": tool_label,
            "status": "unavailable",
            "reason": "perf was not found on PATH",
            "instrument_error": "perf binary missing",
            "exit_code": None,
            "argv": None,
            "argv_string": None,
            "task_clock_seconds": None,
            "cycles": None,
            "instructions": None,
            "parse_failure": None,
            "non_json_lines": [],
            "json_errors": [],
        }
    argv = [
        perf_path,
        "stat",
        "-j",
        "--no-inherit",
        "-e",
        PERF_EVENT_SPEC,
        str(tool_path),
        *materialize_args(workload, export_path),
    ]
    invocation = run_process(
        argv,
        args.timeout_seconds,
        environment,
        min(deadline, time.monotonic() + args.workload_timeout_seconds),
        stderr_path=stderr_path,
    )
    stderr_text = (
        stderr_path.read_text(encoding="utf-8", errors="replace")
        if stderr_path.is_file()
        else ""
    )
    parsed = parse_perf_stderr(stderr_text)
    record = {
        "sample_index": sample_index,
        "tool": tool_label,
        "status": "measured",
        "argv": argv,
        "argv_string": shlex.join(argv),
        "exit_code": invocation.get("exit_code"),
        "timed_out": invocation.get("timed_out"),
        "wall_seconds": invocation.get("wall_seconds"),
        "task_clock_seconds": None,
        "cycles": None,
        "instructions": None,
        "parse_failure": None,
        "reason": None,
        "instrument_error": None,
        "non_json_lines": parsed["non_json_lines"],
        "json_errors": parsed["json_errors"],
    }
    if invocation.get("failure"):
        if perf_denial_text(invocation.get("exit_code"), stderr_text):
            record["status"] = "unavailable"
            record["reason"] = "perf counters denied at run time"
            record["instrument_error"] = truncate_text(stderr_text.strip())
            record["parse_failure"] = record["reason"]
            return record
        if invocation.get("spawn_error") or not invocation.get("exit_code"):
            record["status"] = "unavailable"
            record["reason"] = (
                invocation.get("failure_detail")
                or "perf invocation could not start"
            )
            record["instrument_error"] = truncate_text(stderr_text.strip())
            record["parse_failure"] = record["reason"]
            record_failure(
                failures,
                f"{workload['id']}.perf",
                tool_label,
                workload["id"],
                sample_index,
                invocation.get("failure_detail") or record["reason"],
                invocation,
            )
            return record
    failure_parts = []
    if invocation.get("failure"):
        failure_parts.append(invocation.get("failure_detail"))
    if parsed["json_errors"]:
        failure_parts.extend(parsed["json_errors"])
    observed = set(parsed["events"])
    expected = set(PERF_EVENTS)
    if observed != expected and not failure_parts:
        failure_parts.append(
            "perf events mismatch: expected "
            f"{sorted(expected)}, observed {sorted(observed)}"
        )
    if not failure_parts:
        try:
            task_clock_obj = parsed["events"]["task-clock:u"]
            if task_clock_obj.get("unit") != "msec":
                raise ValueError(
                    "task-clock unit is "
                    f"{task_clock_obj.get('unit')!r}, expected 'msec'"
                )
            record["task_clock_seconds"] = (
                float(task_clock_obj["counter-value"]) / 1000.0
            )
            record["cycles"] = float(
                parsed["events"]["cycles:u"]["counter-value"]
            )
            record["instructions"] = float(
                parsed["events"]["instructions:u"]["counter-value"]
            )
        except (TypeError, ValueError, KeyError) as exc:
            failure_parts.append(f"perf value parse failed: {exc}")
    if failure_parts:
        record["status"] = "unavailable"
        record["reason"] = "perf output parse failed or invocation failed"
        record["parse_failure"] = "; ".join(
            str(part) for part in failure_parts if part
        )
        record["instrument_error"] = truncate_text(stderr_text.strip())
        record_failure(
            failures,
            f"{workload['id']}.perf_parse",
            tool_label,
            workload["id"],
            sample_index,
            record["parse_failure"],
            invocation,
        )
    return record


def run_gnu_time_sample(
    tool_path: Path,
    tool_label: str,
    workload: dict,
    report_path: Path,
    export_path: Path,
    environment: dict[str, str],
    args: argparse.Namespace,
    deadline: float,
    sample_index: int,
    failures: list[dict],
) -> dict:
    argv = [
        GNU_TIME_PATH,
        "-o",
        str(report_path),
        "-v",
        str(tool_path),
        *materialize_args(workload, export_path),
    ]
    invocation = run_process(
        argv,
        args.timeout_seconds,
        environment,
        min(deadline, time.monotonic() + args.workload_timeout_seconds),
    )
    record = {
        "sample_index": sample_index,
        "tool": tool_label,
        "argv": argv,
        "argv_string": shlex.join(argv),
        "exit_code": invocation.get("exit_code"),
        "timed_out": invocation.get("timed_out"),
        "wall_seconds": invocation.get("wall_seconds"),
        "parsed_time_report": None,
        "parse_failure": None,
        "failure": invocation.get("failure"),
        "failure_detail": invocation.get("failure_detail"),
    }
    if invocation.get("failure"):
        record_failure(
            failures,
            f"{workload['id']}.gnu_time",
            tool_label,
            workload["id"],
            sample_index,
            invocation.get("failure_detail") or "gnu time invocation failed",
            invocation,
        )
    if report_path.is_file():
        try:
            parsed = parse_time_report(report_path.read_text(encoding="utf-8"))
            record["parsed_time_report"] = parsed
            if parsed["exit_status"] != 0:
                record["parse_failure"] = (
                    f"/usr/bin/time report Exit status is {parsed['exit_status']}"
                )
            elif invocation.get("exit_code") not in (0, None):
                record["parse_failure"] = (
                    f"/usr/bin/time invocation exited with status "
                    f"{invocation.get('exit_code')}"
                )
        except (OSError, ValueError) as exc:
            record["parse_failure"] = f"time report parse failed: {exc}"
    else:
        record["parse_failure"] = "time report file was not created"
    if record["parse_failure"]:
        record_failure(
            failures,
            f"{workload['id']}.gnu_time_parse",
            tool_label,
            workload["id"],
            sample_index,
            record["parse_failure"],
            invocation,
        )
    return record


def extract_trace_args(callpart: str) -> list[str]:
    stripped = re.sub(r"\s*\[[a-z-]+\]\s*$", "", callpart)
    first = stripped.find("(")
    last = stripped.rfind(")")
    if first == -1 or last == -1 or last <= first:
        return []
    inner = stripped[first + 1 : last]
    return [part.strip() for part in inner.split(",")]


def parse_int_token(token: str) -> int | None:
    text = token.strip()
    if not text:
        return None
    try:
        if text.lower().startswith(("0x", "-0x", "+0x")):
            return int(text, 16)
        return int(text, 10)
    except ValueError:
        return None


def parse_return_text(text: str) -> tuple[bool | None, int | None]:
    success = re.search(r"Success\((0x[0-9a-fA-F]+)\)", text)
    if success:
        return True, int(success.group(1), 16)
    failure = re.search(r"Failure\((0x[0-9a-fA-F]+)\)", text)
    if failure:
        return False, None
    return None, None


def parse_lackey_trace(log_path: Path) -> dict:
    text = log_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    parent_pid = None
    for line in lines:
        match = COMMAND_RE.match(line)
        if match:
            parent_pid = int(match.group(1))
            break
    if parent_pid is None:
        raise ValueError("lackey log lacks a Command header with the pid")

    syscall_counts: Counter[str] = Counter()
    pending: dict[tuple[int, int, int], deque] = defaultdict(deque)
    parser_notes: list[str] = []
    child_pids: set[int] = set()
    parent_call_lines = 0
    syscall_lines = 0

    active_fds = {0, 1, 2}
    max_fd_number = 2
    max_known_active_descriptors = len(active_fds)
    final_known_open_fds = sorted(active_fds)
    opened_descriptor_count = 0
    closed_descriptor_count = 0
    opened_descriptors: list[int] = []
    closed_descriptors: list[int] = []
    unknown_close_fds = 0
    tracked_call_counts: Counter[str] = Counter()
    pair_calls = 0
    successful_pair_calls = 0
    unresolved_pair_descriptors = 0
    duplicate_calls = 0
    fcntl_dup_calls = 0
    fcntl_calls = 0
    unresolved_sync_returns = 0
    unresolved_async_calls = 0

    child_process_counts = {name: 0 for name in CHILD_PROCESS_SYSCALLS}
    failed_child_process_calls = 0

    def finish_call(
        name: str,
        args_tokens: list[str],
        success: bool | None,
        retval: int | None,
    ) -> None:
        nonlocal max_fd_number, max_known_active_descriptors
        nonlocal opened_descriptor_count, closed_descriptor_count
        nonlocal unknown_close_fds, pair_calls, successful_pair_calls
        nonlocal unresolved_pair_descriptors, duplicate_calls
        nonlocal fcntl_dup_calls, fcntl_calls, failed_child_process_calls
        nonlocal final_known_open_fds

        if name in CHILD_PROCESS_SYSCALLS:
            if success:
                child_process_counts[name] += 1
            else:
                failed_child_process_calls += 1

        if name in PAIR_FD_SYSCALLS:
            tracked_call_counts[name] += 1
            if success:
                pair_calls += 1
                successful_pair_calls += 1
                unresolved_pair_descriptors += 2
            return

        if name in TRACKED_FD_SYSCALLS:
            tracked_call_counts[name] += 1

        if not success:
            return

        if name in FD_RETURN_SYSCALLS and retval is not None:
            fd = retval
            active_fds.add(fd)
            opened_descriptor_count += 1
            opened_descriptors.append(fd)
            max_fd_number = max(max_fd_number, fd)
            max_known_active_descriptors = max(
                max_known_active_descriptors, len(active_fds)
            )
        elif name == "close":
            fd = parse_int_token(args_tokens[0]) if args_tokens else None
            if fd is None:
                unknown_close_fds += 1
            else:
                if fd in active_fds:
                    active_fds.discard(fd)
                else:
                    unknown_close_fds += 1
                closed_descriptor_count += 1
                closed_descriptors.append(fd)
        elif name == "dup" and retval is not None:
            duplicate_calls += 1
            fd = retval
            active_fds.add(fd)
            opened_descriptor_count += 1
            opened_descriptors.append(fd)
            max_fd_number = max(max_fd_number, fd)
            max_known_active_descriptors = max(
                max_known_active_descriptors, len(active_fds)
            )
        elif name in ("dup2", "dup3"):
            duplicate_calls += 1
            fd = parse_int_token(args_tokens[1]) if len(args_tokens) > 1 else None
            if fd is not None:
                active_fds.add(fd)
                opened_descriptor_count += 1
                opened_descriptors.append(fd)
                max_fd_number = max(max_fd_number, fd)
                max_known_active_descriptors = max(
                    max_known_active_descriptors, len(active_fds)
                )
        elif name == "fcntl":
            fcntl_calls += 1
            cmd = parse_int_token(args_tokens[1]) if len(args_tokens) > 1 else None
            if cmd in (0, 1030) and retval is not None:
                fcntl_dup_calls += 1
                duplicate_calls += 1
                fd = retval
                active_fds.add(fd)
                opened_descriptor_count += 1
                opened_descriptors.append(fd)
                max_fd_number = max(max_fd_number, fd)
                max_known_active_descriptors = max(
                    max_known_active_descriptors, len(active_fds)
                )

    for line in lines:
        match = SYSCALL_RE.match(line)
        if not match:
            continue
        syscall_lines += 1
        pid = int(match.group(1))
        tid = int(match.group(2))
        nr = int(match.group(3))
        rest = match.group(4)
        if pid != parent_pid:
            child_pids.add(pid)
            continue
        if rest.startswith("..."):
            key = (pid, tid, nr)
            if not pending[key]:
                parser_notes.append(
                    f"continuation without pending call at syscall {nr}"
                )
                continue
            call = pending[key].popleft()
            success, retval = parse_return_text(rest)
            finish_call(
                call["name"], call["args"], success, retval
            )
            continue

        parent_call_lines += 1
        if " --> " in rest:
            callpart, retpart = rest.split(" --> ", 1)
        else:
            callpart, retpart = rest, ""
        name_match = re.match(r"([A-Za-z0-9_]+)", callpart.strip())
        raw_name = name_match.group(1) if name_match else "unknown"
        if raw_name.startswith("sys_"):
            name = raw_name[4:]
        elif raw_name.startswith("unimplemented"):
            name = "unimplemented"
        else:
            name = raw_name
        args_tokens = extract_trace_args(callpart)
        syscall_counts[name] += 1
        call = {"name": name, "args": args_tokens}
        if "[async] ..." in rest:
            pending[(pid, tid, nr)].append(call)
            continue
        success, retval = parse_return_text(rest)
        if success is None and retpart.strip() and "Failure(" not in rest:
            unresolved_sync_returns += 1
        finish_call(name, args_tokens, success, retval)

    unresolved_async_calls = sum(len(queue) for queue in pending.values())
    final_known_open_fds = sorted(active_fds)

    descriptor = {
        "inherited_descriptors": {
            "fds": [0, 1, 2],
            "count": 3,
            "note": "Descriptors 0, 1, and 2 are inherited and reported separately.",
        },
        "tracked_syscalls": list(TRACKED_FD_SYSCALLS),
        "tracked_call_counts": dict(sorted(tracked_call_counts.items())),
        "max_fd_number": max_fd_number,
        "max_known_active_descriptors": max_known_active_descriptors,
        "final_known_open_fds": final_known_open_fds,
        "opened_descriptor_count": opened_descriptor_count,
        "closed_descriptor_count": closed_descriptor_count,
        "opened_descriptors": opened_descriptors,
        "closed_descriptors": closed_descriptors,
        "unknown_close_fds": unknown_close_fds,
        "duplicate_calls": duplicate_calls,
        "fcntl_calls": fcntl_calls,
        "fcntl_dup_calls": fcntl_dup_calls,
        "pair_fd_syscalls_successful": pair_calls,
        "unresolved_pair_descriptors": unresolved_pair_descriptors,
        "unresolved_async_calls": unresolved_async_calls,
        "unresolved_sync_returns": unresolved_sync_returns,
    }
    child_process = {
        "counts_by_syscall": dict(child_process_counts),
        "total_successful": sum(child_process_counts.values()),
        "failed_child_process_calls": failed_child_process_calls,
    }
    return {
        "parent_pid": parent_pid,
        "child_pids_observed": sorted(child_pids),
        "syscall_line_count": syscall_lines,
        "parent_syscall_call_count": parent_call_lines,
        "syscall_counts": dict(sorted(syscall_counts.items())),
        "descriptor": descriptor,
        "child_process": child_process,
        "parser_notes": parser_notes,
    }


def run_valgrind_trace(
    valgrind_path: str,
    tool_path: Path,
    tool_label: str,
    workload: dict,
    log_path: Path,
    stderr_path: Path,
    export_path: Path,
    environment: dict[str, str],
    args: argparse.Namespace,
    deadline: float,
    trace_index: int,
    failures: list[dict],
) -> dict:
    argv = [
        valgrind_path,
        "--tool=lackey",
        "--trace-syscalls=yes",
        "--trace-children=no",
        f"--log-file={log_path}",
        str(tool_path),
        *materialize_args(workload, export_path),
    ]
    invocation = run_process(
        argv,
        args.timeout_seconds,
        environment,
        min(deadline, time.monotonic() + args.workload_timeout_seconds),
        stderr_path=stderr_path,
    )
    record = {
        "trace_index": trace_index,
        "tool": tool_label,
        "argv": argv,
        "argv_string": shlex.join(argv),
        "log_path": str(log_path),
        "exit_code": invocation.get("exit_code"),
        "timed_out": invocation.get("timed_out"),
        "failure": invocation.get("failure"),
        "failure_detail": invocation.get("failure_detail"),
        "log_exists": log_path.is_file(),
        "log_size_bytes": None,
        "log_sha256": None,
        "trace_line_count": None,
        "parent_pid": None,
        "child_pids_observed": [],
        "syscall_line_count": None,
        "parent_syscall_call_count": None,
        "syscall_counts": {},
        "descriptor": None,
        "child_process": None,
        "parser_notes": [],
        "parse_failure": None,
        "stderr": None,
    }
    if invocation.get("failure"):
        record["stderr"] = read_text_if_exists(stderr_path)
        record_failure(
            failures,
            f"{workload['id']}.valgrind",
            tool_label,
            workload["id"],
            trace_index,
            invocation.get("failure_detail") or "valgrind invocation failed",
            invocation,
        )
        record["parse_failure"] = record["failure_detail"]
        return record
    if not log_path.is_file():
        record["stderr"] = read_text_if_exists(stderr_path)
        record["parse_failure"] = "valgrind lackey log file was not created"
        record_failure(
            failures,
            f"{workload['id']}.valgrind_log",
            tool_label,
            workload["id"],
            trace_index,
            record["parse_failure"],
            invocation,
        )
        return record
    try:
        record["log_size_bytes"] = log_path.stat().st_size
        record["log_sha256"] = sha256_file(log_path)
        record["trace_line_count"] = len(
            log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        )
        parsed = parse_lackey_trace(log_path)
    except (OSError, ValueError) as exc:
        record["stderr"] = read_text_if_exists(stderr_path)
        record["parse_failure"] = f"lackey log parse failed: {exc}"
        record_failure(
            failures,
            f"{workload['id']}.valgrind_parse",
            tool_label,
            workload["id"],
            trace_index,
            record["parse_failure"],
            invocation,
        )
        return record
    record.update(
        {
            "parent_pid": parsed["parent_pid"],
            "child_pids_observed": parsed["child_pids_observed"],
            "syscall_line_count": parsed["syscall_line_count"],
            "parent_syscall_call_count": parsed["parent_syscall_call_count"],
            "syscall_counts": parsed["syscall_counts"],
            "descriptor": parsed["descriptor"],
            "child_process": parsed["child_process"],
            "parser_notes": parsed["parser_notes"],
        }
    )
    return record


def compare_valgrind_traces(traces: list[dict]) -> dict:
    if len(traces) < 2:
        return {
            "trace_count": len(traces),
            "comparison_available": False,
            "reason": "fewer than two valgrind lackey traces recorded",
        }
    first, second = traces[0], traces[1]
    c1 = first.get("syscall_counts") or {}
    c2 = second.get("syscall_counts") or {}
    names = sorted(set(c1) | set(c2))
    differences = {}
    for name in names:
        if c1.get(name, 0) != c2.get(name, 0):
            differences[name] = {
                "trace_1": c1.get(name, 0),
                "trace_2": c2.get(name, 0),
            }
    d1 = first.get("descriptor") or {}
    d2 = second.get("descriptor") or {}
    descriptor_fields = (
        "max_fd_number",
        "max_known_active_descriptors",
        "opened_descriptor_count",
        "closed_descriptor_count",
        "unresolved_pair_descriptors",
        "unknown_close_fds",
    )
    descriptor_differences = {}
    for field in descriptor_fields:
        if d1.get(field) != d2.get(field):
            descriptor_differences[field] = {
                "trace_1": d1.get(field),
                "trace_2": d2.get(field),
            }
    if d1.get("final_known_open_fds") != d2.get("final_known_open_fds"):
        descriptor_differences["final_known_open_fds"] = {
            "trace_1": d1.get("final_known_open_fds"),
            "trace_2": d2.get("final_known_open_fds"),
        }
    child1 = first.get("child_process") or {}
    child2 = second.get("child_process") or {}
    child_differences = {}
    if child1.get("counts_by_syscall") != child2.get("counts_by_syscall"):
        child_differences["counts_by_syscall"] = {
            "trace_1": child1.get("counts_by_syscall"),
            "trace_2": child2.get("counts_by_syscall"),
        }
    if child1.get("total_successful") != child2.get("total_successful"):
        child_differences["total_successful"] = {
            "trace_1": child1.get("total_successful"),
            "trace_2": child2.get("total_successful"),
        }
    syscalls_identical = not differences
    descriptor_identical = not descriptor_differences
    child_identical = not child_differences
    return {
        "trace_count": len(traces),
        "comparison_available": True,
        "syscalls_identical": syscalls_identical,
        "syscall_count_differences": differences,
        "parent_syscall_totals": [
            first.get("parent_syscall_call_count"),
            second.get("parent_syscall_call_count"),
        ],
        "descriptor_identical": descriptor_identical,
        "descriptor_differences": descriptor_differences,
        "child_process_identical": child_identical,
        "child_process_differences": child_differences,
        "all_compared_fields_identical": (
            syscalls_identical and descriptor_identical and child_identical
        ),
        "interpretation": (
            "Identical means the recorded parent-pid syscall counts, "
            "descriptor high-water fields, and child process counts match "
            "across the two valgrind lackey traces; any difference is "
            "recorded rather than suppressed."
        ),
    }


def run_workload(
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
                *materialize_args(workload, warmup_export),
            ]
            warmup_invocation = run_process(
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
                record_failure(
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
                record_failure(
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
                *materialize_args(workload, ext_path),
            ]
            external_invocation = run_process(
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
                external_record["stderr"] = read_text_if_exists(stderr_path)
                record_failure(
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
            perf_record = run_perf_sample(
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
            gnu_time_record = run_gnu_time_sample(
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

    for trace_index in range(VALGRIND_TRACES_PER_TOOL):
        if abort_state["abort"] or time.monotonic() > workload_deadline:
            if time.monotonic() > workload_deadline and not abort_state["abort"]:
                detail = (
                    f"workload {workload['id']} exceeded per-workload budget "
                    f"{args.workload_timeout_seconds} seconds before valgrind"
                )
                record_failure(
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
            trace_record = run_valgrind_trace(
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
        tool_blocks[label] = build_tool_block(
            label,
            workload,
            collected[label],
            binaries[label],
            provenance[label]["provenance"],
            provenance["checks"],
            load_before,
            load_after=None,
        )

    fill_workload_deltas(tool_blocks["candidate"], tool_blocks["reference"])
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
            "candidate": workload_argv_template("candidate", workload),
            "reference": workload_argv_template("reference", workload),
        },
        "samples_requested": args.samples,
        "warmup_invocations_requested": args.warmup_invocations,
        "warmup_invocations": warmup_records,
        "warmup_policy": (
            "Discarded external wait4 invocations before the sample loop: "
            "candidate and reference each run the same workload argv once "
            "before timed samples begin."
        ),
        "valgrind_traces_per_tool": VALGRIND_TRACES_PER_TOOL,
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


def build_tool_block(
    label: str,
    workload: dict,
    collected: dict,
    binary: dict,
    provenance_entry: dict,
    all_provenance_checks: list[dict],
    load_before: dict | None,
    load_after: dict | None,
) -> dict:
    external = collected["external"]
    perf_records = collected["perf"]
    gnu_records = collected["gnu_time"]
    traces = collected["valgrind"]

    binary_metadata = {
        "status": "measured",
        "tool": label,
        "path": binary.get("resolved_path"),
        "requested_path": binary.get("requested_path"),
        "size_bytes": binary.get("size_bytes"),
        "sha256": binary.get("sha256"),
        "file_output": binary.get("file_output"),
        "stripped_state": binary.get("stripped_state"),
        "version_output": binary.get("version_output"),
        "version_exit_code": binary.get("version_exit_code"),
        "version_command": binary.get("version_command"),
        "provenance": provenance_entry,
        "provenance_checks": [
            check
            for check in all_provenance_checks
            if check["name"].startswith(label)
        ],
    }

    external_summary = summarize_metrics(
        external, EXTERNAL_SUMMARY_METRICS
    )
    wall_metrics = (
        "wall_seconds",
        "wall_ns",
        "user_seconds",
        "system_seconds",
        "cpu_total_seconds",
    )
    wall_samples = [
        {
            "sample_index": record.get("sample_index"),
            "tool": record.get("tool"),
            "position_in_pair": record.get("position_in_pair"),
            "pair_order": record.get("pair_order"),
            "export_path": record.get("export_path"),
            "wall_seconds": record.get("wall_seconds"),
            "wall_ns": record.get("wall_ns"),
            "user_seconds": record.get("user_seconds"),
            "system_seconds": record.get("system_seconds"),
            "cpu_total_seconds": record.get("cpu_total_seconds"),
            "exit_code": record.get("exit_code"),
            "timed_out": record.get("timed_out"),
            "failure": record.get("failure"),
            "failure_detail": record.get("failure_detail"),
            "stderr": record.get("stderr"),
        }
        for record in external
    ]
    wall_time_dimension = {
        "status": "measured",
        "instrument": (
            "Python os.posix_spawn plus os.wait4 with time.monotonic_ns() "
            "read immediately before spawn and immediately after wait4; "
            "ru_utime and ru_stime from wait4; stdout is /dev/null and stderr "
            "is captured to a temporary file."
        ),
        "samples": wall_samples,
        "summary": {
            metric: external_summary[metric] for metric in wall_metrics
        },
        "summary_all_wait4_metrics": external_summary,
        "limits": [
            "Wall time includes Python spawn and wait overhead and tool startup; differences near that overhead cannot be resolved.",
            "wait4 rusage includes CPU time and resource usage of benchmark descendants that the tool waited for; unseparated total CPU cannot attribute tool CPU.",
            "The host is shared; load averages are recorded but no CPU affinity, governor, frequency, or cache state is changed, and drop_caches is not used.",
            "Small workloads such as true approach process and scheduler resolution; dispersion is reported rather than treating one run as a claim.",
        ],
        "delta_vs_reference": None,
    }

    perf_unavailable = [
        record
        for record in perf_records
        if record.get("status") != "measured"
        or record.get("parse_failure") is not None
    ]
    paired_cpu_samples = []
    for index, ext in enumerate(external):
        perf = perf_records[index] if index < len(perf_records) else {}
        if (
            perf.get("status") == "measured"
            and perf.get("parse_failure") is None
        ):
            derived_child = (
                ext.get("cpu_total_seconds") - perf.get("task_clock_seconds")
                if ext.get("cpu_total_seconds") is not None
                and perf.get("task_clock_seconds") is not None
                else None
            )
            paired_cpu_samples.append(
                {
                    "sample_index": index,
                    "external_total_cpu_seconds": ext.get(
                        "cpu_total_seconds"
                    ),
                    "external_user_seconds": ext.get("user_seconds"),
                    "external_system_seconds": ext.get("system_seconds"),
                    "parent_task_clock_seconds": perf.get(
                        "task_clock_seconds"
                    ),
                    "parent_cycles": perf.get("cycles"),
                    "parent_instructions": perf.get("instructions"),
                    "derived_child_cpu_seconds": derived_child,
                    "derived_child_cpu_label": SHELL_CPU_DERIVED_LABEL,
                    "perf_exit_code": perf.get("exit_code"),
                }
            )
    if paired_cpu_samples and not perf_unavailable:
        parent_summary = summarize_metrics(
            paired_cpu_samples,
            {
                "external_total_cpu_seconds": "seconds",
                "parent_task_clock_seconds": "seconds",
                "parent_cycles": "count",
                "parent_instructions": "count",
                "derived_child_cpu_seconds": "seconds",
            },
        )
        negative_derived = [
            sample["derived_child_cpu_seconds"]
            for sample in paired_cpu_samples
            if sample.get("derived_child_cpu_seconds") is not None
            and sample["derived_child_cpu_seconds"] < 0
        ]
        parent_vs_child_dimension = {
            "status": "measured",
            "instrument": (
                "Parent-only tool CPU, cycles, and instructions come from "
                "perf stat -j --no-inherit -e task-clock:u,cycles:u,"
                "instructions:u in a separate invocation per sample. "
                "External total CPU comes from posix_spawn plus wait4. "
                "Derived child CPU is unclamped external total CPU minus "
                "parent task-clock."
            ),
            "samples": paired_cpu_samples,
            "summary": parent_summary,
            "derived_child_cpu": {
                "label": SHELL_CPU_DERIVED_LABEL,
                "unclamped": True,
                "negative_values": negative_derived,
                "negative_count": len(negative_derived),
                "summary": parent_summary["derived_child_cpu_seconds"],
            },
            "limits": [
                "Parent perf task-clock includes scheduling and syscall time, is quantized by the perf output resolution (0.001 ms in msec JSON), and excludes descendants.",
                "Parent cycles and instructions are parent user-space counters without call graphs.",
                SHELL_CPU_DERIVED_LABEL,
                "Export and reporting work is included in parent tool CPU because the perf invocation runs the same workload with its own fresh temporary export path.",
                "The host is shared; load averages are recorded but no CPU affinity, frequency, or cache state is changed.",
            ],
            "delta_vs_reference": None,
        }
    else:
        first_error = next(
            (
                record.get("instrument_error") or record.get("reason")
                for record in perf_records
                if record.get("status") != "measured"
                or record.get("parse_failure") is not None
            ),
            "perf counters unavailable",
        )
        first_reason = next(
            (
                record.get("reason")
                for record in perf_records
                if record.get("reason")
            ),
            "perf counters unavailable for this tool and workload",
        )
        parent_vs_child_dimension = {
            "status": "unavailable",
            "instrument": (
                "Parent-only perf stat -j --no-inherit and derived child CPU"
            ),
            "samples": paired_cpu_samples,
            "unavailable": {
                "reason": first_reason,
                "instrument_error": first_error,
                "sample_count": len(perf_records),
                "unavailable_sample_count": len(perf_unavailable),
            },
            "unavailable_samples": [
                {
                    "sample_index": record.get("sample_index"),
                    "status": record.get("status"),
                    "reason": record.get("reason"),
                    "instrument_error": record.get("instrument_error"),
                    "exit_code": record.get("exit_code"),
                    "argv_string": record.get("argv_string"),
                }
                for record in perf_records
                if record.get("status") != "measured"
                or record.get("parse_failure") is not None
            ],
            "delta_vs_reference": None,
        }

    gnu_parsed = [
        record["parsed_time_report"]
        for record in gnu_records
        if record.get("parsed_time_report") is not None
    ]
    gnu_time_summary = summarize_metrics(
        gnu_parsed,
        {
            "max_rss_bytes": "bytes",
            "max_rss_kib": "KiB",
            "user_seconds": "seconds",
            "system_seconds": "seconds",
            "elapsed_seconds": "seconds",
            "major_faults": "count",
            "minor_faults": "count",
            "file_system_inputs": "count",
            "file_system_outputs": "count",
            "voluntary_context_switches": "count",
            "involuntary_context_switches": "count",
        },
    )
    wait4_rss_summary = summarize_metrics(
        external, {"peak_rss_bytes": "bytes", "ru_maxrss_kib": "KiB"}
    )
    tool_only_peak_rss_dimension = {
        "status": "measured",
        "instrument": (
            "/usr/bin/time -o <temp-report> -v <tool> <same workload argv> "
            "measures tool-process maximum resident set size; wait4 ru_maxrss "
            "from the external invocation records the inherited-parent RSS "
            "floor."
        ),
        "gnu_time_samples": [
            {
                "sample_index": record.get("sample_index"),
                "tool": record.get("tool"),
                "exit_code": record.get("exit_code"),
                "timed_out": record.get("timed_out"),
                "max_rss_bytes": (
                    record["parsed_time_report"].get("max_rss_bytes")
                    if record.get("parsed_time_report") is not None
                    else None
                ),
                "max_rss_kib": (
                    record["parsed_time_report"].get("max_rss_kib")
                    if record.get("parsed_time_report") is not None
                    else None
                ),
                "parse_failure": record.get("parse_failure"),
                "failure_detail": record.get("failure_detail"),
            }
            for record in gnu_records
        ],
        "gnu_time_summary": gnu_time_summary,
        "wait4_inherited_parent_rss_floor": {
            "samples": [
                {
                    "sample_index": record.get("sample_index"),
                    "peak_rss_bytes": record.get("peak_rss_bytes"),
                    "ru_maxrss_kib": record.get("ru_maxrss_kib"),
                }
                for record in external
            ],
            "summary": wait4_rss_summary,
        },
        "limits": [
            "The /usr/bin/time parent sets an inherited-parent RSS floor; tool-process peak RSS near that floor is not resolvable.",
            "Tool-process peak RSS from /usr/bin/time is not a measurement of descendant peak RSS and does not claim that tool-process RSS equals child memory.",
            "The wait4 ru_maxrss of the spawned tool includes pages inherited from the Python measurement process before exec; when the inherited resident set is larger than the tool's own peak, the recorded peak_rss_bytes is the parent's resident floor.",
            "The wait4 peak_rss_bytes is the tool process ru_maxrss, not a separate measurement of descendant peak RSS.",
        ],
        "delta_vs_reference": None,
    }

    determinism = compare_valgrind_traces(traces)
    trace_one = traces[0] if traces else {}
    syscall_counts_dimension = {
        "status": "measured" if traces else "unavailable",
        "instrument": (
            "valgrind --tool=lackey --trace-syscalls=yes --trace-children=no "
            "--log-file=<temp-log> <tool> <same workload argv>; counts are "
            "filtered to the parent pid parsed from the Command header."
        ),
        "traces": traces,
        "determinism": determinism,
        "summary": {
            "trace_count": len(traces),
            "parent_pid": trace_one.get("parent_pid"),
            "parent_syscall_total_trace_1": trace_one.get(
                "parent_syscall_call_count"
            ),
            "syscall_counts_trace_1": trace_one.get("syscall_counts"),
            "identical_across_traces": determinism.get("syscalls_identical"),
        },
        "limits": [
            "Syscall counts come from valgrind's syscall translation, not from kernel tracepoints.",
            "Counts exclude traced children after exec and exclude pre-exec child syscalls recorded under the cloned child pid; only the parent pid is counted.",
            "Counts depend on PATH, environment, glibc, kernel, and workload.",
            "This is a static footprint instrument unrelated to timing and does not measure syscall latency or duration.",
            "Asynchronous syscall continuations are paired with their call start so each call is counted once.",
        ],
        "delta_vs_reference": None,
    }

    descriptor_trace_one = trace_one.get("descriptor") or {}
    descriptor_dimension = {
        "status": "measured" if traces else "unavailable",
        "instrument": (
            "Derived from the same parent-pid valgrind lackey syscall trace "
            "by tracking successful descriptor-returning calls."
        ),
        "traces": [
            {
                "trace_index": trace.get("trace_index"),
                "parent_pid": trace.get("parent_pid"),
                "descriptor": trace.get("descriptor"),
                "parse_failure": trace.get("parse_failure"),
            }
            for trace in traces
        ],
        "tracked_syscalls": list(TRACKED_FD_SYSCALLS),
        "inherited_descriptors": {
            "fds": [0, 1, 2],
            "count": 3,
            "note": "Descriptors 0, 1, and 2 are inherited and reported separately.",
        },
        "determinism": {
            "trace_count": determinism.get("trace_count"),
            "comparison_available": determinism.get("comparison_available"),
            "descriptor_identical": determinism.get("descriptor_identical"),
            "descriptor_differences": determinism.get(
                "descriptor_differences"
            ),
        },
        "summary": {
            "trace_count": len(traces),
            "descriptor_trace_1": descriptor_trace_one,
            "identical_across_traces": determinism.get(
                "descriptor_identical"
            ),
        },
        "limits": [
            "Descriptors 0-2 are inherited and reported separately from opened descriptors.",
            "Valgrind-internal descriptors are not in the guest trace.",
            "pipe, pipe2, and socketpair return two descriptor numbers through a memory pointer that the lackey trace does not print; those calls are counted and two descriptors each are recorded as unresolved rather than assigned guessed numbers.",
            "Only the tracked syscall list is inspected; fcntl duplication is tracked for F_DUPFD (0) and F_DUPFD_CLOEXEC (1030).",
            "Successful returns are taken from valgrind Success lines; failed calls do not raise the high-water mark.",
        ],
        "delta_vs_reference": None,
    }

    child_trace_one = trace_one.get("child_process") or {}
    child_process_dimension = {
        "status": "measured" if traces else "unavailable",
        "instrument": (
            "Successful parent-pid clone, clone3, fork, and vfork calls in the "
            "same valgrind lackey syscall trace."
        ),
        "traces": [
            {
                "trace_index": trace.get("trace_index"),
                "parent_pid": trace.get("parent_pid"),
                "child_process": trace.get("child_process"),
                "parse_failure": trace.get("parse_failure"),
            }
            for trace in traces
        ],
        "determinism": {
            "trace_count": determinism.get("trace_count"),
            "comparison_available": determinism.get("comparison_available"),
            "child_process_identical": determinism.get(
                "child_process_identical"
            ),
            "child_process_differences": determinism.get(
                "child_process_differences"
            ),
        },
        "summary": {
            "trace_count": len(traces),
            "child_process_trace_1": child_trace_one,
            "identical_across_traces": determinism.get(
                "child_process_identical"
            ),
        },
        "limits": [
            "Counts successful clone, clone3, fork, and vfork calls in the parent pid only.",
            "Excludes children spawned by children because those calls occur under child pids outside the parent-pid filter.",
            "clone calls include any thread or process creation the parent performs; the by-syscall counts are recorded separately.",
        ],
        "delta_vs_reference": None,
    }

    wait4_page_samples = [
        {
            "sample_index": record.get("sample_index"),
            "ru_minflt": record.get("ru_minflt"),
            "ru_majflt": record.get("ru_majflt"),
            "ru_inblock": record.get("ru_inblock"),
            "ru_oublock": record.get("ru_oublock"),
            "ru_nvcsw": record.get("ru_nvcsw"),
            "ru_nivcsw": record.get("ru_nivcsw"),
        }
        for record in external
    ]
    wait4_page_summary = summarize_metrics(
        wait4_page_samples,
        {
            "ru_minflt": "count",
            "ru_majflt": "count",
            "ru_inblock": "count",
            "ru_oublock": "count",
            "ru_nvcsw": "count",
            "ru_nivcsw": "count",
        },
    )
    gnu_time_page_samples = [
        {
            "sample_index": record.get("sample_index"),
            "major_faults": record["parsed_time_report"].get("major_faults"),
            "minor_faults": record["parsed_time_report"].get("minor_faults"),
            "file_system_inputs": record["parsed_time_report"].get(
                "file_system_inputs"
            ),
            "file_system_outputs": record["parsed_time_report"].get(
                "file_system_outputs"
            ),
            "voluntary_context_switches": record["parsed_time_report"].get(
                "voluntary_context_switches"
            ),
            "involuntary_context_switches": record["parsed_time_report"].get(
                "involuntary_context_switches"
            ),
        }
        for record in gnu_records
        if record.get("parsed_time_report") is not None
    ]
    gnu_time_page_summary = summarize_metrics(
        gnu_time_page_samples,
        {
            "major_faults": "count",
            "minor_faults": "count",
            "file_system_inputs": "count",
            "file_system_outputs": "count",
            "voluntary_context_switches": "count",
            "involuntary_context_switches": "count",
        },
    )
    page_faults_dimension = {
        "status": "measured",
        "instrument": (
            "wait4 rusage fields ru_minflt, ru_majflt, ru_inblock, ru_oublock, "
            "ru_nvcsw, ru_nivcsw; /usr/bin/time -v fields Major and Minor "
            "page faults, File system inputs and outputs, Voluntary and "
            "Involuntary context switches."
        ),
        "wait4_samples": wait4_page_samples,
        "wait4_summary": wait4_page_summary,
        "gnu_time_samples": gnu_time_page_samples,
        "gnu_time_summary": gnu_time_page_summary,
        "limits": [
            "wait4 rusage includes resource usage of waited descendants when the tool reaped benchmark children.",
            "ru_inblock and ru_oublock block counts are filesystem I/O accounting units, not bytes.",
            "/usr/bin/time File system inputs and outputs are filesystem I/O accounting units, not bytes.",
            "Context switch counts include tool, children, and kernel accounting as reported by the respective rusage record.",
        ],
        "delta_vs_reference": None,
    }

    if paired_cpu_samples and not perf_unavailable:
        instr_summary = summarize_metrics(
            paired_cpu_samples,
            {
                "parent_task_clock_seconds": "seconds",
                "parent_cycles": "count",
                "parent_instructions": "count",
            },
        )
        instructions_dimension = {
            "status": "measured",
            "instrument": (
                "perf stat -j --no-inherit -e task-clock:u,cycles:u,"
                "instructions:u parent user-space counters."
            ),
            "samples": [
                {
                    "sample_index": sample.get("sample_index"),
                    "parent_task_clock_seconds": sample.get(
                        "parent_task_clock_seconds"
                    ),
                    "parent_cycles": sample.get("parent_cycles"),
                    "parent_instructions": sample.get(
                        "parent_instructions"
                    ),
                    "perf_exit_code": sample.get("perf_exit_code"),
                }
                for sample in paired_cpu_samples
            ],
            "summary": instr_summary,
            "limits": [
                "Counters are parent user-space only; --no-inherit excludes waited descendants and :u excludes kernel time.",
                "Instructions and cycles are hardware-counter counts from perf stat JSON without call graphs.",
                "perf task-clock is quantized by the perf output resolution (0.001 ms in msec JSON).",
                "The host is shared and no CPU affinity, frequency, or cache state is controlled.",
            ],
            "delta_vs_reference": None,
        }
    else:
        first_error = next(
            (
                record.get("instrument_error") or record.get("reason")
                for record in perf_records
                if record.get("status") != "measured"
                or record.get("parse_failure") is not None
            ),
            "perf counters unavailable",
        )
        first_reason = next(
            (
                record.get("reason")
                for record in perf_records
                if record.get("reason")
            ),
            "perf counters unavailable for this tool and workload",
        )
        instructions_dimension = {
            "status": "unavailable",
            "instrument": (
                "perf stat -j --no-inherit -e task-clock:u,cycles:u,"
                "instructions:u"
            ),
            "samples": [],
            "unavailable": {
                "reason": first_reason,
                "instrument_error": first_error,
                "sample_count": len(perf_records),
                "unavailable_sample_count": len(perf_unavailable),
            },
            "limits": [
                "Counters are parent user-space only when available.",
            ],
            "delta_vs_reference": None,
        }

    return {
        "tool": label,
        "loadavg_before": load_before,
        "loadavg_after": load_after,
        "sample_count": len(external),
        "binary_metadata": binary_metadata,
        "wall_time_and_total_cpu": wall_time_dimension,
        "parent_vs_child_cpu": parent_vs_child_dimension,
        "tool_only_peak_rss": tool_only_peak_rss_dimension,
        "syscall_counts": syscall_counts_dimension,
        "descriptor_high_water": descriptor_dimension,
        "child_process_count": child_process_dimension,
        "page_faults_disk_io_context_switches": page_faults_dimension,
        "instructions_and_hardware_counters": instructions_dimension,
    }


def fill_workload_deltas(candidate: dict, reference: dict) -> None:
    def set_delta(dimension: str, delta: dict) -> None:
        candidate[dimension]["delta_vs_reference"] = delta
        reference[dimension]["delta_vs_reference"] = delta

    set_delta(
        "wall_time_and_total_cpu",
        summary_deltas(
            candidate["wall_time_and_total_cpu"]["summary"],
            reference["wall_time_and_total_cpu"]["summary"],
            (
                "wall_seconds",
                "wall_ns",
                "user_seconds",
                "system_seconds",
                "cpu_total_seconds",
            ),
        ),
    )

    cand_parent = candidate["parent_vs_child_cpu"]
    ref_parent = reference["parent_vs_child_cpu"]
    if (
        cand_parent.get("status") == "measured"
        and ref_parent.get("status") == "measured"
    ):
        set_delta(
            "parent_vs_child_cpu",
            summary_deltas(
                cand_parent["summary"],
                ref_parent["summary"],
                (
                    "external_total_cpu_seconds",
                    "parent_task_clock_seconds",
                    "parent_cycles",
                    "parent_instructions",
                    "derived_child_cpu_seconds",
                ),
            ),
        )
    else:
        set_delta(
            "parent_vs_child_cpu",
            {
                "sign_convention": (
                    "candidate minus reference; positive means the candidate "
                    "value is larger than the reference value"
                ),
                "metrics": {},
                "unavailable_reason": "parent perf counters unavailable for at least one tool",
            },
        )

    set_delta(
        "tool_only_peak_rss",
        {
            "sign_convention": (
                "candidate minus reference; positive means the candidate value "
                "is larger than the reference value"
            ),
            "metrics": {
                "gnu_time_max_rss_bytes": {
                    "unit": "bytes",
                    "candidate_mean": candidate["tool_only_peak_rss"][
                        "gnu_time_summary"
                    ]["max_rss_bytes"]["mean"],
                    "reference_mean": reference["tool_only_peak_rss"][
                        "gnu_time_summary"
                    ]["max_rss_bytes"]["mean"],
                    "mean_delta": (
                        candidate["tool_only_peak_rss"]["gnu_time_summary"][
                            "max_rss_bytes"
                        ]["mean"]
                        - reference["tool_only_peak_rss"][
                            "gnu_time_summary"
                        ]["max_rss_bytes"]["mean"]
                        if candidate["tool_only_peak_rss"][
                            "gnu_time_summary"
                        ]["max_rss_bytes"]["mean"]
                        is not None
                        and reference["tool_only_peak_rss"][
                            "gnu_time_summary"
                        ]["max_rss_bytes"]["mean"]
                        is not None
                        else None
                    ),
                },
                "wait4_inherited_parent_rss_floor_bytes": {
                    "unit": "bytes",
                    "candidate_mean": candidate["tool_only_peak_rss"][
                        "wait4_inherited_parent_rss_floor"
                    ]["summary"]["peak_rss_bytes"]["mean"],
                    "reference_mean": reference["tool_only_peak_rss"][
                        "wait4_inherited_parent_rss_floor"
                    ]["summary"]["peak_rss_bytes"]["mean"],
                    "mean_delta": (
                        candidate["tool_only_peak_rss"][
                            "wait4_inherited_parent_rss_floor"
                        ]["summary"]["peak_rss_bytes"]["mean"]
                        - reference["tool_only_peak_rss"][
                            "wait4_inherited_parent_rss_floor"
                        ]["summary"]["peak_rss_bytes"]["mean"]
                        if candidate["tool_only_peak_rss"][
                            "wait4_inherited_parent_rss_floor"
                        ]["summary"]["peak_rss_bytes"]["mean"]
                        is not None
                        and reference["tool_only_peak_rss"][
                            "wait4_inherited_parent_rss_floor"
                        ]["summary"]["peak_rss_bytes"]["mean"]
                        is not None
                        else None
                    ),
                },
            },
        },
    )

    cand_syscalls = candidate["syscall_counts"]["summary"][
        "syscall_counts_trace_1"
    ] or {}
    ref_syscalls = reference["syscall_counts"]["summary"][
        "syscall_counts_trace_1"
    ] or {}
    names = sorted(set(cand_syscalls) | set(ref_syscalls))
    per_syscall = {
        name: {
            "candidate_count": cand_syscalls.get(name, 0),
            "reference_count": ref_syscalls.get(name, 0),
            "delta": cand_syscalls.get(name, 0) - ref_syscalls.get(name, 0),
        }
        for name in names
    }
    set_delta(
        "syscall_counts",
        {
            "sign_convention": (
                "candidate minus reference; positive means the candidate count "
                "is larger than the reference count"
            ),
            "total_parent_syscalls_delta": (
                candidate["syscall_counts"]["summary"][
                    "parent_syscall_total_trace_1"
                ]
                - reference["syscall_counts"]["summary"][
                    "parent_syscall_total_trace_1"
                ]
                if candidate["syscall_counts"]["summary"][
                    "parent_syscall_total_trace_1"
                ]
                is not None
                and reference["syscall_counts"]["summary"][
                    "parent_syscall_total_trace_1"
                ]
                is not None
                else None
            ),
            "per_syscall": per_syscall,
            "trace_basis": "trace 1 counts",
        },
    )

    cand_desc = candidate["descriptor_high_water"]["summary"][
        "descriptor_trace_1"
    ] or {}
    ref_desc = reference["descriptor_high_water"]["summary"][
        "descriptor_trace_1"
    ] or {}
    desc_fields = (
        "max_fd_number",
        "max_known_active_descriptors",
        "opened_descriptor_count",
        "closed_descriptor_count",
    )
    set_delta(
        "descriptor_high_water",
        {
            "sign_convention": (
                "candidate minus reference; positive means the candidate value "
                "is larger than the reference value"
            ),
            "metrics": {
                field: {
                    "candidate": cand_desc.get(field),
                    "reference": ref_desc.get(field),
                    "delta": (
                        cand_desc.get(field) - ref_desc.get(field)
                        if cand_desc.get(field) is not None
                        and ref_desc.get(field) is not None
                        else None
                    ),
                }
                for field in desc_fields
            },
        },
    )

    cand_child = candidate["child_process_count"]["summary"][
        "child_process_trace_1"
    ] or {}
    ref_child = reference["child_process_count"]["summary"][
        "child_process_trace_1"
    ] or {}
    cand_child_counts = cand_child.get("counts_by_syscall") or {}
    ref_child_counts = ref_child.get("counts_by_syscall") or {}
    set_delta(
        "child_process_count",
        {
            "sign_convention": (
                "candidate minus reference; positive means the candidate count "
                "is larger than the reference count"
            ),
            "total_successful_delta": (
                cand_child.get("total_successful", 0)
                - ref_child.get("total_successful", 0)
            ),
            "per_syscall": {
                name: {
                    "candidate_count": cand_child_counts.get(name, 0),
                    "reference_count": ref_child_counts.get(name, 0),
                    "delta": cand_child_counts.get(name, 0)
                    - ref_child_counts.get(name, 0),
                }
                for name in sorted(
                    set(cand_child_counts) | set(ref_child_counts)
                )
            },
            "trace_basis": "trace 1 counts",
        },
    )

    set_delta(
        "page_faults_disk_io_context_switches",
        {
            "sign_convention": (
                "candidate minus reference; positive means the candidate value "
                "is larger than the reference value"
            ),
            "wait4": summary_deltas(
                candidate["page_faults_disk_io_context_switches"][
                    "wait4_summary"
                ],
                reference["page_faults_disk_io_context_switches"][
                    "wait4_summary"
                ],
                (
                    "ru_minflt",
                    "ru_majflt",
                    "ru_inblock",
                    "ru_oublock",
                    "ru_nvcsw",
                    "ru_nivcsw",
                ),
            ),
            "gnu_time": summary_deltas(
                candidate["page_faults_disk_io_context_switches"][
                    "gnu_time_summary"
                ],
                reference["page_faults_disk_io_context_switches"][
                    "gnu_time_summary"
                ],
                (
                    "major_faults",
                    "minor_faults",
                    "file_system_inputs",
                    "file_system_outputs",
                    "voluntary_context_switches",
                    "involuntary_context_switches",
                ),
            ),
        },
    )

    cand_instr = candidate["instructions_and_hardware_counters"]
    ref_instr = reference["instructions_and_hardware_counters"]
    if (
        cand_instr.get("status") == "measured"
        and ref_instr.get("status") == "measured"
    ):
        set_delta(
            "instructions_and_hardware_counters",
            summary_deltas(
                cand_instr["summary"],
                ref_instr["summary"],
                (
                    "parent_task_clock_seconds",
                    "parent_cycles",
                    "parent_instructions",
                ),
            ),
        )
    else:
        set_delta(
            "instructions_and_hardware_counters",
            {
                "sign_convention": (
                    "candidate minus reference; positive means the candidate "
                    "value is larger than the reference value"
                ),
                "metrics": {},
                "unavailable_reason": "parent perf counters unavailable for at least one tool",
            },
        )


def instrument_limits_section(
    args: argparse.Namespace,
    gnu_time: dict | None,
    valgrind: dict | None,
    perf: dict | None,
) -> dict:
    return {
        "external_wait4": {
            "instrument": (
                "time.monotonic_ns() before os.posix_spawn and after wait4; "
                "wait4 rusage fields."
            ),
            "limits": [
                "Wall time includes spawn and wait overhead and tool startup; differences near that overhead cannot be resolved.",
                "wait4 rusage includes reaped descendants, so unseparated total CPU cannot attribute tool CPU.",
                "Page faults, block I/O counts, and context switches from wait4 include waited descendants where the tool reaped benchmark children.",
                "Block counts ru_inblock and ru_oublock are filesystem I/O accounting units, not bytes.",
            ],
        },
        "perf_parent_counters": {
            "instrument": (
                "perf stat -j --no-inherit -e task-clock:u,cycles:u,"
                "instructions:u"
            ),
            "path": perf.get("path") if perf else None,
            "availability": (
                "perf binary present on PATH; counters may still be denied at run time"
                if perf
                else "perf binary missing from PATH"
            ),
            "limits": [
                "Counters cover the parent tool process in user space only; --no-inherit excludes descendants and :u excludes kernel time.",
                "Parent instructions and cycles are hardware-counter counts without call graphs or cache event breakdown.",
                "task-clock is quantized by perf output resolution (0.001 ms in msec JSON).",
                "When perf counters are denied at run time, the affected dimensions record unavailable with the perf invocation error and reason instead of substituting a different instrument.",
                "Derived child CPU is external wait4 total CPU minus parent task-clock across two separate invocations; it is unclamped and includes accounting mismatch and timer granularity.",
            ],
        },
        "gnu_time_peak_rss": {
            "instrument": f"{GNU_TIME_PATH} -o <temp-report> -v <tool> <argv>",
            "path": gnu_time.get("path") if gnu_time else None,
            "parent_floor_runs": GNU_TIME_FLOOR_RUNS,
            "limits": [
                "The /usr/bin/time parent sets an inherited-parent RSS floor; tool-process peak RSS near that floor is not resolvable.",
                "GNU time tool-process peak RSS is not a measurement of descendant peak RSS.",
                "The wait4 ru_maxrss of the spawned tool includes pages inherited from the Python measurement process before exec; near that floor the value is not tool-specific.",
                "Page faults, file system input/output accounting units, and context switches from GNU time are accounting counts, not bytes or timing.",
            ],
        },
        "valgrind_lackey_syscalls": {
            "instrument": (
                "valgrind --tool=lackey --trace-syscalls=yes "
                "--trace-children=no --log-file=<temp-log>"
            ),
            "path": valgrind.get("path") if valgrind else None,
            "traces_per_tool_workload": VALGRIND_TRACES_PER_TOOL,
            "limits": [
                "Syscall counts come from valgrind's syscall translation, not from kernel tracepoints or strace.",
                "Counts exclude traced children after exec and exclude pre-exec child syscalls in the cloned child pid; only the parent pid is counted.",
                "Counts depend on PATH, environment, glibc, kernel, and workload.",
                "Syscall counts and descriptor high-water mark are static footprint instruments unrelated to timing.",
                "Descriptors 0-2 are inherited and reported separately; valgrind-internal descriptors are not in the guest trace.",
                "pipe, pipe2, and socketpair descriptor numbers are returned through memory and are counted as unresolved descriptors rather than assigned guessed values.",
                "Child process count is successful parent-pid clone, clone3, fork, and vfork calls and excludes children spawned by children.",
            ],
        },
        "shared_host": {
            "limits": [
                "The host is shared; load average before and after the run and per workload is recorded.",
                "No CPU governor, frequency, perf_event_paranoid, affinity, or cache state is changed.",
                "drop_caches is not used because it requires privilege and would change system state.",
            ],
        },
        "scope": {
            "limits": [
                "Linux x86_64 only; no macOS or Windows result is claimed.",
                "The artifact records measurements for the recorded binaries, workloads, host, and conditions and makes no superiority claim.",
                "The sleep calibration ties the nominal 0.05 s sleep to a measured true wall value; it is not a timer-resolution measurement.",
            ],
        },
        "sampling": {
            "samples_per_workload_per_tool": args.samples,
            "warmup_invocations_per_workload_per_tool": args.warmup_invocations,
            "valgrind_traces_per_workload_per_tool": VALGRIND_TRACES_PER_TOOL,
            "calibration_warmup_runs": CALIBRATION_WARMUP,
            "calibration_samples": CALIBRATION_SAMPLES,
            "timeout_seconds": args.timeout_seconds,
            "workload_timeout_seconds": args.workload_timeout_seconds,
            "max_total_seconds": args.max_total_seconds,
            "interleaving_policy": (
                "Alternating by sample index and trace index: candidate-first "
                "on even indexes and reference-first on odd indexes."
            ),
        },
    }


def check_artifact_structure(artifact: dict) -> list[str]:
    errors: list[str] = []
    for key in (
        "harness",
        "host",
        "provenance",
        "workloads",
        "calibration",
        "instrument_limits",
    ):
        if not isinstance(artifact.get(key), dict) and not isinstance(
            artifact.get(key), list
        ):
            errors.append(f"top-level {key} object is missing or wrong type")
    if not isinstance(artifact.get("harness"), dict):
        errors.append("harness is not an object")
    if not isinstance(artifact.get("host"), dict):
        errors.append("host is not an object")
    if not isinstance(artifact.get("provenance"), dict):
        errors.append("provenance is not an object")
    if not isinstance(artifact.get("workloads"), list):
        errors.append("workloads is not a list")
    if not isinstance(artifact.get("calibration"), dict):
        errors.append("calibration is not an object")
    if not isinstance(artifact.get("instrument_limits"), dict):
        errors.append("instrument_limits is not an object")
    workloads = artifact.get("workloads")
    if not isinstance(workloads, list):
        return errors
    by_id = {block.get("id"): block for block in workloads if isinstance(block, dict)}
    expected_ids = [workload["id"] for workload in WORKLOADS]
    for workload_id in expected_ids:
        if workload_id not in by_id:
            errors.append(f"workload {workload_id} is missing")
    for workload_id, block in by_id.items():
        for label in ("candidate", "reference"):
            tool_block = block.get(label)
            if not isinstance(tool_block, dict):
                errors.append(f"{workload_id}.{label} block is missing")
                continue
            for dimension in REQUIRED_DIMENSIONS:
                if dimension not in tool_block:
                    errors.append(
                        f"{workload_id}.{label}.{dimension} is missing"
                    )
                    continue
                dim_record = tool_block[dimension]
                if not isinstance(dim_record, dict):
                    errors.append(
                        f"{workload_id}.{label}.{dimension} is not an object"
                    )
                    continue
                if dim_record.get("status") == "unavailable":
                    unavailable = dim_record.get("unavailable")
                    if not isinstance(unavailable, dict) or not unavailable.get(
                        "reason"
                    ):
                        errors.append(
                            f"{workload_id}.{label}.{dimension} is unavailable "
                            "without an explicit reason"
                        )
                elif dim_record.get("status") != "measured":
                    errors.append(
                        f"{workload_id}.{label}.{dimension} has status "
                        f"{dim_record.get('status')!r}, expected measured or unavailable"
                    )
                if dimension == "syscall_counts":
                    traces = dim_record.get("traces")
                    determinism = dim_record.get("determinism")
                    if not isinstance(traces, list) or len(traces) < VALGRIND_TRACES_PER_TOOL:
                        errors.append(
                            f"{workload_id}.{label}.syscall_counts has fewer "
                            f"than {VALGRIND_TRACES_PER_TOOL} traces"
                        )
                    if not isinstance(determinism, dict) or not determinism.get(
                        "comparison_available"
                    ):
                        errors.append(
                            f"{workload_id}.{label}.syscall_counts lacks the "
                            "repeat determinism comparison"
                        )
    provenance = artifact.get("provenance")
    if isinstance(provenance, dict):
        if not provenance.get("all_checks_passed"):
            errors.append("provenance checks did not all pass")
    calibration = artifact.get("calibration")
    if isinstance(calibration, dict):
        sleep_cal = calibration.get("sleep_0.05") or calibration.get(
            "sleep_050"
        )
        if sleep_cal is None:
            sleep_cal = calibration.get("sleep")
        if not isinstance(sleep_cal, dict):
            errors.append("calibration lacks the sleep 0.05 measurement")
        else:
            true_value = sleep_cal.get("true_value")
            if not isinstance(true_value, dict) or not isinstance(
                true_value.get("wall_seconds"), dict
            ):
                errors.append(
                    "calibration sleep measurement lacks true_value wall_seconds"
                )
    return errors


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Record a precision and host-imprint scoreboard on Linux x86_64 "
            "for the hyperfart candidate and a pinned hyperfine 2.0.0 "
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
        default="/tmp/hf-ref-impl/target/release/hyperfine",
        help=(
            "Reference binary path (default: "
            "/tmp/hf-ref-impl/target/release/hyperfine)."
        ),
    )
    parser.add_argument(
        "--output",
        default="bench/scoreboard-linux-x86_64.json",
        help=(
            "Evidence JSON output path (default: "
            "bench/scoreboard-linux-x86_64.json)."
        ),
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=10,
        help="Measurement samples per workload and tool (default: 10).",
    )
    parser.add_argument(
        "--warmup-invocations",
        type=int,
        default=WARMUP_INVOCATIONS,
        help=(
            "Discarded external warmup invocations per workload and tool "
            f"(default: {WARMUP_INVOCATIONS})."
        ),
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=30.0,
        help="Per-invocation timeout in seconds (default: 30).",
    )
    parser.add_argument(
        "--workload-timeout-seconds",
        type=float,
        default=180.0,
        help="Per-workload time budget in seconds (default: 180).",
    )
    parser.add_argument(
        "--max-total-seconds",
        type=float,
        default=900.0,
        help="Whole-run time budget in seconds (default: 900).",
    )
    parser.add_argument(
        "--temp-dir",
        default=None,
        help=(
            "Parent directory for the script-owned temporary directory; "
            "default is the system temp directory."
        ),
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
        "--expected-candidate-version",
        default=CANDIDATE_VERSION,
        help="Expected candidate version first line.",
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
    if args.samples < 1:
        parser.error("--samples must be at least 1")
    if args.warmup_invocations < 0:
        parser.error("--warmup-invocations must be non-negative")
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive")
    if args.workload_timeout_seconds <= 0:
        parser.error("--workload-timeout-seconds must be positive")
    if args.max_total_seconds <= 0:
        parser.error("--max-total-seconds must be positive")
    repo_root = Path(__file__).resolve().parent.parent
    temp_parent = Path(args.temp_dir or tempfile.gettempdir()).resolve()
    try:
        temp_parent.relative_to(repo_root)
    except ValueError:
        pass
    else:
        parser.error("--temp-dir must be outside the repository")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if platform.system() != "Linux" or platform.machine() not in (
        "x86_64",
        "amd64",
    ):
        sys.stderr.write(
            "scoreboard: this script requires Linux x86_64; observed "
            f"{platform.system()} {platform.machine()}\n"
        )
        return 2

    start_monotonic = time.monotonic()
    start_utc = utc_now()
    deadline = start_monotonic + args.max_total_seconds
    failures: list[dict] = []
    abort_state = {"abort": False, "reason": None}
    original_environment = dict(os.environ)
    effective_environment = build_effective_environment(original_environment)
    locale_record = collect_locale_record(
        original_environment, effective_environment
    )
    host = collect_host()
    toolchain = collect_toolchain()
    perf_support = locate_perf()
    gnu_time_support = None
    valgrind_support = None

    candidate_path = Path(args.candidate)
    reference_path = Path(args.reference)
    temp_parent = Path(args.temp_dir or tempfile.gettempdir()).resolve()
    tmpdir = Path(
        tempfile.mkdtemp(prefix="hyperfart-scoreboard-", dir=str(temp_parent))
    )

    artifact = {
        "schema": 1,
        "kind": "hyperfart-linux-x86_64-precision-scoreboard",
        "harness": None,
        "host": host,
        "provenance": {
            "candidate": {},
            "reference": {},
            "checks": [],
            "all_checks_passed": False,
        },
        "workloads": [],
        "calibration": {},
        "instrument_limits": {},
        "failures": failures,
        "aborted": False,
        "abort_reason": None,
        "temporary_directory": None,
        "temporary_directory_removed": None,
        "exit_status": None,
    }

    try:
        artifact["temporary_directory"] = str(tmpdir)
        preflight_results = []
        preflight_records = []
        binaries = {}
        provenance = artifact["provenance"]

        for label, path in (
            ("candidate", candidate_path),
            ("reference", reference_path),
        ):
            if not path.is_file() or not os.access(path, os.X_OK):
                detail = f"{label} binary not found or not executable: {path}"
                record_failure(
                    failures, "preflight", label, None, None, detail
                )

        for label, path in (
            ("candidate", candidate_path),
            ("reference", reference_path),
        ):
            if path.is_file() and os.access(path, os.X_OK):
                binaries[label] = describe_binary(path)

        try:
            gnu_time_support = check_gnu_time()
        except RuntimeError as exc:
            record_failure(
                failures, "tool_check", "time", None, None, str(exc)
            )
        try:
            valgrind_support = check_valgrind()
        except RuntimeError as exc:
            record_failure(
                failures, "tool_check", "valgrind", None, None, str(exc)
            )

        if "candidate" in binaries:
            candidate_prov = collect_candidate_provenance(
                args, binaries["candidate"]
            )
            provenance["candidate"] = {
                "metadata": binaries["candidate"],
                "provenance": candidate_prov,
            }
        else:
            candidate_prov = {}
        if "reference" in binaries:
            reference_prov = collect_reference_provenance(
                args, binaries["reference"]
            )
            provenance["reference"] = {
                "metadata": binaries["reference"],
                "provenance": reference_prov,
            }
        else:
            reference_prov = {}

        if candidate_prov and reference_prov:
            checks = provenance_checks(
                candidate_prov,
                reference_prov,
                binaries["candidate"],
                binaries["reference"],
            )
            provenance["checks"] = checks
            provenance["all_checks_passed"] = all(
                check["passed"] for check in checks
            )
            for check in checks:
                if not check["passed"]:
                    record_failure(
                        failures,
                        "provenance",
                        check["name"],
                        None,
                        None,
                        f"{check['name']} expected {check['expected']!r}, "
                        f"observed {check['observed']!r}",
                    )
        else:
            provenance["all_checks_passed"] = False

        tools = {
            label: Path(metadata["resolved_path"])
            for label, metadata in binaries.items()
        }
        provenance_by_label = {
            "candidate": {"provenance": provenance.get("candidate", {}).get("provenance", {})},
            "reference": {"provenance": provenance.get("reference", {}).get("provenance", {})},
        }
        provenance_for_builder = {
            "checks": provenance.get("checks", [])
        }

        preflight_ok = (
            not failures
            and provenance.get("all_checks_passed") is True
            and gnu_time_support is not None
            and valgrind_support is not None
            and all(
                label in tools
                for label in ("candidate", "reference")
            )
        )

        gnu_time_floor = None
        calibration = None
        if preflight_ok:
            preflight_records = run_preflight(
                tools,
                tmpdir,
                effective_environment,
                args,
                deadline,
                failures,
            )
            preflight_ok = not failures
            if not preflight_ok:
                preflight_results = preflight_records

        if preflight_ok:
            gnu_time_floor = measure_gnu_time_floor(
                tmpdir,
                effective_environment,
                args,
                deadline,
                failures,
            )
            if failures:
                preflight_ok = False
        if preflight_ok:
            calibration = measure_sleep_calibration(
                tmpdir,
                effective_environment,
                args,
                deadline,
                failures,
            )
            if failures:
                preflight_ok = False

        if preflight_ok:
            for workload in WORKLOADS:
                if abort_state["abort"]:
                    break
                if time.monotonic() > deadline:
                    detail = (
                        f"whole-run budget {args.max_total_seconds} seconds "
                        "exceeded before workload"
                    )
                    record_failure(
                        failures,
                        f"{workload['id']}.total_timeout",
                        None,
                        workload["id"],
                        None,
                        detail,
                    )
                    abort_state["abort"] = True
                    abort_state["reason"] = detail
                    break
                workload_block = run_workload(
                    workload,
                    tools,
                    binaries,
                    {
                        "checks": provenance.get("checks", []),
                        "candidate": provenance_by_label["candidate"],
                        "reference": provenance_by_label["reference"],
                    },
                    perf_support.get("resolved_path") if perf_support else None,
                    valgrind_support["path"],
                    tmpdir,
                    effective_environment,
                    args,
                    deadline,
                    failures,
                    abort_state,
                )
                artifact["workloads"].append(workload_block)
        else:
            abort_state["abort"] = True
            if abort_state["reason"] is None:
                abort_state["reason"] = (
                    "preflight, provenance, or tool checks failed"
                )

        artifact["aborted"] = abort_state["abort"]
        artifact["abort_reason"] = abort_state["reason"]
        if calibration is None:
            calibration = {
                "status": "unavailable",
                "reason": "sleep calibration did not run because preflight or provenance checks failed",
                "unavailable": {
                    "reason": "sleep calibration did not run because preflight or provenance checks failed",
                    "instrument_error": "script stopped before calibration",
                },
                "applies_to": ["direct_sleep005_r10", "shell_sleep005_r10"],
            }
        if gnu_time_floor is None:
            gnu_time_floor = {
                "status": "unavailable",
                "reason": "GNU time parent floor did not run because preflight or provenance checks failed",
                "unavailable": {
                    "reason": "GNU time parent floor did not run because preflight or provenance checks failed",
                    "instrument_error": "script stopped before GNU time floor",
                },
            }
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    temporary_directory_removed = not tmpdir.exists()
    artifact["temporary_directory_removed"] = temporary_directory_removed
    host["loadavg_after_run"] = read_loadavg()
    host["toolchain"] = toolchain
    host["locale"] = locale_record
    host["command_lines"] = {
        "script_argv": [sys.executable, *sys.argv],
        "script_string": shlex.join([sys.executable, *sys.argv]),
        "perf_stat_template": [
            perf_support["path"] if perf_support else "perf",
            "stat",
            "-j",
            "--no-inherit",
            "-e",
            PERF_EVENT_SPEC,
            "<tool path>",
            "<workload argv>",
        ],
        "gnu_time_floor_template": [
            GNU_TIME_PATH,
            "-o",
            "<temp-report>",
            "-v",
            "/bin/true",
        ],
        "valgrind_lackey_template": [
            valgrind_support["path"] if valgrind_support else "valgrind",
            "--tool=lackey",
            "--trace-syscalls=yes",
            "--trace-children=no",
            "--log-file=<temp-log>",
            "<tool path>",
            "<workload argv>",
        ],
        "sleep_calibration_template": [
            shutil.which("sleep") or "/usr/bin/sleep",
            CALIBRATION_SLEEP,
        ],
    }
    host["perf_support"] = perf_support
    host["valgrind_support"] = valgrind_support
    host["gnu_time_support"] = gnu_time_support
    artifact["host"] = host
    artifact["calibration"] = {
        "sleep_0.05": calibration,
    }
    artifact["instrument_limits"] = instrument_limits_section(
        args, gnu_time_support, valgrind_support, perf_support
    )
    artifact["instrument_limits"]["gnu_time_parent_floor"] = gnu_time_floor
    artifact["harness"] = {
        "script": "bench/scoreboard-linux-x86_64.py",
        "argv": [sys.executable, *sys.argv],
        "argv_string": shlex.join([sys.executable, *sys.argv]),
        "start_utc": start_utc,
        "end_utc": utc_now(),
        "duration_seconds": time.monotonic() - start_monotonic,
        "parameters": {
            "candidate": args.candidate,
            "reference": args.reference,
            "output": args.output,
            "samples": args.samples,
            "warmup_invocations": args.warmup_invocations,
            "timeout_seconds": args.timeout_seconds,
            "workload_timeout_seconds": args.workload_timeout_seconds,
            "max_total_seconds": args.max_total_seconds,
            "temp_dir": str(temp_parent),
            "expected_candidate_sha256": args.expected_candidate_sha256,
            "expected_candidate_size": args.expected_candidate_size,
            "expected_candidate_version": args.expected_candidate_version,
            "expected_reference_sha256": args.expected_reference_sha256,
            "expected_reference_size": args.expected_reference_size,
            "reference_pin": args.reference_pin,
            "reference_build_command": args.reference_build_command,
            "reference_toolchain": args.reference_toolchain,
        },
        "sampling": {
            "samples_per_workload_per_tool": args.samples,
            "warmup_invocations_per_workload_per_tool": args.warmup_invocations,
            "valgrind_traces_per_workload_per_tool": VALGRIND_TRACES_PER_TOOL,
            "calibration_warmup_runs": CALIBRATION_WARMUP,
            "calibration_samples": CALIBRATION_SAMPLES,
            "interleaving_policy": (
                "Alternating by sample index and trace index: candidate-first "
                "on even indexes and reference-first on odd indexes."
            ),
            "timeout_seconds": args.timeout_seconds,
            "workload_timeout_seconds": args.workload_timeout_seconds,
            "max_total_seconds": args.max_total_seconds,
        },
        "locale": locale_record,
        "preflight": {
            "results": preflight_records,
            "all_exit_zero": (
                bool(preflight_records)
                and all(
                    result.get("exit_code") == 0
                    and not result.get("timed_out")
                    for result in preflight_records
                )
            ),
        },
        "gnu_time_parent_floor": gnu_time_floor,
        "temporary_directory": str(tmpdir),
        "temporary_directory_parent": str(temp_parent),
        "temporary_directory_removed": temporary_directory_removed,
        "measurement_passes_separate_from_assertions": (
            "The script asserts provenance, structural completeness, and "
            "successful exit codes; it asserts no performance threshold."
        ),
    }

    structure_errors = check_artifact_structure(artifact)
    for error in structure_errors:
        record_failure(
            failures, "structure", None, None, None, error
        )
    artifact["failures"] = failures
    artifact["exit_status"] = 1 if failures else 0

    output_path = Path(args.output)
    if output_path.parent and str(output_path.parent):
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(artifact, indent=2) + "\n", encoding="utf-8"
    )
    if failures:
        sys.stderr.write(
            f"scoreboard: {len(failures)} failure(s); evidence written to "
            f"{output_path}\n"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
