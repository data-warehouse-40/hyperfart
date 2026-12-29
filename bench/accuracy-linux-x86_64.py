#!/usr/bin/env python3
"""Measure candidate and reference accuracy against known true values.

The script runs four manual accuracy cases on Linux x86_64 through the
hyperfart candidate and a pinned hyperfine 2.0.0 reference binary:

1.  A ``ref_timer`` calibration that compiles ``bench/ref_timer.c`` unchanged
    into a script-owned temporary directory and records waitpid/wait4 timing
    of ``/bin/true`` and a direct ``sleep 0.05`` child.
2.  Sleeps at nominal 0.01, 0.05, and 0.25 seconds with two labelled true
    values: an external CLOCK_MONOTONIC bracket around posix_spawnp plus
    wait4, and a helper child's self-measured CLOCK_MONOTONIC span around
    clock_nanosleep.  Direct mode repeats each tool invocation three times,
    and shell mode is measured for sleep 0.05.
3.  A CPU-burn helper child that runs until its own
    CLOCK_PROCESS_CPUTIME_ID reaches a target and records getrusage
    ru_utime and ru_stime, compared with the tool-reported child CPU.
4.  A known-allocation helper child that allocates and faults in every page
    at 8 MiB and 32 MiB, with an alloc 0 baseline, compared with tool-reported
    peak resident memory and with a GNU time and wrapper wait4 cross-check.

The script uses only the Python 3 standard library and recorded system
tools.  Helpers compile with gcc into a temporary directory that is removed
before exit.  The script asserts provenance, structural completeness,
successful exit codes, and the time bound, and asserts no accuracy threshold.

Usage:
  python3 bench/accuracy-linux-x86_64.py \
    --output bench/accuracy-linux-x86_64.json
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
SCOREBOARD_ARTIFACT = "bench/scoreboard-linux-x86_64.json"
SCOREBOARD_SHA256 = "3bdaf18d083e1c44584b8888d2821e54fb2b05a4e2bc06d84d12a67304519800"
GNU_TIME_PATH = "/usr/bin/time"
METRICS_LIST = (
    "time_wall_clock,time_cpu,time_user,time_system,memory_peak_resident"
)
SLEEP_DURATIONS = ("0.01", "0.05", "0.25")
SHELL_SLEEP_DURATION = "0.05"
BURN_SECONDS = "0.2"
BURN_INVOCATIONS = 3
ALLOC_SIZES = (
    ("alloc_0", 0),
    ("alloc_8MiB", 8 * 1024 * 1024),
    ("alloc_32MiB", 32 * 1024 * 1024),
)
ALLOC_INVOCATIONS = 3
ALLOC_CROSS_RUNS = 5
SIGKILL = signal.SIGKILL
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


def run_command(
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


def version_record(argv: list[str]) -> dict:
    result = run_command(argv, timeout=15.0)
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
    version = version_record([str(resolved), "--version"])
    file_result = run_command(["file", str(resolved)], timeout=15.0)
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


def read_text_file(path: str) -> dict | None:
    try:
        raw = Path(path).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return {"path": path, "raw": raw}


def collect_host() -> dict:
    uname_result = run_command(["uname", "-srmo"], timeout=15.0)
    return {
        "captured_utc": utc_now(),
        "uname_srmo": (uname_result.get("stdout", "").strip() or None),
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
        "memory_state": read_memory_state(),
        "perf_event_paranoid": read_perf_event_paranoid(),
        "measurement_process_memory": read_self_status_memory(),
        "path_environment": os.environ.get("PATH"),
        "resolved_tool_paths": {
            "gcc": shutil.which("gcc"),
            "python3": shutil.which("python3"),
            "true": shutil.which("true"),
            "sleep": shutil.which("sleep"),
            "sh": shutil.which("sh"),
            "time": shutil.which("time"),
            "file": shutil.which("file"),
            "git": shutil.which("git"),
        },
        "transparent_hugepage": {
            "enabled": read_text_file(
                "/sys/kernel/mm/transparent_hugepage/enabled"
            ),
            "defrag": read_text_file(
                "/sys/kernel/mm/transparent_hugepage/defrag"
            ),
        },
        "loadavg_before_run": read_loadavg(),
        "loadavg_after_run": None,
        "command_lines": [],
    }


def collect_toolchain() -> dict:
    commands = {
        "gfortran": ["gfortran", "--version"],
        "gcc": ["gcc", "--version"],
        "make": ["make", "--version"],
        "file": ["file", "--version"],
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
        "clock_ticks_per_second": os.sysconf("SC_CLK_TCK")
        if hasattr(os, "sysconf")
        else None,
    }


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


def collect_locale_record(
    original_environment: dict[str, str],
    effective_environment: dict[str, str],
) -> dict:
    original_locale = run_command(["locale"], timeout=15.0)
    effective_locale = run_command(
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


def summarize(values: list[float | int | None]) -> dict:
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


def record_failure(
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


def run_bounded(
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
        devnull_fd = os.open(os.devnull, os.O_RDWR)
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


def parse_kv_line(line: str) -> dict:
    record: dict = {}
    for token in line.strip().split():
        if "=" not in token:
            continue
        key, value = token.split("=", 1)
        if key in ("mode",):
            record[key] = value
            continue
        if key in ("run", "warmup", "target_seconds"):
            try:
                record[key] = int(value) if key != "target_seconds" else float(value)
            except ValueError:
                record[key] = value
            continue
        if key in (
            "page_size_bytes",
            "touched_pages",
            "touched_region_bytes",
            "requested_bytes",
            "span_ns",
            "elapsed_ns",
            "accumulator",
        ) or key.endswith(("_bytes", "_ns", "_pages")):
            try:
                record[key] = int(value)
                continue
            except ValueError:
                pass
        try:
            if any(ch in value for ch in ".eE"):
                record[key] = float(value)
            else:
                record[key] = int(value)
        except ValueError:
            record[key] = value
    return record


def parse_kv_file(path: Path, expected_mode: str, expected_count: int) -> list[dict]:
    if not path.is_file():
        raise ValueError(f"truth file was not created: {path.name}")
    lines = [
        line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    records = [parse_kv_line(line) for line in lines]
    if len(records) != expected_count:
        raise ValueError(
            f"expected {expected_count} truth rows, found {len(records)}"
        )
    for index, record in enumerate(records):
        if record.get("mode") != expected_mode:
            raise ValueError(
                f"truth row {index} mode {record.get('mode')!r} != {expected_mode!r}"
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
            f"expected one result entry, found {len(results) if isinstance(results, list) else type(results).__name__}"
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
    required = (
        "time_wall_clock",
        "time_cpu",
        "time_user",
        "time_system",
        "memory_peak_resident",
    )
    means = {}
    samples: dict[str, list[float]] = {metric: [] for metric in required}
    for metric in required:
        entry = summary.get(metric)
        if not isinstance(entry, dict) or entry.get("mean") is None:
            raise ValueError(f"summary field {metric} is missing or has no mean")
        means[metric] = entry.get("mean")
    for index, measurement in enumerate(measurements):
        for metric in required:
            entry = measurement.get(metric)
            if not isinstance(entry, dict) or entry.get("value") is None:
                raise ValueError(
                    f"measurement {index} field {metric} is missing or has no value"
                )
            samples[metric].append(float(entry["value"]))
        if measurement.get("exit_code") not in (0, None):
            raise ValueError(
                f"measurement {index} exit_code is {measurement.get('exit_code')!r}"
            )
    metadata_version = None
    metadata = payload.get("metadata", {})
    if isinstance(metadata, dict):
        metadata_version = metadata.get("hyperfart_version") or metadata.get(
            "hyperfine_version"
        )
    return {
        "schema_version": payload.get("schema_version"),
        "metadata_version": metadata_version,
        "command": result.get("command"),
        "reported_means": means,
        "measurement_samples": samples,
        "measurement_count": len(measurements),
        "summary_selected": {
            metric: {
                key: summary[metric].get(key)
                for key in (
                    "count",
                    "mean",
                    "stddev",
                    "median",
                    "min",
                    "max",
                )
            }
            for metric in required
        },
    }


def parse_ref_timer_stdout(stdout: str) -> dict:
    line = stdout.strip().splitlines()[0] if stdout.strip() else ""
    match = re.match(
        r"^ref_timer mode=(\S+) warmup=(\d+) runs=(\d+) command=(.*?)\s+"
        r"mean=([0-9.eE+-]+)\s+min=([0-9.eE+-]+)\s+max=([0-9.eE+-]+)$",
        line,
    )
    if not match:
        raise ValueError(f"ref_timer output not recognized: {stdout!r}")
    return {
        "mode": match.group(1),
        "warmup": int(match.group(2)),
        "runs": int(match.group(3)),
        "command_string": match.group(4),
        "mean": float(match.group(5)),
        "min": float(match.group(6)),
        "max": float(match.group(7)),
    }


def parse_bracket_stdout(stdout: str, expected_runs: int) -> list[dict]:
    rows = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        record = parse_kv_line(line)
        if record.get("mode") != "bracket":
            raise ValueError(f"unexpected bracket output line: {line!r}")
        rows.append(record)
    timed = [row for row in rows if row.get("warmup") == 0]
    if len(timed) != expected_runs:
        raise ValueError(
            f"expected {expected_runs} bracket samples, found {len(timed)}"
        )
    return timed


def parse_gnu_time_report(text: str) -> dict:
    max_rss_kib = None
    exit_status = None
    for line in text.splitlines():
        if "Maximum resident set size (kbytes):" in line:
            max_rss_kib = int(line.split(":", 1)[1].strip())
        elif line.strip().startswith("Exit status:"):
            exit_status = int(line.split(":", 1)[1].strip())
    if max_rss_kib is None:
        raise ValueError("GNU time report missing Maximum resident set size")
    if exit_status is None:
        raise ValueError("GNU time report missing Exit status")
    return {
        "max_rss_kib": max_rss_kib,
        "max_rss_bytes": max_rss_kib * 1024,
        "exit_status": exit_status,
    }


def measure_wrapper_cross_check(
    helper: Path,
    truth_path: Path,
    runs: int,
    environment: dict[str, str],
    deadline: float,
    failures: list[dict],
) -> dict:
    samples = []
    for index in range(runs):
        invocation = run_bounded(
            [str(helper), "burn", BURN_SECONDS, str(truth_path)],
            60.0,
            environment,
            deadline,
        )
        record = {
            "index": index,
            "external_wait4": invocation,
            "truth": None,
            "truth_failure": None,
        }
        try:
            rows = parse_kv_file(truth_path, "burn", index + 1)
            record["truth"] = rows[-1]
            record["external_user_seconds"] = invocation.get("user_seconds")
            record["external_system_seconds"] = invocation.get("system_seconds")
            record["external_total_cpu_seconds"] = invocation.get(
                "cpu_total_seconds"
            )
            record["self_ru_utime_seconds"] = rows[-1].get("ru_utime_seconds")
            record["self_ru_stime_seconds"] = rows[-1].get("ru_stime_seconds")
            if (
                record["external_user_seconds"] is not None
                and record["self_ru_utime_seconds"] is not None
            ):
                record["user_difference_seconds"] = (
                    record["external_user_seconds"]
                    - record["self_ru_utime_seconds"]
                )
            if (
                record["external_total_cpu_seconds"] is not None
                and record["self_ru_utime_seconds"] is not None
                and record["self_ru_stime_seconds"] is not None
            ):
                record["total_difference_seconds"] = (
                    record["external_total_cpu_seconds"]
                    - (
                        record["self_ru_utime_seconds"]
                        + record["self_ru_stime_seconds"]
                    )
                )
        except (OSError, ValueError) as exc:
            record["truth_failure"] = str(exc)
            record_failure(
                failures,
                "cpu_burn.wrapper_cross_check.truth",
                "cpu_burn",
                "helper",
                index,
                str(exc),
                invocation,
            )
        if invocation.get("failure"):
            record_failure(
                failures,
                "cpu_burn.wrapper_cross_check",
                "cpu_burn",
                "helper",
                index,
                invocation.get("failure_detail") or "wrapper wait4 failed",
                invocation,
            )
        samples.append(record)
    external_user = [
        sample.get("external_user_seconds") for sample in samples
    ]
    external_total = [
        sample.get("external_total_cpu_seconds") for sample in samples
    ]
    self_user = [sample.get("self_ru_utime_seconds") for sample in samples]
    self_total = [
        (sample.get("self_ru_utime_seconds") or 0.0)
        + (sample.get("self_ru_stime_seconds") or 0.0)
        if sample.get("self_ru_utime_seconds") is not None
        and sample.get("self_ru_stime_seconds") is not None
        else None
        for sample in samples
    ]
    user_diff = [sample.get("user_difference_seconds") for sample in samples]
    total_diff = [
        sample.get("total_difference_seconds") for sample in samples
    ]
    return {
        "instrument": (
            "Python os.posix_spawn plus os.wait4 directly on the helper child, "
            "with the helper writing its own getrusage RUSAGE_SELF values to "
            "the same script-owned truth file."
        ),
        "runs": runs,
        "command": [
            str(helper),
            "burn",
            BURN_SECONDS,
            "<truth-file>",
        ],
        "samples": samples,
        "external_wait4_ru_utime": summarize(external_user),
        "external_wait4_total_cpu": summarize(external_total),
        "self_ru_utime": summarize(self_user),
        "self_total_cpu": summarize(self_total),
        "user_difference_wait4_minus_self": summarize(user_diff),
        "total_difference_wait4_minus_self": summarize(total_diff),
        "limits": (
            "Both sides come from kernel CPU accounting for the same child. "
            "wait4 rusage and getrusage RUSAGE_SELF use the same kernel "
            "accounting clock and granularity; agreement cross-checks the "
            "helper's self-report and the wrapper path, not an external "
            "physical CPU-time standard."
        ),
    }


def measure_sleep_true_values(
    helper: Path,
    durations: tuple[str, ...],
    warmup: int,
    runs: int,
    environment: dict[str, str],
    deadline: float,
    failures: list[dict],
    abort_state: dict,
    host_command_lines: list[str],
) -> dict:
    sleep_path = shutil.which("sleep") or "/usr/bin/sleep"
    results = {}
    for duration in durations:
        if abort_state["abort"]:
            break
        load_before = read_loadavg()
        start_utc = utc_now()
        e2e_command = [
            str(helper),
            "bracket",
            str(warmup),
            str(runs),
            sleep_path,
            duration,
        ]
        host_command_lines.append(shlex.join(e2e_command))
        e2e_result = run_command(e2e_command, timeout=60.0)
        e2e_timed = []
        e2e_error = None
        if e2e_result.get("exit_code") != 0:
            e2e_error = (
                e2e_result.get("error")
                or f"bracket helper exited with status {e2e_result.get('exit_code')}"
            )
        else:
            try:
                e2e_timed = parse_bracket_stdout(e2e_result.get("stdout", ""), runs)
            except ValueError as exc:
                e2e_error = str(exc)
        if e2e_error is not None:
            record_failure(
                failures,
                "calibration.sleep_true.end_to_end",
                f"sleep_{duration}",
                "helper",
                None,
                e2e_error,
            )
            e2e_block = {
                "status": "unavailable",
                "instrument": "accuracy_helpers bracket with posix_spawnp and wait4",
                "error": e2e_error,
                "command": e2e_command,
                "command_string": shlex.join(e2e_command),
                "exit_code": e2e_result.get("exit_code"),
                "stderr": e2e_result.get("stderr", ""),
            }
        else:
            e2e_samples = [
                float(row["elapsed_seconds"]) for row in e2e_timed
            ]
            e2e_block = {
                "status": "measured",
                "definition": (
                    f"External CLOCK_MONOTONIC bracket around posix_spawnp "
                    f"plus wait4 of {sleep_path} {duration}, including spawn, "
                    "exec, and wait overhead."
                ),
                "instrument": (
                    "bench/accuracy_helpers.c bracket mode: "
                    "clock_gettime(CLOCK_MONOTONIC) immediately before "
                    "posix_spawnp and immediately after wait4 returns; the "
                    "bracket is equivalent to bench/ref_timer.c wait4 mode and "
                    "prints one line per timed run."
                ),
                "command": e2e_command,
                "command_string": shlex.join(e2e_command),
                "warmup_runs": warmup,
                "runs": runs,
                "exit_code": e2e_result.get("exit_code"),
                "stdout": e2e_result.get("stdout", ""),
                "stderr": e2e_result.get("stderr", ""),
                "raw_samples": e2e_samples,
                "samples": e2e_timed,
                "summary": summarize(e2e_samples),
                "conditions_valid": [
                    f"Nominal duration {duration} s is far above process "
                    "spawn and wait overhead (about 0.3 ms measured by the "
                    "true /bin/true bracket).",
                    "Shared host load is recorded before and after; no CPU "
                    "governor, frequency, or affinity is changed.",
                    "The bracket includes spawn, exec, loader, child exit, "
                    "and wait; it measures the external launch-to-wait span, "
                    "not the sleep call alone.",
                ],
            }

        truth_file = helper.parent / f"sleep-span-{duration}.truth"
        if truth_file.exists():
            truth_file.unlink()
        sleep_rows = []
        sleep_error = None
        sleep_commands = []
        for index in range(warmup + runs):
            command = [str(helper), "sleep_span", duration, str(truth_file)]
            sleep_commands.append(shlex.join(command))
            host_command_lines.append(shlex.join(command))
            invocation = run_command(command, timeout=60.0)
            if invocation.get("exit_code") != 0:
                sleep_error = (
                    invocation.get("error")
                    or f"sleep_span helper exited with status "
                    f"{invocation.get('exit_code')}"
                )
                break
        if sleep_error is None:
            try:
                all_rows = parse_kv_file(
                    truth_file, "sleep_span", warmup + runs
                )
                sleep_rows = all_rows
            except (OSError, ValueError) as exc:
                sleep_error = str(exc)
        if sleep_error is not None:
            record_failure(
                failures,
                "calibration.sleep_true.sleep_only",
                f"sleep_{duration}",
                "helper",
                None,
                sleep_error,
            )
            sleep_block = {
                "status": "unavailable",
                "instrument": "accuracy_helpers sleep_span with clock_nanosleep",
                "error": sleep_error,
            }
        else:
            warmup_rows = sleep_rows[:warmup]
            timed_rows = sleep_rows[warmup:]
            sleep_samples = [
                float(row["span_seconds"]) for row in timed_rows
            ]
            sleep_block = {
                "status": "measured",
                "definition": (
                    f"CLOCK_MONOTONIC span recorded immediately before and "
                    f"after clock_nanosleep(CLOCK_MONOTONIC) for {duration} s "
                    "inside the helper child, excluding process start, exec, "
                    "wait, and exit."
                ),
                "instrument": (
                    "bench/accuracy_helpers.c sleep_span mode: "
                    "clock_gettime(CLOCK_MONOTONIC) before and after "
                    "clock_nanosleep(CLOCK_MONOTONIC, 0, &request); one helper "
                    "process per sample; each process appends one truth line "
                    "to the script-owned file. Warmup rows are recorded and "
                    "excluded from the summary."
                ),
                "commands_first": sleep_commands[:1],
                "commands_count": len(sleep_commands),
                "warmup_runs": warmup,
                "runs": runs,
                "warmup_samples": [row for row in warmup_rows],
                "raw_samples": sleep_samples,
                "samples": timed_rows,
                "summary": summarize(sleep_samples),
                "conditions_valid": [
                    f"The nominal {duration} s sleep is far above nanosecond "
                    "clock and process overhead; kernel timer slack and "
                    "wakeup latency are included in the span.",
                    "Shared host load is recorded before and after; scheduling "
                    "delay can extend the span and is reported in the sample "
                    "dispersion.",
                    "The span excludes spawn, exec, loader, exit, and wait "
                    "overhead and covers only the child sleep call bracket.",
                ],
            }
        results[duration] = {
            "nominal_seconds": float(duration),
            "start_utc": start_utc,
            "end_utc": utc_now(),
            "loadavg_before": load_before,
            "loadavg_after": read_loadavg(),
            "end_to_end_true": e2e_block,
            "sleep_only_true": sleep_block,
        }
    return results


def run_sleep_tool_invocations(
    tool_label: str,
    tool_path: Path,
    mode: str,
    duration: str,
    invocations_count: int,
    tool_runs: int,
    tmpdir: Path,
    environment: dict[str, str],
    timeout_seconds: float,
    deadline: float,
    failures: list[dict],
    abort_state: dict,
    host_command_lines: list[str],
) -> dict:
    case = f"sleep_{mode}_{duration}"
    commands = []
    invocations = []
    for index in range(invocations_count):
        if abort_state["abort"] or time.monotonic() > deadline:
            abort_state["abort"] = True
            abort_state["reason"] = (
                f"time budget reached before {case} {tool_label} invocation {index}"
            )
            break
        json_path = tmpdir / f"{case}-{tool_label}-inv{index}.json"
        argv = [
            str(tool_path),
            "--style",
            "none",
            "--metrics",
            METRICS_LIST,
        ]
        if mode == "shell":
            argv.append("-S")
        argv.extend(
            [
                "--warmup",
                "0",
                "--runs",
                str(tool_runs),
                "--export-json",
                str(json_path),
                f"sleep {duration}",
            ]
        )
        commands.append(shlex.join(argv))
        host_command_lines.append(shlex.join(argv))
        external = run_bounded(
            argv, timeout_seconds, environment, deadline
        )
        record = {
            "index": index,
            "argv": argv,
            "argv_string": shlex.join(argv),
            "external": external,
            "reported": None,
            "parse_failure": None,
        }
        if external.get("failure"):
            record_failure(
                failures,
                f"{case}.tool_invocation",
                case,
                tool_label,
                index,
                external.get("failure_detail") or "tool invocation failed",
                external,
            )
            if (
                external.get("timed_out")
                or external.get("spawn_error")
                or external.get("wait_error")
                or external.get("deadline_exceeded")
            ):
                abort_state["abort"] = True
                abort_state["reason"] = (
                    external.get("failure_detail")
                    or "tool invocation failure"
                )
        if not external.get("failure"):
            try:
                record["reported"] = parse_tool_json(
                    json_path, tool_label, tool_runs
                )
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                record["parse_failure"] = str(exc)
                record_failure(
                    failures,
                    f"{case}.tool_json_parse",
                    case,
                    tool_label,
                    index,
                    str(exc),
                    external,
                )
        invocations.append(record)
    successful = [
        record
        for record in invocations
        if record.get("reported") is not None
        and not record["external"].get("failure")
    ]
    result = {
        "status": None,
        "tool": tool_label,
        "tool_path": str(tool_path),
        "mode": mode,
        "commands": commands,
        "invocations_requested": invocations_count,
        "invocations": invocations,
        "reported_raw_samples_by_invocation": [
            record["reported"]["measurement_samples"]["time_wall_clock"]
            for record in successful
        ],
        "reported_wall_mean_by_invocation": [
            record["reported"]["reported_means"]["time_wall_clock"]
            for record in successful
        ],
        "reported_cpu_by_invocation": [
            {
                "time_cpu_mean": record["reported"]["reported_means"][
                    "time_cpu"
                ],
                "time_user_mean": record["reported"]["reported_means"][
                    "time_user"
                ],
                "time_system_mean": record["reported"]["reported_means"][
                    "time_system"
                ],
            }
            for record in successful
        ],
    }
    if len(successful) != invocations_count or len(successful) == 0:
        result["status"] = "unavailable"
        result["instrument_error"] = (
            f"only {len(successful)} of {invocations_count} tool invocations "
            "produced a parsed reported wall mean"
        )
        result["reported_wall_mean"] = None
        result["reported_wall_summary_across_invocations"] = None
        result["variance_within_tool_run"] = None
        result["variance_of_reported_means_across_invocations"] = None
        result["errors"] = None
        return result

    invocation_means = [
        record["reported"]["reported_means"]["time_wall_clock"]
        for record in successful
    ]
    within_variances = []
    within_stdevs = []
    for record in successful:
        samples = record["reported"]["measurement_samples"]["time_wall_clock"]
        if len(samples) >= 2:
            within_variances.append(statistics.variance(samples))
            within_stdevs.append(statistics.stdev(samples))
    reported_mean = statistics.fmean(invocation_means)
    all_samples = [
        value
        for record in successful
        for value in record["reported"]["measurement_samples"][
            "time_wall_clock"
        ]
    ]
    result.update(
        {
            "status": "measured",
            "reported_wall_mean": reported_mean,
            "reported_wall_summary_across_invocations": summarize(
                invocation_means
            ),
            "reported_all_samples_summary": summarize(all_samples),
            "variance_within_tool_run": {
                "per_invocation_sample_variance": within_variances,
                "per_invocation_sample_stdev": within_stdevs,
                "mean_sample_variance": (
                    statistics.fmean(within_variances)
                    if within_variances
                    else None
                ),
                "variance_definition": (
                    "sample variance (divisor n - 1) of the per-run wall "
                    "values inside each tool invocation"
                ),
            },
            "variance_of_reported_means_across_invocations": (
                statistics.variance(invocation_means)
                if len(invocation_means) >= 2
                else None
            ),
        }
    )
    return result


def add_sleep_errors(result: dict, true_values: dict) -> None:
    if result.get("status") != "measured":
        return
    reported_mean = result["reported_wall_mean"]
    errors = {}
    for true_name in ("end_to_end_true", "sleep_only_true"):
        block = true_values.get(true_name, {})
        true_mean = (block.get("summary") or {}).get("mean")
        if true_mean is None:
            errors[true_name] = {
                "status": "unavailable",
                "reason": "true value summary is missing",
            }
            continue
        signed_error = reported_mean - true_mean
        errors[true_name] = {
            "status": "measured",
            "true_mean": true_mean,
            "reported_mean": reported_mean,
            "signed_error": signed_error,
            "relative_error_percent": signed_error / true_mean * 100.0,
            "variance_within_tool_run": result.get(
                "variance_within_tool_run"
            ),
            "variance_of_reported_means_across_invocations": result.get(
                "variance_of_reported_means_across_invocations"
            ),
        }
    result["errors_against_true_values"] = errors


def run_burn_case(
    tools: dict[str, Path],
    helper: Path,
    tmpdir: Path,
    args: argparse.Namespace,
    environment: dict[str, str],
    deadline: float,
    failures: list[dict],
    abort_state: dict,
    host_command_lines: list[str],
) -> dict:
    load_before = read_loadavg()
    start_utc = utc_now()
    cross_truth = tmpdir / "burn-wrapper-cross-check.truth"
    cross_check = measure_wrapper_cross_check(
        helper, cross_truth, ALLOC_CROSS_RUNS, environment, deadline, failures
    )
    case = "cpu_burn"
    tool_results = {}
    for tool_label in ("candidate", "reference"):
        if abort_state["abort"]:
            break
        tool_path = tools[tool_label]
        commands = []
        invocations = []
        for index in range(BURN_INVOCATIONS):
            if abort_state["abort"] or time.monotonic() > deadline:
                abort_state["abort"] = True
                abort_state["reason"] = (
                    f"time budget reached before {case} {tool_label} "
                    f"invocation {index}"
                )
                break
            truth_path = tmpdir / f"burn-{tool_label}-inv{index}.truth"
            json_path = tmpdir / f"burn-{tool_label}-inv{index}.json"
            command_text = (
                f"{helper} burn {BURN_SECONDS} {truth_path}"
            )
            argv = [
                str(tool_path),
                "--style",
                "none",
                "--metrics",
                METRICS_LIST,
                "--warmup",
                "0",
                "--runs",
                str(args.burn_runs),
                "--export-json",
                str(json_path),
                command_text,
            ]
            commands.append(shlex.join(argv))
            host_command_lines.append(shlex.join(argv))
            external = run_bounded(argv, args.timeout_seconds, environment, deadline)
            record = {
                "index": index,
                "argv": argv,
                "argv_string": shlex.join(argv),
                "external": external,
                "truth_lines": None,
                "reported": None,
                "parse_failures": [],
            }
            if external.get("failure"):
                record_failure(
                    failures,
                    f"{case}.tool_invocation",
                    case,
                    tool_label,
                    index,
                    external.get("failure_detail") or "tool invocation failed",
                    external,
                )
                record["parse_failures"].append(
                    external.get("failure_detail") or "tool invocation failed"
                )
                if (
                    external.get("timed_out")
                    or external.get("spawn_error")
                    or external.get("wait_error")
                    or external.get("deadline_exceeded")
                ):
                    abort_state["abort"] = True
                    abort_state["reason"] = (
                        external.get("failure_detail")
                        or "tool invocation failure"
                    )
            else:
                try:
                    record["truth_lines"] = parse_kv_file(
                        truth_path, "burn", args.burn_runs
                    )
                except (OSError, ValueError) as exc:
                    record["parse_failures"].append(f"truth: {exc}")
                    record_failure(
                        failures,
                        f"{case}.truth_parse",
                        case,
                        tool_label,
                        index,
                        str(exc),
                        external,
                    )
                try:
                    record["reported"] = parse_tool_json(
                        json_path, tool_label, args.burn_runs
                    )
                except (OSError, ValueError, json.JSONDecodeError) as exc:
                    record["parse_failures"].append(f"json: {exc}")
                    record_failure(
                        failures,
                        f"{case}.tool_json_parse",
                        case,
                        tool_label,
                        index,
                        str(exc),
                        external,
                    )
            if record["truth_lines"] is not None and record["reported"] is not None:
                truth = record["truth_lines"]
                truth_user = [
                    float(row["ru_utime_seconds"]) for row in truth
                ]
                truth_system = [
                    float(row["ru_stime_seconds"]) for row in truth
                ]
                truth_total = [
                    user + system
                    for user, system in zip(truth_user, truth_system)
                ]
                truth_process = [
                    float(row["process_cpu_seconds"]) for row in truth
                ]
                reported_user_mean = record["reported"]["reported_means"][
                    "time_user"
                ]
                reported_cpu_mean = record["reported"]["reported_means"][
                    "time_cpu"
                ]
                reported_system_mean = record["reported"]["reported_means"][
                    "time_system"
                ]
                true_user_mean = statistics.fmean(truth_user)
                true_total_mean = statistics.fmean(truth_total)
                record["derived"] = {
                    "truth_ru_utime_samples": truth_user,
                    "truth_ru_stime_samples": truth_system,
                    "truth_total_cpu_samples": truth_total,
                    "truth_process_cpu_samples": truth_process,
                    "truth_ru_utime_mean": true_user_mean,
                    "truth_total_cpu_mean": true_total_mean,
                    "reported_time_user_mean": reported_user_mean,
                    "reported_time_cpu_mean": reported_cpu_mean,
                    "reported_time_system_mean": reported_system_mean,
                    "user_signed_error": reported_user_mean - true_user_mean,
                    "user_relative_error_percent": (
                        (reported_user_mean - true_user_mean)
                        / true_user_mean
                        * 100.0
                    ),
                    "total_cpu_signed_error": reported_cpu_mean
                    - true_total_mean,
                    "total_cpu_relative_error_percent": (
                        (reported_cpu_mean - true_total_mean)
                        / true_total_mean
                        * 100.0
                    ),
                }
            invocations.append(record)

        successful = [
            record
            for record in invocations
            if record.get("derived") is not None
        ]
        if len(successful) != BURN_INVOCATIONS:
            tool_results[tool_label] = {
                "status": "unavailable",
                "tool": tool_label,
                "tool_path": str(tool_path),
                "commands": commands,
                "invocations": invocations,
                "instrument_error": (
                    f"only {len(successful)} of {BURN_INVOCATIONS} burn "
                    "invocations produced both truth and reported values"
                ),
            }
            continue
        reported_user_inv = [
            record["derived"]["reported_time_user_mean"]
            for record in successful
        ]
        reported_cpu_inv = [
            record["derived"]["reported_time_cpu_mean"]
            for record in successful
        ]
        true_user_inv = [
            record["derived"]["truth_ru_utime_mean"] for record in successful
        ]
        true_total_inv = [
            record["derived"]["truth_total_cpu_mean"] for record in successful
        ]
        reported_user_overall = statistics.fmean(reported_user_inv)
        reported_cpu_overall = statistics.fmean(reported_cpu_inv)
        true_user_overall = statistics.fmean(true_user_inv)
        true_total_overall = statistics.fmean(true_total_inv)

        def within_metric(metric: str) -> dict:
            variances = []
            for record in successful:
                samples = record["reported"]["measurement_samples"][metric]
                if len(samples) >= 2:
                    variances.append(statistics.variance(samples))
            return {
                "per_invocation_sample_variance": variances,
                "mean_sample_variance": (
                    statistics.fmean(variances) if variances else None
                ),
                "variance_definition": (
                    "sample variance (divisor n - 1) of per-run tool-reported "
                    "values inside each invocation"
                ),
            }

        tool_results[tool_label] = {
            "status": "measured",
            "tool": tool_label,
            "tool_path": str(tool_path),
            "commands": commands,
            "invocations": invocations,
            "raw_samples": {
                "truth_ru_utime_by_invocation": [
                    record["derived"]["truth_ru_utime_samples"]
                    for record in successful
                ],
                "truth_ru_stime_by_invocation": [
                    record["derived"]["truth_ru_stime_samples"]
                    for record in successful
                ],
                "reported_time_user_by_invocation": [
                    record["reported"]["measurement_samples"]["time_user"]
                    for record in successful
                ],
                "reported_time_cpu_by_invocation": [
                    record["reported"]["measurement_samples"]["time_cpu"]
                    for record in successful
                ],
                "reported_time_system_by_invocation": [
                    record["reported"]["measurement_samples"]["time_system"]
                    for record in successful
                ],
            },
            "true_child_self_ru_utime": {
                "invocation_means": true_user_inv,
                "summary": summarize(true_user_inv),
                "all_samples_summary": summarize(
                    [
                        value
                        for record in successful
                        for value in record["derived"][
                            "truth_ru_utime_samples"
                        ]
                    ]
                ),
            },
            "true_child_self_total_cpu": {
                "invocation_means": true_total_inv,
                "summary": summarize(true_total_inv),
                "all_samples_summary": summarize(
                    [
                        value
                        for record in successful
                        for value in record["derived"][
                            "truth_total_cpu_samples"
                        ]
                    ]
                ),
            },
            "reported_time_user_mean": reported_user_overall,
            "reported_time_cpu_mean": reported_cpu_overall,
            "reported_time_user_summary_across_invocations": summarize(
                reported_user_inv
            ),
            "reported_time_cpu_summary_across_invocations": summarize(
                reported_cpu_inv
            ),
            "variance_within_tool_run": {
                "time_user": within_metric("time_user"),
                "time_cpu": within_metric("time_cpu"),
            },
            "variance_of_reported_means_across_invocations": {
                "time_user": (
                    statistics.variance(reported_user_inv)
                    if len(reported_user_inv) >= 2
                    else None
                ),
                "time_cpu": (
                    statistics.variance(reported_cpu_inv)
                    if len(reported_cpu_inv) >= 2
                    else None
                ),
            },
            "errors": {
                "user_cpu": {
                    "metric": "tool-reported time_user against child ru_utime",
                    "true_mean": true_user_overall,
                    "reported_mean": reported_user_overall,
                    "signed_error": reported_user_overall - true_user_overall,
                    "relative_error_percent": (
                        (reported_user_overall - true_user_overall)
                        / true_user_overall
                        * 100.0
                    ),
                    "variance_within_tool_run": within_metric("time_user")[
                        "mean_sample_variance"
                    ],
                    "variance_of_reported_means_across_invocations": (
                        statistics.variance(reported_user_inv)
                        if len(reported_user_inv) >= 2
                        else None
                    ),
                    "variance_of_true_means_across_invocations": (
                        statistics.variance(true_user_inv)
                        if len(true_user_inv) >= 2
                        else None
                    ),
                },
                "total_cpu": {
                    "metric": (
                        "tool-reported time_cpu against child "
                        "ru_utime + ru_stime"
                    ),
                    "true_mean": true_total_overall,
                    "reported_mean": reported_cpu_overall,
                    "signed_error": reported_cpu_overall - true_total_overall,
                    "relative_error_percent": (
                        (reported_cpu_overall - true_total_overall)
                        / true_total_overall
                        * 100.0
                    ),
                    "variance_within_tool_run": within_metric("time_cpu")[
                        "mean_sample_variance"
                    ],
                    "variance_of_reported_means_across_invocations": (
                        statistics.variance(reported_cpu_inv)
                        if len(reported_cpu_inv) >= 2
                        else None
                    ),
                    "variance_of_true_means_across_invocations": (
                        statistics.variance(true_total_inv)
                        if len(true_total_inv) >= 2
                        else None
                    ),
                },
            },
        }

    return {
        "id": f"cpu_burn_{BURN_SECONDS}",
        "target_seconds": float(BURN_SECONDS),
        "true_value_definition": (
            "The child's self-measured getrusage(RUSAGE_SELF) ru_utime after "
            "a single-threaded user-space busy loop that runs until its own "
            "clock_gettime(CLOCK_PROCESS_CPUTIME_ID) reaches the target; "
            "total CPU is ru_utime + ru_stime."
        ),
        "instrument": (
            "bench/accuracy_helpers.c burn mode appends one truth line per "
            "child process with ru_utime, ru_stime, process CPU time, and wall "
            "time to a script-owned file. The tool invocation exports JSON "
            "with --metrics time_wall_clock,time_cpu,time_user,time_system,"
            "memory_peak_resident; the script parses per-run and summary "
            "time_user and time_cpu. A Python os.posix_spawn plus wait4 direct "
            "helper run is recorded as a wrapper cross-check."
        ),
        "command_template": (
            f"<helper path> burn {BURN_SECONDS} <truth-file>"
        ),
        "conditions_valid": [
            f"Burn target {BURN_SECONDS} s is far above Linux kernel CPU "
            "accounting granularity (CLK_TCK and rusage tick quantization).",
            "The helper performs a single-threaded user-space busy loop with "
            "one process and no child processes; no CPU affinity, governor, "
            "or frequency control is applied.",
            "The host is shared and load averages are recorded; CPU "
            "contention can extend wall time and shift scheduler placement, "
            "while CPU accumulation still follows the process CPU clock.",
            "The child self-measured ru_utime and the tool-reported CPU both "
            "derive from kernel CPU accounting, so this case tests tool "
            "reporting and aggregation against the child's own kernel clock, "
            "not against an external physical CPU-time standard.",
            "The truth file has exactly one row per benchmarked run; a row "
            "count mismatch or parse failure is recorded as a failure.",
        ],
        "validity_conditions": [
            "Target 0.2 s >> kernel CPU accounting granularity; measured "
            f"CLK_TCK is {os.sysconf('SC_CLK_TCK') if hasattr(os, 'sysconf') else 'unknown'}.",
            "Single-threaded user-space burn; no CPU contention or "
            "frequency control; shared host load recorded.",
            "Kernel CPU accounting is the common source for the true value "
            "and the tool-reported CPU.",
        ],
        "start_utc": start_utc,
        "end_utc": utc_now(),
        "loadavg_before": load_before,
        "loadavg_after": read_loadavg(),
        "wrapper_wait4_cross_check": cross_check,
        "candidate": tool_results.get("candidate"),
        "reference": tool_results.get("reference"),
    }


def run_alloc_tool_size(
    tool_label: str,
    tool_path: Path,
    size_label: str,
    size_bytes: int,
    invocations_count: int,
    tool_runs: int,
    helper: Path,
    tmpdir: Path,
    environment: dict[str, str],
    timeout_seconds: float,
    deadline: float,
    failures: list[dict],
    abort_state: dict,
    host_command_lines: list[str],
) -> dict:
    case = f"alloc_{tool_label}_{size_label}"
    commands = []
    invocations = []
    for index in range(invocations_count):
        if abort_state["abort"] or time.monotonic() > deadline:
            abort_state["abort"] = True
            abort_state["reason"] = (
                f"time budget reached before {case} invocation {index}"
            )
            break
        truth_path = tmpdir / f"alloc-{tool_label}-{size_label}-inv{index}.truth"
        json_path = tmpdir / f"alloc-{tool_label}-{size_label}-inv{index}.json"
        command_text = f"{helper} alloc {size_bytes} {truth_path}"
        argv = [
            str(tool_path),
            "--style",
            "none",
            "--metrics",
            METRICS_LIST,
            "--warmup",
            "0",
            "--runs",
            str(tool_runs),
            "--export-json",
            str(json_path),
            command_text,
        ]
        commands.append(shlex.join(argv))
        host_command_lines.append(shlex.join(argv))
        external = run_bounded(argv, timeout_seconds, environment, deadline)
        record = {
            "index": index,
            "argv": argv,
            "argv_string": shlex.join(argv),
            "external": external,
            "truth_lines": None,
            "reported": None,
            "parse_failures": [],
        }
        if external.get("failure"):
            record_failure(
                failures,
                f"{case}.tool_invocation",
                case,
                tool_label,
                index,
                external.get("failure_detail") or "tool invocation failed",
                external,
            )
            record["parse_failures"].append(
                external.get("failure_detail") or "tool invocation failed"
            )
            if (
                external.get("timed_out")
                or external.get("spawn_error")
                or external.get("wait_error")
                or external.get("deadline_exceeded")
            ):
                abort_state["abort"] = True
                abort_state["reason"] = (
                    external.get("failure_detail")
                    or "tool invocation failure"
                )
        else:
            try:
                rows = parse_kv_file(truth_path, "alloc", tool_runs)
                expected_page = os.sysconf("SC_PAGE_SIZE")
                for row_index, row in enumerate(rows):
                    requested = row.get("requested_bytes")
                    touched = row.get("touched_pages")
                    region = row.get("touched_region_bytes")
                    page_size = row.get("page_size_bytes")
                    if requested != size_bytes:
                        raise ValueError(
                            f"truth row {row_index} requested_bytes {requested} "
                            f"!= {size_bytes}"
                        )
                    if page_size != expected_page:
                        raise ValueError(
                            f"truth row {row_index} page_size_bytes {page_size} "
                            f"!= {expected_page}"
                        )
                    expected_pages = (
                        (size_bytes + page_size - 1) // page_size
                        if size_bytes > 0
                        else 0
                    )
                    if touched != expected_pages:
                        raise ValueError(
                            f"truth row {row_index} touched_pages {touched} "
                            f"!= {expected_pages}"
                        )
                    if region != touched * page_size:
                        raise ValueError(
                            f"truth row {row_index} touched_region_bytes "
                            f"{region} != {touched * page_size}"
                        )
                record["truth_lines"] = rows
                record["page_size_bytes"] = rows[0].get("page_size_bytes") if rows else None
            except (OSError, ValueError) as exc:
                record["parse_failures"].append(f"truth: {exc}")
                record_failure(
                    failures,
                    f"{case}.truth_parse",
                    case,
                    tool_label,
                    index,
                    str(exc),
                    external,
                )
            try:
                record["reported"] = parse_tool_json(
                    json_path, tool_label, tool_runs
                )
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                record["parse_failures"].append(f"json: {exc}")
                record_failure(
                    failures,
                    f"{case}.tool_json_parse",
                    case,
                    tool_label,
                    index,
                    str(exc),
                    external,
                )
        invocations.append(record)

    successful = [
        record
        for record in invocations
        if record.get("truth_lines") is not None
        and record.get("reported") is not None
    ]
    result = {
        "status": None,
        "tool": tool_label,
        "tool_path": str(tool_path),
        "size_label": size_label,
        "size_bytes": size_bytes,
        "commands": commands,
        "invocations_requested": invocations_count,
        "invocations": invocations,
        "raw_peak_rss_samples_by_invocation": [
            record["reported"]["measurement_samples"][
                "memory_peak_resident"
            ]
            for record in successful
        ],
        "reported_peak_rss_mean_by_invocation": [
            record["reported"]["reported_means"]["memory_peak_resident"]
            for record in successful
        ],
    }
    if len(successful) != invocations_count or len(successful) == 0:
        result["status"] = "unavailable"
        result["instrument_error"] = (
            f"only {len(successful)} of {invocations_count} allocation "
            "invocations produced both truth and reported values"
        )
        return result
    invocation_means = [
        record["reported"]["reported_means"]["memory_peak_resident"]
        for record in successful
    ]
    all_samples = [
        value
        for record in successful
        for value in record["reported"]["measurement_samples"][
            "memory_peak_resident"
        ]
    ]
    within_variances = []
    for record in successful:
        samples = record["reported"]["measurement_samples"][
            "memory_peak_resident"
        ]
        if len(samples) >= 2:
            within_variances.append(statistics.variance(samples))
    result.update(
        {
            "status": "measured",
            "reported_peak_rss_mean_bytes": statistics.fmean(invocation_means),
            "reported_peak_rss_summary_across_invocations": summarize(
                invocation_means
            ),
            "reported_all_samples_summary": summarize(all_samples),
            "variance_within_tool_run": {
                "per_invocation_sample_variance": within_variances,
                "mean_sample_variance": (
                    statistics.fmean(within_variances)
                    if within_variances
                    else None
                ),
                "variance_definition": (
                    "sample variance (divisor n - 1) of the per-run reported "
                    "peak RSS values inside each tool invocation"
                ),
            },
            "variance_of_reported_means_across_invocations": (
                statistics.variance(invocation_means)
                if len(invocation_means) >= 2
                else None
            ),
        }
    )
    return result


def add_alloc_excess(
    size_result: dict,
    baseline_result: dict,
    true_bytes: int,
) -> None:
    if size_result.get("status") != "measured" or baseline_result.get("status") != "measured":
        size_result["excess"] = {
            "status": "unavailable",
            "reason": "size or alloc 0 baseline measurement unavailable",
        }
        return
    size_invocations = [
        record
        for record in size_result["invocations"]
        if record.get("reported") is not None
    ]
    baseline_invocations = [
        record
        for record in baseline_result["invocations"]
        if record.get("reported") is not None
    ]
    if len(size_invocations) != len(baseline_invocations):
        size_result["excess"] = {
            "status": "unavailable",
            "reason": "size and baseline invocation counts differ",
        }
        return
    baseline_means = []
    size_means = []
    excess_samples = []
    excess_invocation_means = []
    within_excess_variances = []
    for size_record, baseline_record in zip(
        size_invocations, baseline_invocations
    ):
        size_samples = size_record["reported"]["measurement_samples"][
            "memory_peak_resident"
        ]
        baseline_samples = baseline_record["reported"]["measurement_samples"][
            "memory_peak_resident"
        ]
        if len(size_samples) != len(baseline_samples):
            size_result["excess"] = {
                "status": "unavailable",
                "reason": "per-invocation run counts differ",
            }
            return
        paired = [
            size_value - baseline_value
            for size_value, baseline_value in zip(
                size_samples, baseline_samples
            )
        ]
        excess_samples.extend(paired)
        excess_invocation_means.append(statistics.fmean(paired))
        if len(paired) >= 2:
            within_excess_variances.append(statistics.variance(paired))
        size_means.append(statistics.fmean(size_samples))
        baseline_means.append(statistics.fmean(baseline_samples))
    excess_mean = statistics.fmean(excess_samples)
    baseline_mean = statistics.fmean(baseline_means)
    raw_mean = statistics.fmean(size_means)
    signed_error = excess_mean - true_bytes
    size_result["excess"] = {
        "status": "measured",
        "definition": (
            "Raw tool-reported peak RSS minus the paired alloc 0 baseline "
            "peak RSS from the same tool and invocation index; excess is "
            "compared with the known touched allocation size in bytes."
        ),
        "true_allocation_bytes": true_bytes,
        "raw_peak_rss_mean_bytes": raw_mean,
        "baseline_alloc_0_peak_rss_mean_bytes": baseline_mean,
        "excess_mean_bytes": excess_mean,
        "excess_samples": excess_samples,
        "excess_summary": summarize(excess_samples),
        "signed_error_bytes": signed_error,
        "relative_error_percent": signed_error / true_bytes * 100.0,
        "variance_within_tool_run": {
            "per_invocation_excess_sample_variance": within_excess_variances,
            "mean_sample_variance": (
                statistics.fmean(within_excess_variances)
                if within_excess_variances
                else None
            ),
        },
        "variance_of_excess_means_across_invocations": (
            statistics.variance(excess_invocation_means)
            if len(excess_invocation_means) >= 2
            else None
        ),
        "variance_of_raw_peak_means_across_invocations": (
            statistics.variance(size_means)
            if len(size_means) >= 2
            else None
        ),
        "variance_of_baseline_peak_means_across_invocations": (
            statistics.variance(baseline_means)
            if len(baseline_means) >= 2
            else None
        ),
        "baseline_summary": baseline_result.get(
            "reported_peak_rss_summary_across_invocations"
        ),
        "raw_summary": size_result.get(
            "reported_peak_rss_summary_across_invocations"
        ),
        "instrument_note": (
            "When the allocation pushes the helper child peak above the "
            "tool's inherited-parent RSS floor, raw peak includes the helper's "
            "own code, libraries, stack, heap metadata, and page tables, "
            "while the alloc 0 baseline is the tool parent's inherited floor. "
            "The difference between those two floors appears in excess and "
            "signed error; values near the floor are not resolvable."
        ),
    }


def measure_alloc_cross_checks(
    helper: Path,
    tmpdir: Path,
    environment: dict[str, str],
    deadline: float,
    failures: list[dict],
    host_command_lines: list[str],
) -> dict:
    gnu_floor_samples = []
    for index in range(ALLOC_CROSS_RUNS):
        report_path = tmpdir / f"gnu-time-floor-{index}.time"
        argv = [GNU_TIME_PATH, "-o", str(report_path), "-v", "/bin/true"]
        host_command_lines.append(shlex.join(argv))
        invocation = run_bounded(
            argv, 60.0, environment, deadline
        )
        record = {
            "index": index,
            "argv": argv,
            "external": invocation,
            "parsed": None,
            "parse_failure": None,
        }
        if invocation.get("failure"):
            record_failure(
                failures,
                "allocation.gnu_time_floor",
                "allocation",
                "time",
                index,
                invocation.get("failure_detail") or "GNU time floor failed",
                invocation,
            )
        if report_path.is_file():
            try:
                parsed = parse_gnu_time_report(
                    report_path.read_text(encoding="utf-8")
                )
                record["parsed"] = parsed
                if parsed["exit_status"] != 0:
                    record["parse_failure"] = (
                        f"GNU time exit_status {parsed['exit_status']}"
                    )
                    record_failure(
                        failures,
                        "allocation.gnu_time_floor.parse",
                        "allocation",
                        "time",
                        index,
                        record["parse_failure"],
                    )
            except (OSError, ValueError) as exc:
                record["parse_failure"] = str(exc)
                record_failure(
                    failures,
                    "allocation.gnu_time_floor.parse",
                    "allocation",
                    "time",
                    index,
                    str(exc),
                )
        else:
            record["parse_failure"] = "GNU time report not created"
            record_failure(
                failures,
                "allocation.gnu_time_floor.parse",
                "allocation",
                "time",
                index,
                record["parse_failure"],
            )
        gnu_floor_samples.append(record)
    gnu_floor_bytes = [
        sample["parsed"]["max_rss_bytes"]
        for sample in gnu_floor_samples
        if sample["parsed"] is not None
    ]

    gnu_sizes = {}
    wrapper_sizes = {}
    for size_label, size_bytes in ALLOC_SIZES:
        gnu_samples = []
        for index in range(ALLOC_CROSS_RUNS):
            report_path = tmpdir / f"gnu-{size_label}-{index}.time"
            truth_path = tmpdir / f"gnu-{size_label}-{index}.truth"
            argv = [
                GNU_TIME_PATH,
                "-o",
                str(report_path),
                "-v",
                str(helper),
                "alloc",
                str(size_bytes),
                str(truth_path),
            ]
            host_command_lines.append(shlex.join(argv))
            invocation = run_bounded(argv, 60.0, environment, deadline)
            record = {
                "index": index,
                "argv": argv,
                "external": invocation,
                "parsed": None,
                "truth": None,
                "parse_failure": None,
            }
            if invocation.get("failure"):
                record_failure(
                    failures,
                    "allocation.gnu_time_cross_check",
                    f"alloc_{size_label}",
                    "time",
                    index,
                    invocation.get("failure_detail")
                    or "GNU time cross-check failed",
                    invocation,
                )
            if report_path.is_file():
                try:
                    parsed = parse_gnu_time_report(
                        report_path.read_text(encoding="utf-8")
                    )
                    record["parsed"] = parsed
                    if parsed["exit_status"] != 0:
                        record["parse_failure"] = (
                            f"GNU time exit_status {parsed['exit_status']}"
                        )
                        record_failure(
                            failures,
                            "allocation.gnu_time_cross_check.parse",
                            f"alloc_{size_label}",
                            "time",
                            index,
                            record["parse_failure"],
                        )
                except (OSError, ValueError) as exc:
                    record["parse_failure"] = str(exc)
                    record_failure(
                        failures,
                        "allocation.gnu_time_cross_check.parse",
                        f"alloc_{size_label}",
                        "time",
                        index,
                        str(exc),
                    )
            else:
                record["parse_failure"] = "GNU time report not created"
                record_failure(
                    failures,
                    "allocation.gnu_time_cross_check.parse",
                    f"alloc_{size_label}",
                    "time",
                    index,
                    record["parse_failure"],
                )
            if truth_path.is_file():
                try:
                    record["truth"] = parse_kv_file(truth_path, "alloc", 1)[0]
                except (OSError, ValueError) as exc:
                    record_failure(
                        failures,
                        "allocation.gnu_time_cross_check.truth",
                        f"alloc_{size_label}",
                        "time",
                        index,
                        str(exc),
                    )
            gnu_samples.append(record)
        gnu_bytes = [
            sample["parsed"]["max_rss_bytes"]
            for sample in gnu_samples
            if sample["parsed"] is not None
        ]
        gnu_sizes[size_label] = {
            "size_bytes": size_bytes,
            "samples": gnu_samples,
            "raw_peak_rss_bytes_samples": gnu_bytes,
            "summary": summarize(gnu_bytes),
        }

        wrapper_samples = []
        wrapper_truth = tmpdir / f"wrapper-{size_label}.truth"
        for index in range(ALLOC_CROSS_RUNS):
            argv = [
                str(helper),
                "alloc",
                str(size_bytes),
                str(wrapper_truth),
            ]
            host_command_lines.append(shlex.join(argv))
            invocation = run_bounded(argv, 60.0, environment, deadline)
            record = {
                "index": index,
                "argv": argv,
                "external": invocation,
                "truth_row": None,
            }
            if invocation.get("failure"):
                record_failure(
                    failures,
                    "allocation.wrapper_wait4_cross_check",
                    f"alloc_{size_label}",
                    "helper",
                    index,
                    invocation.get("failure_detail")
                    or "wrapper wait4 failed",
                    invocation,
                )
            try:
                rows = parse_kv_file(wrapper_truth, "alloc", index + 1)
                record["truth_row"] = rows[-1]
            except (OSError, ValueError) as exc:
                record_failure(
                    failures,
                    "allocation.wrapper_wait4_cross_check.truth",
                    f"alloc_{size_label}",
                    "helper",
                    index,
                    str(exc),
                )
            wrapper_samples.append(record)
        wrapper_bytes = [
            sample["external"].get("peak_rss_bytes")
            for sample in wrapper_samples
        ]
        wrapper_sizes[size_label] = {
            "size_bytes": size_bytes,
            "samples": wrapper_samples,
            "raw_peak_rss_bytes_samples": wrapper_bytes,
            "summary": summarize(wrapper_bytes),
        }

    gnu_baseline = (gnu_sizes["alloc_0"]["summary"] or {}).get("mean")
    for size_label, size_bytes in ALLOC_SIZES:
        if size_label == "alloc_0":
            continue
        gnu_raw = (gnu_sizes[size_label]["summary"] or {}).get("mean")
        if gnu_raw is not None and gnu_baseline is not None:
            excess = gnu_raw - gnu_baseline
            gnu_sizes[size_label]["baseline_alloc_0_mean_bytes"] = gnu_baseline
            gnu_sizes[size_label]["excess_mean_bytes"] = excess
            gnu_sizes[size_label]["signed_error_bytes"] = excess - size_bytes
            gnu_sizes[size_label]["relative_error_percent"] = (
                (excess - size_bytes) / size_bytes * 100.0
            )
        else:
            gnu_sizes[size_label]["excess"] = {
                "status": "unavailable",
                "reason": "GNU time baseline or raw mean unavailable",
            }

    wrapper_baseline = (wrapper_sizes["alloc_0"]["summary"] or {}).get("mean")
    for size_label, size_bytes in ALLOC_SIZES:
        if size_label == "alloc_0":
            continue
        wrapper_raw = (wrapper_sizes[size_label]["summary"] or {}).get("mean")
        if wrapper_raw is not None and wrapper_baseline is not None:
            excess = wrapper_raw - wrapper_baseline
            wrapper_sizes[size_label][
                "baseline_alloc_0_mean_bytes"
            ] = wrapper_baseline
            wrapper_sizes[size_label]["excess_mean_bytes"] = excess
            wrapper_sizes[size_label]["signed_error_bytes"] = excess - size_bytes
            wrapper_sizes[size_label]["relative_error_percent"] = (
                (excess - size_bytes) / size_bytes * 100.0
            )

    return {
        "gnu_time": {
            "status": "measured" if gnu_floor_bytes else "unavailable",
            "instrument": (
                f"{GNU_TIME_PATH} -o <report> -v <helper> alloc N <truth-file>; "
                "the script parses Maximum resident set size (kbytes) and "
                "multiplies by 1024. The GNU time parent floor is measured "
                "with /bin/true through the same path."
            ),
            "parent_floor_alloc_0": {
                "samples": gnu_floor_samples,
                "raw_peak_rss_bytes_samples": gnu_floor_bytes,
                "summary": summarize(gnu_floor_bytes),
            },
            "sizes": gnu_sizes,
            "limits": (
                "GNU time reports the direct helper child's peak RSS with the "
                "GNU time parent's inherited floor (about 1.5-2 MB measured). "
                "The cross-check subtracts the alloc 0 helper child baseline "
                "measured through the same GNU time path; both sizes are well "
                "above that floor."
            ),
        },
        "wrapper_wait4": {
            "status": "measured" if wrapper_baseline is not None else "unavailable",
            "instrument": (
                "Python os.posix_spawn plus os.wait4 directly on the helper "
                "child; ru_maxrss in KiB multiplied by 1024. Truth files "
                "confirm the helper touched every requested page."
            ),
            "baseline_alloc_0_floor_bytes": wrapper_baseline,
            "sizes": wrapper_sizes,
            "limits": (
                "The Python wrapper process sets an inherited-parent RSS "
                "floor, measured as the alloc 0 raw ru_maxrss in this run. "
                "When the inherited floor exceeds the helper child's peak, "
                "raw ru_maxrss is the floor and the allocation is not "
                "resolvable. When the child peak exceeds the floor, raw "
                "ru_maxrss is the child's own peak and subtracting the floor "
                "understates the allocation by the floor minus the helper's "
                "own baseline. The wrapper wait4 result is a recorded "
                "cross-check with that limit; GNU time is the resolving "
                "external cross-check."
            ),
        },
    }


def collect_provenance(
    args: argparse.Namespace,
    candidate: dict,
    reference: dict,
    failures: list[dict],
) -> dict:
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
    checks = [
        {
            "name": "candidate_size",
            "expected": CANDIDATE_SIZE_BYTES,
            "observed": candidate["size_bytes"],
            "passed": candidate["size_bytes"] == CANDIDATE_SIZE_BYTES,
        },
        {
            "name": "candidate_sha256",
            "expected": CANDIDATE_SHA256,
            "observed": candidate["sha256"],
            "passed": candidate["sha256"] == CANDIDATE_SHA256,
        },
        {
            "name": "candidate_version",
            "expected": CANDIDATE_VERSION,
            "observed": candidate["version_output"],
            "passed": candidate["version_output"] == CANDIDATE_VERSION,
        },
        {
            "name": "reference_size",
            "expected": REFERENCE_SIZE_BYTES,
            "observed": reference["size_bytes"],
            "passed": reference["size_bytes"] == REFERENCE_SIZE_BYTES,
        },
        {
            "name": "reference_sha256",
            "expected": REFERENCE_SHA256,
            "observed": reference["sha256"],
            "passed": reference["sha256"] == REFERENCE_SHA256,
        },
        {
            "name": "reference_version",
            "expected": REFERENCE_VERSION,
            "observed": reference["version_output"],
            "passed": reference["version_output"] == REFERENCE_VERSION,
        },
        {
            "name": "reference_source_commit",
            "expected": REFERENCE_PIN,
            "observed": source_commit,
            "passed": source_commit == REFERENCE_PIN,
        },
        {
            "name": "reference_source_checkout_clean",
            "expected": True,
            "observed": source_status == "",
            "passed": source_status == "",
        },
        {
            "name": "reference_stripped_state",
            "expected": "stripped",
            "observed": reference["stripped_state"],
            "passed": reference["stripped_state"] == "stripped",
        },
    ]
    all_passed = all(check["passed"] for check in checks)
    if not all_passed:
        for check in checks:
            if not check["passed"]:
                record_failure(
                    failures,
                    "provenance",
                    None,
                    check["name"],
                    None,
                    f"provenance check {check['name']} failed: expected "
                    f"{check['expected']!r}, observed {check['observed']!r}",
                )
    return {
        "candidate": {
            "metadata": candidate,
            "provenance": {
                "candidate_path": candidate["resolved_path"],
                "candidate_size_bytes": candidate["size_bytes"],
                "candidate_sha256": candidate["sha256"],
                "candidate_version": candidate["version_output"],
                "expected_size_bytes": CANDIDATE_SIZE_BYTES,
                "expected_sha256": CANDIDATE_SHA256,
                "expected_version": CANDIDATE_VERSION,
                "size_matches_expected": candidate["size_bytes"]
                == CANDIDATE_SIZE_BYTES,
                "sha256_matches_expected": candidate["sha256"]
                == CANDIDATE_SHA256,
                "version_matches_expected": candidate["version_output"]
                == CANDIDATE_VERSION,
            },
        },
        "reference": {
            "metadata": reference,
            "provenance": {
                "reference_path": reference["resolved_path"],
                "reference_size_bytes": reference["size_bytes"],
                "reference_sha256": reference["sha256"],
                "reference_version": reference["version_output"],
                "expected_size_bytes": REFERENCE_SIZE_BYTES,
                "expected_sha256": REFERENCE_SHA256,
                "expected_version": REFERENCE_VERSION,
                "pin": REFERENCE_PIN,
                "source_checkout": str(source_dir) if git_available else None,
                "source_commit": source_commit,
                "source_commit_matches_pin": source_commit == REFERENCE_PIN,
                "source_checkout_status_porcelain": source_status,
                "source_checkout_clean": source_status == "",
                "build_command": REFERENCE_BUILD_COMMAND,
                "rust_toolchain": REFERENCE_TOOLCHAIN,
                "size_matches_expected": reference["size_bytes"]
                == REFERENCE_SIZE_BYTES,
                "sha256_matches_expected": reference["sha256"]
                == REFERENCE_SHA256,
                "version_matches_expected": reference["version_output"]
                == REFERENCE_VERSION,
                "stripped_matches_expected": reference["stripped_state"]
                == "stripped",
            },
        },
        "checks": checks,
        "all_checks_passed": all_passed,
    }


def collect_host_baseline_status(
    args: argparse.Namespace,
    repo_root: Path,
    candidate: dict,
    failures: list[dict],
) -> dict:
    scoreboard_path = repo_root / SCOREBOARD_ARTIFACT
    status = {
        "refresh_satisfied_by": "increment 2a precision and host imprint scoreboard",
        "artifact": SCOREBOARD_ARTIFACT,
        "expected_artifact_sha256": SCOREBOARD_SHA256,
        "observed_artifact_sha256": None,
        "artifact_sha256_matches": False,
        "no_new_baseline_artifact_needed": True,
        "repo_head_commit_at_run_time": None,
        "repo_branch_at_run_time": None,
        "repo_worktree_status_at_run_time": None,
        "repo_worktree_clean_at_run_time": None,
        "candidate_source_commit_note": (
            "Candidate identity is established by expected size "
            f"{CANDIDATE_SIZE_BYTES} bytes and sha256 {CANDIDATE_SHA256}; "
            "repo_head_commit_at_run_time is the repository HEAD at run time "
            "and is not the candidate source commit when the worktree is dirty. "
            "The worktree status is recorded in repo_worktree_status_at_run_time."
        ),
        "condition": (
            "Current-state check: the refreshed scoreboard artifact matches "
            f"SCOREBOARD_SHA256, its recorded candidate provenance sha256 and "
            f"size match the candidate constants ({CANDIDATE_SIZE_BYTES} bytes, "
            f"{CANDIDATE_SHA256}), its provenance all_checks_passed is true, and "
            "the recorded host fields, candidate provenance, and reference "
            "provenance are present. Candidate identity is established by size "
            "and sha256; repo_head_commit_at_run_time is not the candidate "
            "source commit when the worktree is dirty."
        ),
        "checks": {},
        "recorded_artifact_fields": None,
        "satisfies_phase_2_host_baseline_refresh": False,
        "pointer": "docs/measurement.md#precision-and-host-imprint-scoreboard",
    }
    if scoreboard_path.is_file():
        observed = sha256_file(scoreboard_path)
        status["observed_artifact_sha256"] = observed
        status["artifact_sha256_matches"] = observed == SCOREBOARD_SHA256
        try:
            payload = json.loads(scoreboard_path.read_text(encoding="utf-8"))
            host = payload.get("host", {})
            provenance = payload.get("provenance", {})
            toolchain_versions = host.get("toolchain", {}).get("versions", {})
            status["recorded_artifact_fields"] = {
                "captured_utc": host.get("captured_utc"),
                "kernel_release": host.get("kernel_release"),
                "uname_srmo": host.get("uname_srmo"),
                "os_release": host.get("os_release"),
                "machine": host.get("machine"),
                "cpu_model": host.get("cpu_model"),
                "logical_cpu_count": host.get("logical_cpu_count"),
                "total_memory": host.get("total_memory"),
                "libc_version": host.get("libc_version"),
                "perf_event_paranoid": host.get("perf_event_paranoid"),
                "loadavg_before_run": host.get("loadavg_before_run"),
                "loadavg_after_run": host.get("loadavg_after_run"),
                "toolchain_first_lines": {
                    name: record.get("first_line")
                    for name, record in toolchain_versions.items()
                },
                "candidate_provenance": provenance.get("candidate", {}).get(
                    "provenance"
                ),
                "candidate_metadata": provenance.get("candidate", {}).get(
                    "metadata"
                ),
                "reference_provenance": provenance.get("reference", {}).get(
                    "provenance"
                ),
                "all_checks_passed": provenance.get("all_checks_passed"),
            }
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            status["artifact_parse_error"] = str(exc)
            record_failure(
                failures,
                "host_baseline_status.parse",
                None,
                None,
                None,
                str(exc),
            )
    else:
        record_failure(
            failures,
            "host_baseline_status.missing",
            None,
            None,
            None,
            f"scoreboard artifact not found: {SCOREBOARD_ARTIFACT}",
        )
    if not status["artifact_sha256_matches"]:
        record_failure(
            failures,
            "host_baseline_status.sha256",
            None,
            None,
            None,
            f"scoreboard sha256 {status['observed_artifact_sha256']} != "
            f"{SCOREBOARD_SHA256}",
        )

    git_available = (repo_root / ".git").exists()
    if git_available:
        result = run_command(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            timeout=15.0,
        )
        if result.get("exit_code") == 0:
            status["repo_head_commit_at_run_time"] = result.get(
                "stdout", ""
            ).strip()
        branch_result = run_command(
            ["git", "-C", str(repo_root), "rev-parse", "--abbrev-ref", "HEAD"],
            timeout=15.0,
        )
        if branch_result.get("exit_code") == 0:
            status["repo_branch_at_run_time"] = branch_result.get(
                "stdout", ""
            ).strip()
        status_result = run_command(
            ["git", "-C", str(repo_root), "status", "--porcelain"],
            timeout=15.0,
        )
        if status_result.get("exit_code") == 0:
            porcelain = status_result.get("stdout", "")
            status["repo_worktree_status_at_run_time"] = porcelain
            status["repo_worktree_clean_at_run_time"] = porcelain.strip() == ""
    fields = status.get("recorded_artifact_fields") or {}
    candidate_provenance = fields.get("candidate_provenance") or {}
    candidate_metadata = fields.get("candidate_metadata") or {}
    checks = {
        "host_fields_present": bool(
            fields.get("kernel_release")
            and fields.get("loadavg_before_run")
            and fields.get("loadavg_after_run")
            and fields.get("toolchain_first_lines")
        ),
        "candidate_provenance_present": bool(candidate_provenance),
        "reference_provenance_present": bool(fields.get("reference_provenance")),
        "candidate_sha256_matches": bool(
            candidate_provenance.get("expected_sha256") == CANDIDATE_SHA256
            and candidate_metadata.get("sha256") == CANDIDATE_SHA256
            and candidate_provenance.get("sha256_matches_expected") is True
        ),
        "candidate_size_matches": bool(
            candidate_provenance.get("expected_size_bytes") == CANDIDATE_SIZE_BYTES
            and candidate_metadata.get("size_bytes") == CANDIDATE_SIZE_BYTES
            and candidate_provenance.get("size_matches_expected") is True
        ),
        "scoreboard_provenance_all_checks_passed": bool(
            fields.get("all_checks_passed") is True
        ),
    }
    status["checks"] = checks
    if not checks["host_fields_present"]:
        record_failure(
            failures,
            "host_baseline_status.fields",
            None,
            None,
            None,
            "scoreboard artifact is missing required host fields",
        )
    if not checks["candidate_provenance_present"]:
        record_failure(
            failures,
            "host_baseline_status.candidate_provenance",
            None,
            None,
            None,
            "scoreboard artifact is missing candidate provenance",
        )
    if not checks["reference_provenance_present"]:
        record_failure(
            failures,
            "host_baseline_status.reference_provenance",
            None,
            None,
            None,
            "scoreboard artifact is missing reference provenance",
        )
    if not checks["candidate_sha256_matches"]:
        record_failure(
            failures,
            "host_baseline_status.candidate_sha256",
            None,
            None,
            None,
            "scoreboard candidate sha256 "
            f"{candidate_provenance.get('expected_sha256')} / "
            f"{candidate_metadata.get('sha256')} does not match {CANDIDATE_SHA256}",
        )
    if not checks["candidate_size_matches"]:
        record_failure(
            failures,
            "host_baseline_status.candidate_size",
            None,
            None,
            None,
            "scoreboard candidate size "
            f"{candidate_provenance.get('expected_size_bytes')} / "
            f"{candidate_metadata.get('size_bytes')} does not match "
            f"{CANDIDATE_SIZE_BYTES}",
        )
    if not checks["scoreboard_provenance_all_checks_passed"]:
        record_failure(
            failures,
            "host_baseline_status.provenance",
            None,
            None,
            None,
            "scoreboard provenance all_checks_passed is not true",
        )
    status["satisfies_phase_2_host_baseline_refresh"] = bool(
        status["artifact_sha256_matches"] and all(checks.values())
    )
    if not status["satisfies_phase_2_host_baseline_refresh"]:
        record_failure(
            failures,
            "host_baseline_status.satisfied",
            None,
            None,
            None,
            "scoreboard does not satisfy the recorded Phase 2 host baseline "
            "refresh conditions",
        )
    return status


def collect_phase3_input(
    repo_root: Path,
    failures: list[dict],
) -> dict:
    scoreboard_path = repo_root / SCOREBOARD_ARTIFACT
    phase3 = {
        "finding_id": "F12",
        "source_artifact": SCOREBOARD_ARTIFACT,
        "source_artifact_sha256": None,
        "units": {
            "wall": "seconds",
            "parent_task_clock": "seconds",
            "parent_instructions": "count",
            "gnu_time_rss": "bytes",
        },
        "workloads": {},
        "context_workloads": {},
        "falsifier": (
            "A rerun under the recorded conditions with candidate export_json "
            "parent instructions and wall at or below the reference would "
            "refute the measured gap."
        ),
    }
    if not scoreboard_path.is_file():
        phase3["status"] = "unavailable"
        phase3["reason"] = "scoreboard artifact missing"
        return phase3
    phase3["source_artifact_sha256"] = sha256_file(scoreboard_path)
    try:
        payload = json.loads(scoreboard_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        phase3["status"] = "unavailable"
        phase3["reason"] = f"scoreboard parse failed: {exc}"
        record_failure(
            failures,
            "phase3_input.parse",
            "phase3",
            None,
            None,
            str(exc),
        )
        return phase3
    workloads = {
        workload.get("id"): workload
        for workload in payload.get("workloads", [])
        if isinstance(workload, dict)
    }

    def extract(workload_id: str) -> dict | None:
        workload = workloads.get(workload_id)
        if not workload:
            return None
        values = {}
        for tool in ("candidate", "reference"):
            block = workload.get(tool, {})
            wall = (
                (block.get("wall_time_and_total_cpu") or {})
                .get("summary", {})
                .get("wall_seconds", {})
                .get("mean")
            )
            pvc = (
                (block.get("parent_vs_child_cpu") or {})
                .get("summary", {})
            )
            task_clock = (pvc.get("parent_task_clock_seconds") or {}).get(
                "mean"
            )
            instructions = (pvc.get("parent_instructions") or {}).get("mean")
            rss = (
                (
                    (block.get("tool_only_peak_rss") or {}).get(
                        "gnu_time_summary"
                    )
                    or {}
                )
                .get("max_rss_bytes", {})
                .get("mean")
            )
            values[tool] = {
                "wall_mean_seconds": wall,
                "parent_task_clock_mean_seconds": task_clock,
                "parent_instructions_mean": instructions,
                "gnu_time_rss_mean_bytes": rss,
            }
        if any(
            values[tool]["wall_mean_seconds"] is None
            or values[tool]["parent_instructions_mean"] is None
            for tool in ("candidate", "reference")
        ):
            return None
        cand = values["candidate"]
        ref = values["reference"]
        delta_instructions = (
            cand["parent_instructions_mean"] - ref["parent_instructions_mean"]
        )
        delta_wall = cand["wall_mean_seconds"] - ref["wall_mean_seconds"]
        return {
            "candidate": cand,
            "reference": ref,
            "candidate_minus_reference": {
                "wall_mean_seconds": delta_wall,
                "wall_percent_of_reference_mean": (
                    delta_wall / ref["wall_mean_seconds"] * 100.0
                ),
                "parent_instructions_mean": delta_instructions,
                "parent_instructions_ratio": (
                    cand["parent_instructions_mean"]
                    / ref["parent_instructions_mean"]
                ),
                "parent_task_clock_mean_seconds": (
                    cand["parent_task_clock_mean_seconds"]
                    - ref["parent_task_clock_mean_seconds"]
                ),
                "gnu_time_rss_mean_bytes": (
                    cand["gnu_time_rss_mean_bytes"]
                    - ref["gnu_time_rss_mean_bytes"]
                ),
            },
        }

    for workload_id in ("export_json", "export_csv"):
        extracted = extract(workload_id)
        if extracted is None:
            phase3["workloads"][workload_id] = {
                "status": "unavailable",
                "reason": "workload summary fields missing from artifact",
            }
            record_failure(
                failures,
                "phase3_input.extract",
                "phase3",
                workload_id,
                None,
                "workload summary fields missing from scoreboard artifact",
            )
        else:
            phase3["workloads"][workload_id] = extracted
    for workload_id in (
        "direct_true_r20",
        "direct_sleep005_r10",
        "shell_sleep005_r10",
        "parameter_scan_r2",
        "export_markdown",
        "export_asciidoc",
        "export_orgmode",
    ):
        extracted = extract(workload_id)
        if extracted is not None:
            phase3["context_workloads"][workload_id] = extracted
    phase3["status"] = "measured"
    return phase3


def build_instrument_limits() -> list[dict]:
    return [
        {
            "instrument": "ref_timer calibration and external bracket",
            "measures": (
                "CLOCK_MONOTONIC wall span around posix_spawnp plus wait4 of "
                "the child, including spawn, exec, loader, child exit, and "
                "wait overhead."
            ),
            "cannot_see": [
                "Child-internal execution time separate from launch and wait.",
                "Kernel scheduling delay, timer slack, and wakeup latency as "
                "separate components.",
                "CPU frequency, cache, or governor state; none is changed.",
            ],
            "validity_conditions": [
                "Sleep or workload duration is far above spawn and wait "
                "overhead.",
                "Shared-host load is recorded; no affinity or frequency "
                "control is applied.",
            ],
        },
        {
            "instrument": "sleep_only_true helper self-span",
            "measures": (
                "CLOCK_MONOTONIC span bracketed immediately around "
                "clock_nanosleep(CLOCK_MONOTONIC) inside the helper child."
            ),
            "cannot_see": [
                "Process start, exec, loader, exit, and wait overhead.",
                "Kernel timer slack, sleep overshoot, and scheduler wakeup "
                "delay as separate components; they remain inside the span.",
            ],
            "validity_conditions": [
                "Nominal sleep is far above clock and process overhead.",
                "Shared-host load is recorded; scheduling delay can extend "
                "the span and is recorded in the sample dispersion.",
            ],
        },
        {
            "instrument": "tool-reported wall in direct and shell mode",
            "measures": (
                "Tool-reported child launch-to-wait span parsed from the JSON "
                "export summary time_wall_clock mean and per-run measurement "
                "values. The export is written after the measured runs."
            ),
            "cannot_see": [
                "Tool startup, reporting, and export writing; those occur "
                "outside the reported child span.",
                "Shell startup and wrapper overhead as a separate component in "
                "shell mode; each shell invocation runs the 50-launch shell "
                "calibration and the reported value uses calibrated shell "
                "startup subtraction.",
                "Internal child execution decomposed from spawn and wait.",
            ],
            "validity_conditions": [
                "Tool invocation exits 0 and writes a schema_version 2 JSON "
                "export with the requested run count and metric fields.",
                "Shared-host load is recorded; run-to-run variance and "
                "across-invocation variance are reported separately.",
                "The tool-reported wall is compared against both true "
                "definitions with their own overhead boundaries.",
            ],
        },
        {
            "instrument": "CPU-burn child and tool-reported CPU",
            "measures": (
                "Child self-measured getrusage(RUSAGE_SELF) ru_utime, ru_stime, "
                "and process CPU time after a user-space busy loop reaches "
                "0.2 s on CLOCK_PROCESS_CPUTIME_ID; tool-reported time_user "
                "and time_cpu parsed from JSON summary and per-run values; "
                "wrapper wait4 ru_utime and ru_stime cross-check on the same "
                "helper child."
            ),
            "cannot_see": [
                "External physical CPU-time standard independent of kernel CPU "
                "accounting; both true value and reported CPU derive from "
                "kernel CPU accounting.",
                "CPU frequency, contention, or scheduling placement as separate "
                "components; no affinity, governor, or frequency control is "
                "applied.",
                "Children of the helper; the helper is single-threaded and "
                "creates no child processes.",
            ],
            "validity_conditions": [
                "Burn target 0.2 s is far above kernel CPU accounting "
                "granularity (CLK_TCK and rusage tick quantization).",
                "Single-threaded user-space burn with no child processes.",
                "Truth row count equals the tool run count for each invocation; "
                "mismatches are recorded as failures.",
            ],
        },
        {
            "instrument": "allocation helper and tool-reported peak RSS",
            "measures": (
                "Known touched allocation size at 8 MiB and 32 MiB; helper "
                "allocates the requested size and writes one byte per page "
                "before exit; tool-reported memory_peak_resident parsed from "
                "JSON summary and per-run values; alloc 0 baseline through the "
                "same path; excess is raw minus paired baseline."
            ),
            "cannot_see": [
                "Peak RSS does not equal touched allocation bytes: it includes "
                "code, libraries, stack, heap metadata, page tables, and "
                "inherited parent pages.",
                "Values near the process or inherited-parent floor are not "
                "resolvable; allocating larger than the floor separates the "
                "allocation from the floor.",
                "The alloc 0 baseline is the tool parent's inherited floor "
                "when that floor exceeds the helper child's own baseline, so "
                "excess can understate the allocation by that floor "
                "difference.",
                "Memory pressure, swap, and transparent hugepage state; they "
                "are recorded but not controlled.",
            ],
            "validity_conditions": [
                "Allocation sizes 8 MiB and 32 MiB are clearly above the "
                "recorded process and inherited-parent floors.",
                "Every page is actually touched; helper truth rows confirm "
                "requested_bytes, page_size_bytes, touched_pages, and "
                "touched_region_bytes for every run.",
                "MemAvailable, SwapTotal, SwapFree, page size, and transparent "
                "hugepage state are recorded at run time.",
            ],
        },
        {
            "instrument": "external GNU time peak RSS cross-check",
            "measures": (
                "/usr/bin/time -o <report> -v <helper> alloc N <truth-file> "
                "parsed Maximum resident set size (kbytes) multiplied by 1024, "
                "with GNU time parent floor measured on /bin/true."
            ),
            "cannot_see": [
                "Exact touched allocation bytes; peak RSS still includes the "
                "helper's code, libraries, stack, heap metadata, and any "
                "inherited GNU time parent pages.",
                "A child peak below the GNU time parent floor; both sizes are "
                "above the measured floor.",
            ],
            "validity_conditions": [
                "GNU time report exit status is 0 and contains the maximum "
                "resident set size field.",
                "Baseline alloc 0 through the same GNU time path is measured "
                "for excess comparison.",
            ],
        },
        {
            "instrument": "wrapper wait4 peak RSS cross-check",
            "measures": (
                "Python os.posix_spawn plus os.wait4 on the helper child; "
                "ru_maxrss in KiB multiplied by 1024."
            ),
            "cannot_see": [
                "Allocations obscured by the Python wrapper's inherited-parent "
                "floor; raw ru_maxrss cannot go below the inherited floor.",
                "A valid excess subtraction when the child peak exceeds the "
                "floor because the child's own baseline replaces the floor in "
                "the raw peak; subtracting the floor biases the excess "
                "downward.",
            ],
            "validity_conditions": [
                "Recorded with its floor limit as a cross-check, not as the "
                "resolving allocation instrument; GNU time is the resolving "
                "external cross-check.",
            ],
        },
        {
            "instrument": "host, exports, and scope",
            "measures": (
                "Host kernel, OS, CPU, memory, libc, locale, load average "
                "before and after the run and per case, perf_event_paranoid, "
                "tool paths, toolchain versions, UTC timestamps, and command "
                "lines; provenance checks for candidate and pinned reference; "
                "JSON export schema_version 2 fields."
            ),
            "cannot_see": [
                "Governed CPU frequency, cache state, or host load from other "
                "processes; the host is shared and no system state is changed.",
                "macOS, Windows, or non-x86_64 behavior; no such result is "
                "claimed.",
                "Hardware counters or instruction counts; the script parses "
                "wall, CPU, and peak RSS metrics only.",
            ],
            "validity_conditions": [
                "Reference pin, clean checkout, size, sha256, stripped state, "
                "and version match the recorded values.",
                "Candidate size, sha256, and version match the recorded values.",
                "JSON export schema_version is 2 and the requested metrics and "
                "run counts are present; a schema mismatch is recorded as a "
                "failure and not silently substituted.",
            ],
        },
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Measure candidate and pinned-reference accuracy against known "
            "true values for sleep, CPU-burn, and known-allocation workloads."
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
        default="bench/accuracy-linux-x86_64.json",
        help=(
            "Evidence JSON output path (default: "
            "bench/accuracy-linux-x86_64.json)."
        ),
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=10,
        help="Tool runs per sleep invocation (default: 10).",
    )
    parser.add_argument(
        "--sleep-invocations",
        type=int,
        default=3,
        help="Repeated sleep tool invocations per tool and case (default: 3).",
    )
    parser.add_argument(
        "--ref-timer-warmup",
        type=int,
        default=2,
        help="Warmup runs for ref_timer and true-value brackets (default: 2).",
    )
    parser.add_argument(
        "--ref-timer-runs",
        type=int,
        default=20,
        help="Timed runs for ref_timer and true-value brackets (default: 20).",
    )
    parser.add_argument(
        "--burn-runs",
        type=int,
        default=5,
        help="Tool runs per CPU-burn invocation (default: 5).",
    )
    parser.add_argument(
        "--alloc-runs",
        type=int,
        default=5,
        help="Tool runs per allocation invocation (default: 5).",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=60.0,
        help="Per-invocation timeout in seconds (default: 60).",
    )
    parser.add_argument(
        "--temp-dir",
        default=None,
        help=(
            "Parent directory for the script-owned temporary directory; "
            "created there and removed on exit (default: system temp)."
        ),
    )
    parser.add_argument(
        "--max-total-seconds",
        type=float,
        default=600.0,
        help="Whole-run time budget in seconds (default: 600).",
    )
    args = parser.parse_args(argv)
    if args.samples < 1:
        parser.error("--samples must be at least 1")
    if args.sleep_invocations < 1:
        parser.error("--sleep-invocations must be at least 1")
    if args.ref_timer_warmup < 0:
        parser.error("--ref-timer-warmup must be non-negative")
    if args.ref_timer_runs < 2:
        parser.error("--ref-timer-runs must be at least 2")
    if args.burn_runs < 1:
        parser.error("--burn-runs must be at least 1")
    if args.alloc_runs < 1:
        parser.error("--alloc-runs must be at least 1")
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive")
    if args.max_total_seconds <= 0:
        parser.error("--max-total-seconds must be positive")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = Path(__file__).resolve().parent.parent
    start_utc = utc_now()
    start_monotonic = time.monotonic()
    deadline = start_monotonic + args.max_total_seconds
    failures: list[dict] = []
    abort_state = {"abort": False, "reason": None}
    original_environment = dict(os.environ)
    environment = build_effective_environment(original_environment)
    temporary_directory = None
    temporary_directory_removed = False
    exit_status = None
    host = collect_host()
    host["toolchain"] = collect_toolchain()
    host["locale"] = collect_locale_record(original_environment, environment)
    command_lines = host["command_lines"]

    evidence = {
        "schema": 1,
        "kind": "hyperfart-linux-x86_64-accuracy-suite",
        "harness": {
            "script": "bench/accuracy-linux-x86_64.py",
            "argv": [sys.executable, *sys.argv],
            "start_utc": start_utc,
            "end_utc": None,
            "duration_seconds": None,
            "parameters": {
                "candidate": args.candidate,
                "reference": args.reference,
                "output": args.output,
                "samples": args.samples,
                "sleep_invocations": args.sleep_invocations,
                "ref_timer_warmup": args.ref_timer_warmup,
                "ref_timer_runs": args.ref_timer_runs,
                "burn_runs": args.burn_runs,
                "alloc_runs": args.alloc_runs,
                "timeout_seconds": args.timeout_seconds,
                "temp_dir": args.temp_dir,
                "max_total_seconds": args.max_total_seconds,
            },
        },
        "host": host,
        "provenance": {},
        "calibration": {},
        "accuracy": {},
        "instrument_limits": build_instrument_limits(),
        "host_baseline_status": {},
        "phase3_input": {},
        "failures": failures,
        "aborted": False,
        "abort_reason": None,
        "temporary_directory": None,
        "temporary_directory_removed": False,
        "exit_status": None,
    }

    try:
        tmpdir = Path(
            tempfile.mkdtemp(prefix="hyperfart-accuracy-", dir=args.temp_dir)
        )
        temporary_directory = str(tmpdir)

        candidate_path = Path(args.candidate)
        reference_path = Path(args.reference)
        if not candidate_path.is_file() or not os.access(candidate_path, os.X_OK):
            record_failure(
                failures,
                "provenance",
                None,
                "candidate",
                None,
                f"candidate binary not found or not executable: {candidate_path}",
            )
            candidate = {
                "requested_path": str(candidate_path),
                "resolved_path": str(candidate_path),
                "size_bytes": 0,
                "sha256": "",
                "file_output": "",
                "file_exit_code": None,
                "stripped_state": "unknown",
                "version_output": "",
                "version_exit_code": None,
                "version_command": None,
            }
        else:
            candidate = describe_binary(candidate_path)
        if not reference_path.is_file() or not os.access(reference_path, os.X_OK):
            record_failure(
                failures,
                "provenance",
                None,
                "reference",
                None,
                f"reference binary not found or not executable: {reference_path}",
            )
            reference = {
                "requested_path": str(reference_path),
                "resolved_path": str(reference_path),
                "size_bytes": 0,
                "sha256": "",
                "file_output": "",
                "file_exit_code": None,
                "stripped_state": "unknown",
                "version_output": "",
                "version_exit_code": None,
                "version_command": None,
            }
        else:
            reference = describe_binary(reference_path)
        evidence["provenance"] = collect_provenance(
            args, candidate, reference, failures
        )
        evidence["host_baseline_status"] = collect_host_baseline_status(
            args, repo_root, candidate, failures
        )
        evidence["phase3_input"] = collect_phase3_input(repo_root, failures)

        ref_timer_source = repo_root / "bench" / "ref_timer.c"
        helper_source = repo_root / "bench" / "accuracy_helpers.c"
        ref_timer_binary = tmpdir / "ref_timer"
        helper_binary = tmpdir / "accuracy_helpers"
        compile_records = {}
        for name, source, binary in (
            ("ref_timer", ref_timer_source, ref_timer_binary),
            ("accuracy_helpers", helper_source, helper_binary),
        ):
            if not source.is_file():
                detail = f"source file missing: {source}"
                record_failure(
                    failures, "compile", name, "gcc", None, detail
                )
                compile_records[name] = {
                    "status": "unavailable",
                    "error": detail,
                    "source": str(source),
                    "source_sha256": None,
                    "compile_command": None,
                    "compile_exit_code": None,
                }
                continue
            compile_command = [
                "gcc",
                "-O2",
                "-Wall",
                "-Wextra",
                "-o",
                str(binary),
                str(source),
            ]
            command_lines.append(shlex.join(compile_command))
            result = run_command(compile_command, timeout=60.0)
            record = {
                "source": str(source.relative_to(repo_root)),
                "source_sha256": sha256_file(source),
                "compile_command": compile_command,
                "compile_command_string": shlex.join(compile_command),
                "compile_exit_code": result.get("exit_code"),
                "compile_stdout": result.get("stdout", ""),
                "compile_stderr": result.get("stderr", ""),
                "binary_path": str(binary),
            }
            if result.get("exit_code") != 0:
                detail = (
                    result.get("error")
                    or f"gcc exited with status {result.get('exit_code')}: "
                    f"{result.get('stderr', '').strip()}"
                )
                record_failure(
                    failures, "compile", name, "gcc", None, detail
                )
                record["status"] = "unavailable"
                record["error"] = detail
            else:
                record["status"] = "compiled"
            compile_records[name] = record
        calibration = {
            "ref_timer": {
                "source": "bench/ref_timer.c",
                "source_sha256": compile_records.get("ref_timer", {}).get(
                    "source_sha256"
                ),
                "compile": compile_records.get("ref_timer"),
                "description": (
                    "bench/ref_timer.c is compiled unchanged and run in "
                    "waitpid and wait4 modes. It brackets posix_spawnp plus "
                    "wait with clock_gettime(CLOCK_MONOTONIC), so each timed "
                    "sample includes spawn and wait overhead; this calibrates "
                    "external timer overhead for the sleep comparisons and "
                    "prints mean, min, and max over the recorded runs."
                ),
                "runs": {},
                "mode_differences": {},
            },
            "helper_compile": compile_records.get("accuracy_helpers"),
            "sleep_true_values": {},
        }
        if compile_records.get("ref_timer", {}).get("status") != "compiled":
            abort_state["abort"] = True
            abort_state["reason"] = (
                "ref_timer compile failed; calibration and accuracy cases "
                "cannot run"
            )
        if compile_records.get("accuracy_helpers", {}).get("status") != "compiled":
            abort_state["abort"] = True
            abort_state["reason"] = (
                "accuracy_helpers compile failed; calibration and accuracy "
                "cases cannot run"
            )
        if evidence["provenance"].get("all_checks_passed") is not True:
            abort_state["abort"] = True
            abort_state["reason"] = (
                "provenance checks failed; accuracy cases were not run"
            )

        sleep_path = shutil.which("sleep") or "/usr/bin/sleep"
        true_path = shutil.which("true") or "/bin/true"
        ref_timer_runs = {}
        if not abort_state["abort"]:
            for label, mode, child in (
                ("true_waitpid", "waitpid", [true_path]),
                ("true_wait4", "wait4", [true_path]),
                (
                    "sleep005_waitpid",
                    "waitpid",
                    [sleep_path, "0.05"],
                ),
                ("sleep005_wait4", "wait4", [sleep_path, "0.05"]),
            ):
                if time.monotonic() > deadline:
                    abort_state["abort"] = True
                    abort_state["reason"] = (
                        f"time budget reached before ref_timer {label}"
                    )
                    break
                command = [
                    str(ref_timer_binary),
                    mode,
                    str(args.ref_timer_warmup),
                    str(args.ref_timer_runs),
                    *child,
                ]
                command_lines.append(shlex.join(command))
                load_before = read_loadavg()
                started = utc_now()
                result = run_command(command, timeout=args.timeout_seconds)
                record = {
                    "label": label,
                    "mode": mode,
                    "warmup": args.ref_timer_warmup,
                    "runs": args.ref_timer_runs,
                    "command": command,
                    "command_string": shlex.join(command),
                    "start_utc": started,
                    "end_utc": utc_now(),
                    "loadavg_before": load_before,
                    "loadavg_after": read_loadavg(),
                    "exit_code": result.get("exit_code"),
                    "stdout": result.get("stdout", ""),
                    "stderr": result.get("stderr", ""),
                    "error": result.get("error"),
                    "parsed": None,
                    "parse_failure": None,
                }
                if result.get("exit_code") != 0:
                    detail = (
                        result.get("error")
                        or f"ref_timer exited with status "
                        f"{result.get('exit_code')}: "
                        f"{result.get('stderr', '').strip()}"
                    )
                    record["parse_failure"] = detail
                    record_failure(
                        failures,
                        "calibration.ref_timer",
                        label,
                        "ref_timer",
                        None,
                        detail,
                    )
                else:
                    try:
                        record["parsed"] = parse_ref_timer_stdout(
                            result.get("stdout", "")
                        )
                    except ValueError as exc:
                        record["parse_failure"] = str(exc)
                        record_failure(
                            failures,
                            "calibration.ref_timer.parse",
                            label,
                            "ref_timer",
                            None,
                            str(exc),
                        )
                ref_timer_runs[label] = record
            calibration["ref_timer"]["runs"] = ref_timer_runs
            differences = {}
            for child_key in ("true", "sleep005"):
                pid_record = ref_timer_runs.get(f"{child_key}_waitpid", {})
                w4_record = ref_timer_runs.get(f"{child_key}_wait4", {})
                pid_parsed = pid_record.get("parsed")
                w4_parsed = w4_record.get("parsed")
                if pid_parsed and w4_parsed:
                    differences[f"{child_key}_wait4_minus_waitpid"] = {
                        "mean_seconds": w4_parsed["mean"] - pid_parsed["mean"],
                        "min_seconds": w4_parsed["min"] - pid_parsed["min"],
                        "max_seconds": w4_parsed["max"] - pid_parsed["max"],
                        "waitpid": pid_parsed,
                        "wait4": w4_parsed,
                    }
                else:
                    differences[f"{child_key}_wait4_minus_waitpid"] = {
                        "status": "unavailable",
                        "reason": "waitpid or wait4 parsed result missing",
                    }
            calibration["ref_timer"]["mode_differences"] = differences

            calibration["sleep_true_values"] = measure_sleep_true_values(
                helper_binary,
                SLEEP_DURATIONS,
                args.ref_timer_warmup,
                args.ref_timer_runs,
                environment,
                deadline,
                failures,
                abort_state,
                command_lines,
            )

        sleep_cases = {"direct": {}, "shell": {}}
        burn_case = None
        allocations = None
        if not abort_state["abort"]:
            tools = {"candidate": candidate_path, "reference": reference_path}
            for mode in ("direct",):
                for duration in SLEEP_DURATIONS:
                    if abort_state["abort"] or time.monotonic() > deadline:
                        abort_state["abort"] = True
                        abort_state["reason"] = (
                            f"time budget reached before sleep {mode} {duration}"
                        )
                        break
                    true_values = calibration["sleep_true_values"].get(
                        duration, {}
                    )
                    case = {
                        "id": f"{mode}_sleep_{duration}",
                        "mode": mode,
                        "nominal_seconds": float(duration),
                        "command": f"sleep {duration}",
                        "tool_arguments_template": (
                            f"--style none --metrics {METRICS_LIST} "
                            f"--warmup 0 --runs {args.samples} "
                            "--export-json <json-file> 'sleep "
                            f"{duration}'"
                        ),
                        "true_value_definitions": {
                            "end_to_end_true": true_values.get(
                                "end_to_end_true", {}
                            ),
                            "sleep_only_true": true_values.get(
                                "sleep_only_true", {}
                            ),
                        },
                        "instrument": (
                            "Tool-reported wall mean and per-run wall samples "
                            "from schema_version 2 JSON exports; true values "
                            "from the external bracket and helper self-span "
                            "in calibration."
                        ),
                        "conditions_valid": [
                            "Sleep duration is relative to spawn, timer, and "
                            "scheduling overhead: 0.01 s is about 30x the "
                            "measured /bin/true bracket, 0.05 s and 0.25 s "
                            "are larger.",
                            "Shared-host load is recorded before and after "
                            "each case and the whole run.",
                            "Kernel timer slack and sleep overshoot are "
                            "included in both true-value definitions and in "
                            "the tool-reported wall.",
                            "Tool-reported wall covers the child launch and "
                            "wait span, not tool startup or report rendering; "
                            "JSON export writing occurs after the measured "
                            "runs.",
                        ],
                        "validity_conditions": [
                            "Sleep duration is relative to spawn, timer, and "
                            "scheduling overhead.",
                            "Shared-host load is recorded; no governor, "
                            "frequency, or affinity control is applied.",
                            "Kernel timer slack and sleep overshoot affect "
                            "both the sleep call and the launch-to-wait span.",
                            "Tool-reported wall excludes tool startup and "
                            "report rendering.",
                        ],
                        "loadavg_before": read_loadavg(),
                        "candidate": None,
                        "reference": None,
                    }
                    for tool_label, tool_path in (
                        ("candidate", candidate_path),
                        ("reference", reference_path),
                    ):
                        if abort_state["abort"] or time.monotonic() > deadline:
                            abort_state["abort"] = True
                            abort_state["reason"] = (
                                f"time budget reached during sleep {mode} "
                                f"{duration} {tool_label}"
                            )
                            break
                        result = run_sleep_tool_invocations(
                            tool_label,
                            tool_path,
                            mode,
                            duration,
                            args.sleep_invocations,
                            args.samples,
                            tmpdir,
                            environment,
                            args.timeout_seconds,
                            deadline,
                            failures,
                            abort_state,
                            command_lines,
                        )
                        add_sleep_errors(result, true_values)
                        case[tool_label] = result
                    case["loadavg_after"] = read_loadavg()
                    sleep_cases["direct"][duration] = case
            if not abort_state["abort"] and time.monotonic() <= deadline:
                duration = SHELL_SLEEP_DURATION
                true_values = calibration["sleep_true_values"].get(duration, {})
                case = {
                    "id": f"shell_sleep_{duration}",
                    "mode": "shell",
                    "nominal_seconds": float(duration),
                    "command": f"sleep {duration}",
                    "tool_arguments_template": (
                        f"-S --style none --metrics {METRICS_LIST} "
                        f"--warmup 0 --runs {args.samples} "
                        "--export-json <json-file> 'sleep "
                        f"{duration}'"
                    ),
                    "true_value_definitions": {
                        "end_to_end_true": true_values.get(
                            "end_to_end_true", {}
                        ),
                        "sleep_only_true": true_values.get(
                            "sleep_only_true", {}
                        ),
                    },
                    "instrument": (
                        "Tool-reported wall mean and per-run wall samples "
                        "from schema_version 2 JSON exports in shell mode (-S); "
                        "each shell-mode invocation runs the 50-launch shell "
                        "calibration and the reported value uses calibrated "
                        "shell startup subtraction. True values come from the "
                        "external bracket and helper self-span in calibration."
                    ),
                    "conditions_valid": [
                        "Shell mode adds a shell process layer and the "
                        "tool's shell startup calibration to each invocation; "
                        "the calibration launch cost is included in the "
                        "invocation wall and the reported wall uses the "
                        "calibrated shell startup subtraction.",
                        "Nominal 0.05 s sleep is far above spawn, shell, and "
                        "wait overhead in the direct bracket; the shell mode "
                        "reported wall is compared against the same direct "
                        "true definitions as required by the charter.",
                        "Shared-host load is recorded before and after each "
                        "case and the whole run.",
                        "Kernel timer slack and sleep overshoot affect both "
                        "the sleep call and the launch-to-wait span.",
                    ],
                    "validity_conditions": [
                        "Each shell-mode invocation runs the 50-launch shell "
                        "calibration; invocation wall includes that "
                        "calibration.",
                        "Sleep duration is relative to spawn, timer, and "
                        "scheduling overhead; shell mode has an extra process "
                        "layer.",
                        "Shared-host load is recorded; no governor, "
                        "frequency, or affinity control is applied.",
                        "Tool-reported wall excludes tool startup and report "
                        "rendering.",
                    ],
                    "loadavg_before": read_loadavg(),
                    "candidate": None,
                    "reference": None,
                }
                for tool_label, tool_path in (
                    ("candidate", candidate_path),
                    ("reference", reference_path),
                ):
                    if abort_state["abort"] or time.monotonic() > deadline:
                        abort_state["abort"] = True
                        abort_state["reason"] = (
                            f"time budget reached during shell sleep {duration} "
                            f"{tool_label}"
                        )
                        break
                    result = run_sleep_tool_invocations(
                        tool_label,
                        tool_path,
                        "shell",
                        duration,
                        args.sleep_invocations,
                        args.samples,
                        tmpdir,
                        environment,
                        args.timeout_seconds,
                        deadline,
                        failures,
                        abort_state,
                        command_lines,
                    )
                    add_sleep_errors(result, true_values)
                    case[tool_label] = result
                case["loadavg_after"] = read_loadavg()
                sleep_cases["shell"][duration] = case
        if not abort_state["abort"] and time.monotonic() <= deadline:
            burn_case = run_burn_case(
                {"candidate": candidate_path, "reference": reference_path},
                helper_binary,
                tmpdir,
                args,
                environment,
                deadline,
                failures,
                abort_state,
                command_lines,
            )
        else:
            abort_state["abort"] = True
            if abort_state["reason"] is None:
                abort_state["reason"] = (
                    "time budget reached before CPU-burn case"
                )
        if not abort_state["abort"] and time.monotonic() <= deadline:
            tools = {"candidate": candidate_path, "reference": reference_path}
            tool_alloc = {"candidate": {}, "reference": {}}
            for tool_label in ("candidate", "reference"):
                tool_path = tools[tool_label]
                for size_label, size_bytes in ALLOC_SIZES:
                    if abort_state["abort"] or time.monotonic() > deadline:
                        abort_state["abort"] = True
                        abort_state["reason"] = (
                            f"time budget reached before allocation "
                            f"{size_label} {tool_label}"
                        )
                        break
                    tool_alloc[tool_label][
                        size_label
                    ] = run_alloc_tool_size(
                        tool_label,
                        tool_path,
                        size_label,
                        size_bytes,
                        ALLOC_INVOCATIONS,
                        args.alloc_runs,
                        helper_binary,
                        tmpdir,
                        environment,
                        args.timeout_seconds,
                        deadline,
                        failures,
                        abort_state,
                        command_lines,
                    )
                for size_label, size_bytes in ALLOC_SIZES:
                    if size_label == "alloc_0":
                        continue
                    if (
                        size_label in tool_alloc[tool_label]
                        and "alloc_0" in tool_alloc[tool_label]
                    ):
                        add_alloc_excess(
                            tool_alloc[tool_label][size_label],
                            tool_alloc[tool_label]["alloc_0"],
                            size_bytes,
                        )
            alloc_cross_check = None
            if not abort_state["abort"] and time.monotonic() <= deadline:
                alloc_cross_check = measure_alloc_cross_checks(
                    helper_binary,
                    tmpdir,
                    environment,
                    deadline,
                    failures,
                    command_lines,
                )
            else:
                abort_state["abort"] = True
                if abort_state["reason"] is None:
                    abort_state["reason"] = (
                        "time budget reached before allocation cross-check"
                    )
            page_sizes = sorted(
                {
                    row.get("page_size_bytes")
                    for tool_label in ("candidate", "reference")
                    for size_label in tool_alloc[tool_label]
                    for invocation in tool_alloc[tool_label][size_label].get(
                        "invocations", []
                    )
                    for row in (invocation.get("truth_lines") or [])
                    if row.get("page_size_bytes") is not None
                }
            )
            conditions = [
                "Allocation sizes 8 MiB and 32 MiB are clearly above the "
                "recorded process and inherited-parent floors: the scoreboard "
                "records a GNU time parent floor of about 1.5 MB and wait4 "
                "inherited-parent floors of 29-31 MB, and this run's alloc 0 "
                "baselines are recorded per tool and per cross-check.",
                "Every page is touched by the helper; each truth row reports "
                "requested_bytes, page_size_bytes, touched_pages, and "
                "touched_region_bytes and the script asserts them against the "
                "requested size and system page size for every run.",
                "Available memory and swap state are recorded in the host "
                "memory_state; no memory pressure or swap control is applied.",
                "Page size and transparent_hugepage enabled/defrag state are "
                "recorded in host; the helper uses sysconf(_SC_PAGESIZE).",
                "Peak RSS includes code, libraries, stack, heap metadata, page "
                "tables, and inherited parent pages; values near the floor "
                "are not resolvable.",
                "The alloc 0 baseline through the same tool reports the tool "
                "parent's inherited floor when that floor exceeds the helper "
                "child's own resident set; excess can understate the "
                "allocation by that floor difference.",
                "Known touched allocation size in bytes is the true value; "
                "raw peak, baseline peak, excess (raw minus paired baseline), "
                "signed error (excess minus N), relative error percent, and "
                "variance are reported for candidate and reference.",
            ]
            allocations = {
                "id": "allocation_peak_rss",
                "true_value_definition": (
                    "Known touched allocation size N bytes: the helper "
                    "allocates N bytes with malloc and writes one byte per "
                    "4096-byte page (the recorded system page size) before "
                    "exiting 0; an alloc 0 helper runs through the same path "
                    "as the baseline."
                ),
                "instrument": (
                    "bench/accuracy_helpers.c alloc mode writes a truth row "
                    "per run; tool-reported memory_peak_resident is parsed "
                    "from schema_version 2 JSON summary and per-run values; "
                    "excess is raw peak minus paired alloc 0 baseline. GNU time "
                    "-v and Python wait4 direct helper measurements are "
                    "recorded as external cross-checks."
                ),
                "command_template": (
                    "<helper path> alloc <bytes> <truth-file>"
                ),
                "sizes_bytes": {
                    label: size_bytes for label, size_bytes in ALLOC_SIZES
                },
                "observed_helper_page_sizes_bytes": page_sizes,
                "conditions_valid": conditions,
                "validity_conditions": conditions,
                "start_utc": start_utc,
                "end_utc": utc_now(),
                "loadavg_before": read_loadavg(),
                "loadavg_after": read_loadavg(),
                "cross_check": alloc_cross_check,
                "candidate": tool_alloc.get("candidate"),
                "reference": tool_alloc.get("reference"),
            }
        else:
            abort_state["abort"] = True
            if abort_state["reason"] is None:
                abort_state["reason"] = (
                    "time budget reached before allocation case"
                )

        evidence["calibration"] = calibration
        evidence["accuracy"] = {
            "sleeps": sleep_cases,
            "cpu_burn": burn_case,
            "allocations": allocations,
        }

        # Structural assertions over the assembled artifact.
        required_top = (
            "harness",
            "host",
            "provenance",
            "calibration",
            "accuracy",
            "instrument_limits",
            "host_baseline_status",
            "phase3_input",
        )
        for key in required_top:
            if key not in evidence:
                record_failure(
                    failures,
                    "structure.top_level",
                    None,
                    None,
                    None,
                    f"missing top-level key {key}",
                )
        if evidence.get("provenance", {}).get("all_checks_passed") is not True:
            record_failure(
                failures,
                "structure.provenance",
                None,
                None,
                None,
                "provenance all_checks_passed is not true",
            )
        ref_timer_parsed = calibration.get("ref_timer", {}).get("runs", {})
        for label in (
            "true_waitpid",
            "true_wait4",
            "sleep005_waitpid",
            "sleep005_wait4",
        ):
            if not (ref_timer_parsed.get(label) or {}).get("parsed"):
                record_failure(
                    failures,
                    "structure.ref_timer",
                    label,
                    "ref_timer",
                    None,
                    "ref_timer parsed result missing",
                )
        for duration in SLEEP_DURATIONS:
            true_values = calibration.get("sleep_true_values", {}).get(
                duration
            )
            if not true_values:
                record_failure(
                    failures,
                    "structure.calibration.sleep_true",
                    f"sleep_{duration}",
                    None,
                    None,
                    "sleep true value block missing",
                )
                continue
            for true_name in ("end_to_end_true", "sleep_only_true"):
                block = true_values.get(true_name) or {}
                if block.get("status") != "measured" or not block.get(
                    "raw_samples"
                ):
                    record_failure(
                        failures,
                        "structure.calibration.sleep_true",
                        f"sleep_{duration}",
                        true_name,
                        None,
                        f"{true_name} missing measured raw samples",
                    )
            for mode in ("direct",):
                case = sleep_cases.get(mode, {}).get(duration)
                if not case:
                    record_failure(
                        failures,
                        "structure.sleep_case",
                        f"{mode}_sleep_{duration}",
                        None,
                        None,
                        "sleep accuracy case missing",
                    )
                    continue
                for tool_label in ("candidate", "reference"):
                    tool_block = case.get(tool_label) or {}
                    if (
                        tool_block.get("status") != "measured"
                        or not tool_block.get("reported_wall_mean_by_invocation")
                        or not tool_block.get("errors_against_true_values")
                    ):
                        record_failure(
                            failures,
                            "structure.sleep_case",
                            f"{mode}_sleep_{duration}",
                            tool_label,
                            None,
                            "sleep tool result missing measured values or "
                            "errors",
                        )
        shell_case = sleep_cases.get("shell", {}).get(SHELL_SLEEP_DURATION)
        if not shell_case:
            record_failure(
                failures,
                "structure.sleep_case",
                f"shell_sleep_{SHELL_SLEEP_DURATION}",
                None,
                None,
                "shell sleep accuracy case missing",
            )
        else:
            for tool_label in ("candidate", "reference"):
                tool_block = shell_case.get(tool_label) or {}
                if (
                    tool_block.get("status") != "measured"
                    or not tool_block.get("reported_wall_mean_by_invocation")
                    or not tool_block.get("errors_against_true_values")
                ):
                    record_failure(
                        failures,
                        "structure.sleep_case",
                        f"shell_sleep_{SHELL_SLEEP_DURATION}",
                        tool_label,
                        None,
                        "shell sleep tool result missing measured values or "
                        "errors",
                    )
        if not burn_case:
            record_failure(
                failures,
                "structure.cpu_burn",
                "cpu_burn",
                None,
                None,
                "CPU-burn case missing",
            )
        else:
            for tool_label in ("candidate", "reference"):
                block = burn_case.get(tool_label) or {}
                if block.get("status") != "measured" or not block.get("errors"):
                    record_failure(
                        failures,
                        "structure.cpu_burn",
                        "cpu_burn",
                        tool_label,
                        None,
                        "CPU-burn tool result missing measured errors",
                    )
        if not allocations:
            record_failure(
                failures,
                "structure.allocations",
                "allocation_peak_rss",
                None,
                None,
                "allocation case missing",
            )
        else:
            for tool_label in ("candidate", "reference"):
                tool_block = allocations.get(tool_label) or {}
                if (tool_block.get("alloc_0") or {}).get("status") != "measured":
                    record_failure(
                        failures,
                        "structure.allocations",
                        "allocation_peak_rss",
                        tool_label,
                        None,
                        "alloc 0 baseline missing or not measured",
                    )
                for size_label, _ in ALLOC_SIZES:
                    if size_label == "alloc_0":
                        continue
                    block = tool_block.get(size_label) or {}
                    excess = block.get("excess") or {}
                    if (
                        block.get("status") != "measured"
                        or excess.get("status") != "measured"
                        or excess.get("signed_error_bytes") is None
                    ):
                        record_failure(
                            failures,
                            "structure.allocations",
                            "allocation_peak_rss",
                            tool_label,
                            None,
                            f"{size_label} measurement or excess missing",
                        )
            cross = allocations.get("cross_check") or {}
            if ((cross.get("gnu_time") or {}).get("status")) != "measured":
                record_failure(
                    failures,
                    "structure.allocations.cross_check",
                    "allocation_peak_rss",
                    "time",
                    None,
                    "GNU time cross-check missing or not measured",
                )
        for key in ("artifact_sha256_matches", "satisfies_phase_2_host_baseline_refresh"):
            if evidence.get("host_baseline_status", {}).get(key) is not True:
                record_failure(
                    failures,
                    "structure.host_baseline_status",
                    None,
                    None,
                    None,
                    f"host_baseline_status.{key} is not true",
                )
        for workload_id in ("export_json", "export_csv"):
            block = evidence.get("phase3_input", {}).get("workloads", {}).get(
                workload_id
            )
            if not block or block.get("status") == "unavailable":
                record_failure(
                    failures,
                    "structure.phase3_input",
                    workload_id,
                    None,
                    None,
                    "Phase 3 input workload missing or unavailable",
                )
    finally:
        if temporary_directory is not None:
            tmpdir_path = Path(temporary_directory)
            if tmpdir_path.exists():
                shutil.rmtree(tmpdir_path, ignore_errors=True)
            temporary_directory_removed = not tmpdir_path.exists()
        host["loadavg_after_run"] = read_loadavg()
        end_monotonic = time.monotonic()
        duration = end_monotonic - start_monotonic
        if duration > args.max_total_seconds:
            record_failure(
                failures,
                "time_bound",
                None,
                None,
                None,
                f"run duration {duration:.3f} s exceeded max_total_seconds "
                f"{args.max_total_seconds}",
            )
        evidence["host"] = host
        evidence["host"]["command_lines_count"] = len(command_lines)
        evidence["temporary_directory"] = temporary_directory
        evidence["temporary_directory_removed"] = temporary_directory_removed
        evidence["aborted"] = bool(abort_state["abort"])
        evidence["abort_reason"] = abort_state["reason"]
        evidence["harness"]["end_utc"] = utc_now()
        evidence["harness"]["duration_seconds"] = duration
        exit_status = 1 if failures or evidence["aborted"] else 0
        evidence["exit_status"] = exit_status
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(evidence, indent=2, sort_keys=False) + "\n",
            encoding="utf-8",
        )
    return exit_status


if __name__ == "__main__":
    sys.exit(main())
