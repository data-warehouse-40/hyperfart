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


def utc_now() -> str:
    return (
        datetime.datetime.now(datetime.timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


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


def describe_binary(path: Path, version_command: str) -> dict:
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
        "version_command": version_command,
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
        "resolved_tool_paths": {
            "time": shutil.which("time"),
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
        "exit_status": int(fields["exit_status"]),
    }


def collect_reference_provenance(args: argparse.Namespace, reference: dict) -> dict:
    reference_parents = Path(args.reference).resolve().parents
    source_dir = (
        reference_parents[2] if len(reference_parents) > 2 else reference_parents[-1]
    )
    source_commit = None
    git_available = (source_dir / ".git").exists()
    if git_available:
        git_result = run_command(["git", "-C", str(source_dir), "rev-parse", "HEAD"])
        if git_result.get("exit_code") == 0:
            source_commit = git_result.get("stdout", "").strip()
    cargo_profile = None
    cargo_toml = source_dir / "Cargo.toml"
    if cargo_toml.is_file():
        profile_lines = []
        in_release = False
        try:
            for line in cargo_toml.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped.startswith("[") and stripped.endswith("]"):
                    in_release = stripped == "[profile.release]"
                    continue
                if in_release and stripped and not stripped.startswith("#"):
                    profile_lines.append(stripped)
        except OSError:
            profile_lines = []
        cargo_profile = profile_lines
    version_matches = reference.get("version_output") == REFERENCE_VERSION
    return {
        "reference_path": reference.get("resolved_path"),
        "reference_version": reference.get("version_output"),
        "expected_version": REFERENCE_VERSION,
        "version_matches_expected": version_matches,
        "pin": args.reference_pin,
        "source_checkout": (
            str(source_dir) if git_available or cargo_toml.is_file() else None
        ),
        "source_commit": source_commit,
        "source_commit_matches_pin": (
            source_commit == args.reference_pin if source_commit is not None else None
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


def instrument_description(args: argparse.Namespace) -> dict:
    return {
        "external_cpu_instrument": (
            "time.monotonic_ns() before os.posix_spawn and after os.wait4; "
            "wait4 rusage ru_utime and ru_stime in seconds; Linux ru_maxrss "
            "in KiB converted to bytes. The same invocation writes a CSV file "
            "through the tool's --export-csv option and the script parses the "
            "single CSV row with csv.DictReader."
        ),
        "tool_process_rss_instrument": (
            f"{GNU_TIME_PATH} -o <temp-report> -v <tool> <same args>; the "
            "script parses Maximum resident set size (kbytes), Exit status, "
            "User time, System time, and Elapsed, then converts KiB to bytes. "
            "The second invocation uses a different temporary CSV path."
        ),
        "spawner_floor": (
            f"The {GNU_TIME_PATH} parent's own peak RSS floor is measured with "
            f"at least {MIN_SPAWNER_FLOOR_RUNS} runs of "
            f"{GNU_TIME_PATH} -o <temp-report> -v /bin/true before the "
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
        "direct_residual_label": RESIDUAL_LABEL,
        "shell_mode_tool_only_cpu_separable": False,
        "shell_mode_reason": SHELL_NON_SEPARABLE_REASON,
        "stdout_stderr_policy": (
            "Tool stdout and stderr are redirected to /dev/null in every "
            "measured invocation; tool console output is suppressed with "
            "--style none."
        ),
    }


def summarize(values: list[float | int | None]) -> dict:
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


def summarize_metrics(
    records: list[dict], metrics: dict[str, str], extractor=None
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


def run_bounded_invocation(
    argv: list[str],
    timeout_seconds: float,
    environment: dict[str, str],
    deadline: float,
) -> dict:
    """Spawn argv, redirect stdout/stderr to /dev/null, and reap with wait4."""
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

    wall_start_ns = time.monotonic_ns()
    devnull_fd = os.open(os.devnull, os.O_WRONLY)
    file_actions = [
        (os.POSIX_SPAWN_DUP2, devnull_fd, 1),
        (os.POSIX_SPAWN_DUP2, devnull_fd, 2),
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


def record_failure(
    failures: list[dict],
    block: str,
    tool: str,
    index: int,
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


def workload_argv(
    tool_path: Path,
    workload: dict,
    csv_path: Path | None,
) -> list[str]:
    args = list(workload["args"])
    # The final argument is the single positional command in each workload.
    command = args[-1:]
    leading = args[:-1]
    argv = [str(tool_path), "--style", "none", "--metrics", METRICS_LIST]
    argv.extend(leading)
    if csv_path is not None:
        argv.extend(["--export-csv", str(csv_path)])
    argv.extend(command)
    return argv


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


def order_for_index(index: int) -> list[str]:
    if index % 2 == 0:
        return ["candidate", "reference"]
    return ["reference", "candidate"]


def order_name(order: list[str]) -> str:
    return "candidate_first" if order[0] == "candidate" else "reference_first"


def run_workload(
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
            RESIDUAL_LABEL
            if workload["mode"] == "direct"
            else SHELL_NON_SEPARABLE_REASON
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
            external = run_bounded_invocation(
                workload_argv(tool_path, workload, external_csv),
                args.timeout_seconds,
                environment,
                deadline,
            )
            csv_report, csv_failure, _ = parse_csv_report(external_csv)
            external_record = dict(external)
            external_record.update(
                {
                    "csv_path": str(external_csv),
                    "reported_csv": csv_report,
                    "csv_parse_failure": csv_failure,
                }
            )
            if external["failure"]:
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
                if (
                    external.get("timed_out")
                    or external.get("spawn_error")
                    or external.get("wait_error")
                    or external.get("deadline_exceeded")
                ):
                    abort_state["abort"] = True
                    abort_state["reason"] = external["failure_detail"]
            if csv_failure is not None:
                record_failure(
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
                GNU_TIME_PATH,
                "-o",
                str(time_report),
                "-v",
                *workload_argv(tool_path, workload, time_csv),
            ]
            time_external = run_bounded_invocation(
                time_argv,
                args.timeout_seconds,
                environment,
                deadline,
            )
            time_parsed = None
            time_parse_failure = None
            if time_report.is_file():
                try:
                    time_parsed = parse_time_report(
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

            time_csv_report, time_csv_failure, _ = parse_csv_report(time_csv)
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
                record_failure(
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
                record_failure(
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
                record_failure(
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
                residual = make_direct_residual(
                    external, csv_report, workload["runs"]
                )
            elif workload["mode"] == "shell" and csv_report is not None:
                residual = make_shell_residual_record(external, csv_report)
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
            "external_wait4": summarize_metrics(
                records,
                EXTERNAL_METRICS,
                extractor=lambda record, metric: record[
                    "external_cpu_invocation"
                ].get(metric),
            ),
            "reported_csv_external_invocation": summarize_metrics(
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
            "tool_process_rss_invocation": summarize_metrics(
                records,
                {
                    **TOOL_PROCESS_METRICS,
                    "tool_reported_child_memory_peak_resident_mean": "B",
                },
                extractor=lambda record, metric: (
                    record["tool_process_rss_invocation"]["parsed_time_report"].get(
                        metric
                    )
                    if metric in TOOL_PROCESS_METRICS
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
            summaries["direct_cpu_residuals"] = summarize_metrics(
                records,
                DIRECT_RESIDUAL_METRICS,
                extractor=lambda record, metric: (
                    (record.get("direct_cpu_residual") or {}).get(metric)
                ),
            )
        else:
            summaries["direct_cpu_residuals"] = None
            summaries["shell_mode_reported_adjusted_cpu"] = summarize_metrics(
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
        default="/tmp/hf-ref-impl/target/release/hyperfine",
        help=(
            "Reference binary path (default: "
            "/tmp/hf-ref-impl/target/release/hyperfine)."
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
