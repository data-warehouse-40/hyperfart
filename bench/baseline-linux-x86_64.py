#!/usr/bin/env python3
"""Measured Linux x86_64 baseline for hyperfart and a pinned hyperfine 2.0.0.

The script records executable sizes for the unstripped candidate, a stripped
temporary copy of the candidate, and the stripped reference binary.  It runs
three bounded workloads through both tools with interleaved tool order and
records external tool-process wall time, user and system CPU time, and peak
resident set size from wait4 rusage.  A separate section runs the sleep
workload with --export-csv and records the values the tools report in their
CSV row.

The script uses only the Python 3 standard library plus the recorded system
tools (file, strip, and the compiler version commands).  It does not build or
modify the candidate binary.

Usage:
  python3 bench/baseline-linux-x86_64.py --output bench/baseline-linux-x86_64.json

Options:
  --candidate PATH          Candidate binary (default: ./bin/hyperfart).
  --reference PATH          Reference binary (default:
                            /tmp/hf-ref-impl/target/release/hyperfine).
  --output FILE             Evidence JSON path (required).
  --samples N               Timed invocations per workload and tool (default: 15).
  --warmup-invocations N    Discarded warmup invocations per workload and tool
                            (default: 2).
  --timeout-seconds SECONDS Per-invocation timeout (default: 30).
  --build-command TEXT      Build command recorded in the evidence.
  --build-gate-result TEXT  Build/test gate result recorded in the evidence.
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
DEFAULT_BUILD_COMMAND = "make clean && make build && make test"

WORKLOADS = [
    {
        "id": "direct_true_r20",
        "args": ["--warmup", "0", "--runs", "20", "true"],
        "description": "Direct mode, 20 runs of true, no warmup.",
    },
    {
        "id": "direct_sleep005_r10",
        "args": ["--warmup", "2", "--runs", "10", "sleep 0.05"],
        "description": (
            "Direct mode, 10 runs of a single positional command argument "
            "'sleep 0.05' with 2 warmups."
        ),
    },
    {
        "id": "shell_true_r20",
        "args": ["-S", "--warmup", "0", "--runs", "20", "true"],
        "description": "Shell mode (-S), 20 runs of true, no warmup.",
    },
]

METRICS = {
    "wall_seconds": "seconds",
    "user_seconds": "seconds",
    "system_seconds": "seconds",
    "peak_rss_bytes": "bytes",
}

CSV_OBSERVATION_ARGS = [
    "--warmup",
    "2",
    "--runs",
    "10",
    "--export-csv",
    "<temp-file>",
    "sleep 0.05",
]
CSV_OBSERVATION_FIELDS = [
    "time_wall_clock_mean",
    "time_wall_clock_stddev",
    "memory_peak_resident_mean",
    "memory_peak_resident_stddev",
]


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


def version_record(name: str, argv: list[str]) -> dict:
    result = run_command(argv)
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
    version = version_record("version", [str(resolved), "--version"])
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
        if line.startswith("model name"):
            if ":" in line:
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
        if line.startswith("cpu MHz"):
            if ":" in line:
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
    versions = {name: version_record(name, argv) for name, argv in commands.items()}
    return {
        "versions": versions,
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "full_version": sys.version,
            "executable": sys.executable,
        },
    }


def collect_build_records(args: argparse.Namespace) -> dict:
    repo_root = Path(__file__).resolve().parent.parent
    makefile_path = repo_root / "Makefile"
    record = {
        "script_runs_build": False,
        "build_command": args.build_command,
        "build_gate_result": args.build_gate_result,
        "makefile_path": str(makefile_path),
        "makefile_sha256": None,
        "variables": {},
        "c_compile_recipe": None,
        "link_recipe": None,
        "production_strip_recipe_present": None,
        "notes": (
            "The script does not invoke make or rebuild the binary. Build flags "
            "are read from the repository Makefile; the build command and gate "
            "result are recorded from the caller."
        ),
    }
    try:
        text = makefile_path.read_text(encoding="utf-8")
    except OSError as exc:
        record["error"] = str(exc)
        return record
    record["makefile_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    for name in ("FC", "FFLAGS", "TEST_FFLAGS", "CC", "CFLAGS"):
        match = re.search(rf"^{name}\s*=\s*(.*)$", text, re.MULTILINE)
        if match:
            record["variables"][name] = match.group(1).strip()
    recipe_lines = [
        line.strip() for line in text.splitlines() if line.startswith("\t")
    ]
    for recipe in recipe_lines:
        if (
            record["c_compile_recipe"] is None
            and "-Wall -Wextra -c $< -o $@" in recipe
        ):
            record["c_compile_recipe"] = recipe
        if record["link_recipe"] is None and "$(APP_OBJS)" in recipe and "-o $@" in recipe:
            record["link_recipe"] = recipe
    record["production_strip_recipe_present"] = any(
        re.search(r"(^|[;&|]\s*)strip(\s|$)", recipe) for recipe in recipe_lines
    )
    fflags = record["variables"].get("FFLAGS")
    test_fflags = record["variables"].get("TEST_FFLAGS")
    if fflags is not None and test_fflags is not None:
        record["variables"]["TEST_FFLAGS_expanded"] = test_fflags.replace(
            "$(FFLAGS)", fflags
        )
    return record


def collect_reference_provenance(args: argparse.Namespace, reference: dict) -> dict:
    reference_parents = Path(args.reference).resolve().parents
    source_dir = reference_parents[2] if len(reference_parents) > 2 else reference_parents[-1]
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
        "source_checkout": str(source_dir) if git_available or cargo_toml.is_file() else None,
        "source_commit": source_commit,
        "source_commit_matches_pin": (
            source_commit == args.reference_pin if source_commit is not None else None
        ),
        "build_command": args.reference_build_command,
        "rust_toolchain": args.reference_toolchain,
        "cargo_toml_release_profile_lines": cargo_profile,
        "expected_size_bytes": args.expected_reference_size,
        "expected_sha256": args.expected_reference_sha256,
        "size_matches_expected": reference.get("size_bytes") == args.expected_reference_size,
        "sha256_matches_expected": reference.get("sha256") == args.expected_reference_sha256,
    }


def instrument_description(args: argparse.Namespace) -> dict:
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


def summarize_invocations(invocations: list[dict]) -> dict:
    result = {}
    for metric, unit in METRICS.items():
        values = [invocation.get(metric) for invocation in invocations]
        summary = summarize(values)
        summary["unit"] = unit
        result[metric] = summary
    return result


def run_timed_invocation(
    tool_path: Path,
    workload_args: list[str],
    timeout_seconds: float,
    environment: dict[str, str],
    deadline: float,
) -> dict:
    argv = [str(tool_path), *workload_args]
    base = {
        "tool_path": str(tool_path),
        "argv": argv,
        "started_utc": utc_now(),
        "timed_out": False,
        "failure": False,
        "failure_detail": None,
    }
    now = time.monotonic()
    if now > deadline:
        base.update(
            {
                "wall_seconds": None,
                "wall_ns": None,
                "user_seconds": None,
                "system_seconds": None,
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
            str(tool_path),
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


def order_for_index(index: int) -> list[str]:
    if index % 2 == 0:
        return ["candidate", "reference"]
    return ["reference", "candidate"]


def order_name(order: list[str]) -> str:
    return "candidate_first" if order[0] == "candidate" else "reference_first"


def record_invocation_failure(
    failures: list[dict],
    block: str,
    tool: str,
    index: int,
    invocation: dict,
) -> None:
    failures.append(
        {
            "phase": block,
            "tool": tool,
            "index": index,
            "timed_out": invocation.get("timed_out"),
            "exit_code": invocation.get("exit_code"),
            "failure_detail": invocation.get("failure_detail"),
        }
    )


def run_workload(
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
            invocation = run_timed_invocation(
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
                record_invocation_failure(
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
            invocation = run_timed_invocation(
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
                record_invocation_failure(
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
        block["timed"]["summaries"][tool] = summarize_invocations(invocations)
    block["loadavg_after"] = read_loadavg()
    return block


def run_csv_observation(
    tools: dict[str, Path],
    tmpdir: Path,
    args: argparse.Namespace,
    environment: dict[str, str],
    deadline: float,
    failures: list[dict],
    abort_state: dict,
) -> dict:
    invocations_per_tool = 3
    block = {
        "workload_id": "direct_sleep005_r10",
        "base_args": ["--warmup", "2", "--runs", "10", "sleep 0.05"],
        "args_template": CSV_OBSERVATION_ARGS,
        "invocations_per_tool": invocations_per_tool,
        "order_policy": (
            "Alternating by invocation index: candidate-first on even indexes, "
            "reference-first on odd indexes."
        ),
        "note": (
            "Separate reported-measurement observation. These invocations run "
            "the tool with --export-csv to a temporary file and parse the CSV "
            "row with the csv module. Export-file work is included in the "
            "external tool-process measurements recorded here; these rows are "
            "not merged into the 15-sample external table."
        ),
        "loadavg_before": read_loadavg(),
        "order_sequence": [],
        "invocations": [],
        "failures": [],
        "aborted": False,
        "abort_reason": None,
    }

    for invocation_index in range(invocations_per_tool):
        if abort_state["abort"]:
            break
        order = order_for_index(invocation_index)
        block["order_sequence"].append(order)
        for position, tool in enumerate(order):
            if abort_state["abort"]:
                break
            csv_path = tmpdir / f"sleep005-{tool}-{invocation_index}.csv"
            workload_args = [
                "--warmup",
                "2",
                "--runs",
                "10",
                "--export-csv",
                str(csv_path),
                "sleep 0.05",
            ]
            external = run_timed_invocation(
                tools[tool],
                workload_args,
                args.timeout_seconds,
                environment,
                deadline,
            )
            record = {
                "invocation_index": invocation_index,
                "position_in_pair": position,
                "pair_order": order_name(order),
                "tool": tool,
                "csv_export_arg": str(csv_path),
                "external_process_measurement": external,
                "reported_csv": None,
                "parse_failure": None,
            }
            if external["failure"]:
                record_invocation_failure(
                    failures,
                    "csv_observation.tool",
                    tool,
                    invocation_index,
                    external,
                )
                block["failures"].append(
                    {
                        "tool": tool,
                        "invocation_index": invocation_index,
                        "failure_detail": external["failure_detail"],
                    }
                )
                if external.get("timed_out") or external.get("spawn_error") or external.get("wait_error") or external.get("deadline_exceeded"):
                    abort_state["abort"] = True
                    abort_state["reason"] = external["failure_detail"]
            if csv_path.is_file():
                try:
                    with csv_path.open("r", encoding="utf-8", newline="") as handle:
                        reader = csv.DictReader(handle)
                        rows = list(reader)
                        fieldnames = list(reader.fieldnames or [])
                    if len(rows) != 1:
                        raise ValueError(
                            f"expected 1 CSV data row, found {len(rows)}"
                        )
                    row = rows[0]
                    parsed = {}
                    for field in CSV_OBSERVATION_FIELDS:
                        raw = row.get(field)
                        if raw is None or raw == "":
                            parsed[field] = None
                        else:
                            parsed[field] = float(raw)
                    record["reported_csv"] = {
                        "csv_columns": fieldnames,
                        "time_wall_clock_unit": row.get("time_wall_clock_unit"),
                        "time_wall_clock_mean": parsed["time_wall_clock_mean"],
                        "time_wall_clock_stddev": parsed["time_wall_clock_stddev"],
                        "memory_peak_resident_unit": row.get(
                            "memory_peak_resident_unit"
                        ),
                        "memory_peak_resident_mean": parsed[
                            "memory_peak_resident_mean"
                        ],
                        "memory_peak_resident_stddev": parsed[
                            "memory_peak_resident_stddev"
                        ],
                        "raw_row": row,
                    }
                except (OSError, ValueError, csv.Error) as exc:
                    detail = f"CSV parse failed: {exc}"
                    record["parse_failure"] = detail
                    failures.append(
                        {
                            "phase": "csv_observation.parse",
                            "tool": tool,
                            "index": invocation_index,
                            "timed_out": None,
                            "exit_code": external.get("exit_code"),
                            "failure_detail": detail,
                        }
                    )
                    block["failures"].append(
                        {
                            "tool": tool,
                            "invocation_index": invocation_index,
                            "failure_detail": detail,
                        }
                    )
            else:
                detail = "CSV export file was not created"
                record["parse_failure"] = detail
                failures.append(
                    {
                        "phase": "csv_observation.parse",
                        "tool": tool,
                        "index": invocation_index,
                        "timed_out": None,
                        "exit_code": external.get("exit_code"),
                        "failure_detail": detail,
                    }
                )
                block["failures"].append(
                    {
                        "tool": tool,
                        "invocation_index": invocation_index,
                        "failure_detail": detail,
                    }
                )
            block["invocations"].append(record)

    if abort_state["abort"]:
        block["aborted"] = True
        block["abort_reason"] = abort_state["reason"]
    block["loadavg_after"] = read_loadavg()
    return block


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Record a measured Linux x86_64 baseline for hyperfart and a "
            "pinned hyperfine 2.0.0 reference binary."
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
        default=15,
        help="Timed invocations per workload and tool (default: 15).",
    )
    parser.add_argument(
        "--warmup-invocations",
        type=int,
        default=2,
        help="Discarded warmup invocations per workload and tool (default: 2).",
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
        "--build-command",
        default=DEFAULT_BUILD_COMMAND,
        help=f"Build command recorded in the evidence (default: {DEFAULT_BUILD_COMMAND}).",
    )
    parser.add_argument(
        "--build-gate-result",
        default="not supplied; the script does not run the build",
        help="Build and test gate result recorded in the evidence.",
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
    if args.warmup_invocations < 0:
        parser.error("--warmup-invocations must be non-negative")
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive")
    if args.max_total_seconds <= 0:
        parser.error("--max-total-seconds must be positive")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    start_utc = utc_now()
    start_monotonic = time.monotonic()
    failures: list[dict] = []

    candidate_path = Path(args.candidate)
    reference_path = Path(args.reference)
    evidence = {
        "schema": 1,
        "kind": "hyperfart-linux-x86_64-measurement-baseline",
        "run": {
            "start_utc": start_utc,
            "end_utc": None,
            "duration_seconds": None,
            "script": "bench/baseline-linux-x86_64.py",
            "argv": [sys.executable, *sys.argv],
            "parameters": {
                "candidate": args.candidate,
                "reference": args.reference,
                "output": args.output,
                "samples": args.samples,
                "warmup_invocations": args.warmup_invocations,
                "timeout_seconds": args.timeout_seconds,
                "max_total_seconds": args.max_total_seconds,
                "build_command": args.build_command,
                "build_gate_result": args.build_gate_result,
                "reference_pin": args.reference_pin,
                "reference_build_command": args.reference_build_command,
                "reference_toolchain": args.reference_toolchain,
                "expected_reference_sha256": args.expected_reference_sha256,
                "expected_reference_size": args.expected_reference_size,
            },
        },
        "host": collect_host(),
        "toolchain": collect_toolchain(),
        "build": collect_build_records(args),
        "instrument": instrument_description(args),
        "binaries": {},
        "reference_provenance": {},
        "workloads": [],
        "reported_csv_observation": None,
        "failures": failures,
        "aborted": False,
        "abort_reason": None,
        "exit_status": None,
    }

    workload_results: list[dict] = []
    csv_result = None

    with tempfile.TemporaryDirectory(prefix="hyperfart-baseline-") as tmp:
        tmpdir = Path(tmp)
        tmpdir_path = str(tmpdir)

        preflight_failed = False
        for label, path in (
            ("candidate", candidate_path),
            ("reference", reference_path),
        ):
            if not path.is_file() or not os.access(path, os.X_OK):
                detail = f"{label} binary not found or not executable: {path}"
                failures.append(
                    {
                        "phase": "preflight",
                        "tool": label,
                        "index": None,
                        "timed_out": None,
                        "exit_code": None,
                        "failure_detail": detail,
                    }
                )
                preflight_failed = True

        binaries = {}
        if candidate_path.is_file() and os.access(candidate_path, os.X_OK):
            candidate_record = describe_binary(candidate_path, "candidate --version")
            source_resolved = Path(candidate_record["resolved_path"])
            stripped_path = tmpdir / f"{source_resolved.name}.stripped"
            strip_record = {
                "copy_method": "shutil.copy2",
                "copy_source": str(source_resolved),
                "copy_destination": str(stripped_path),
                "temporary_directory": tmpdir_path,
                "strip_command": ["strip", "--strip-all", str(stripped_path)],
                "strip_command_string": shlex.join(
                    ["strip", "--strip-all", str(stripped_path)]
                ),
                "strip_version": evidence["toolchain"]["versions"]["strip"][
                    "first_line"
                ],
                "strip_exit_code": None,
                "strip_stdout": None,
                "strip_stderr": None,
                "size_bytes": None,
                "sha256": None,
                "file_output": None,
                "stripped_state": None,
                "version_output": None,
                "version_exit_code": None,
                "version_matches_unstripped": None,
                "removed_after_measurement": False,
            }
            try:
                shutil.copy2(source_resolved, stripped_path)
                strip_result = run_command(
                    ["strip", "--strip-all", str(stripped_path)], timeout=30.0
                )
                strip_record["strip_exit_code"] = strip_result.get("exit_code")
                strip_record["strip_stdout"] = strip_result.get("stdout", "")
                strip_record["strip_stderr"] = strip_result.get("stderr", "")
                if strip_result.get("error"):
                    failures.append(
                        {
                            "phase": "strip",
                            "tool": "candidate",
                            "index": None,
                            "timed_out": None,
                            "exit_code": strip_result.get("exit_code"),
                            "failure_detail": strip_result["error"],
                        }
                    )
                    preflight_failed = True
                elif strip_result.get("exit_code") != 0:
                    detail = (
                        f"strip --strip-all exited with status "
                        f"{strip_result.get('exit_code')}: "
                        f"{strip_result.get('stderr', '').strip()}"
                    )
                    failures.append(
                        {
                            "phase": "strip",
                            "tool": "candidate",
                            "index": None,
                            "timed_out": None,
                            "exit_code": strip_result.get("exit_code"),
                            "failure_detail": detail,
                        }
                    )
                    preflight_failed = True
                else:
                    stripped = describe_binary(
                        stripped_path, "stripped candidate --version"
                    )
                    strip_record.update(
                        {
                            "size_bytes": stripped["size_bytes"],
                            "sha256": stripped["sha256"],
                            "file_output": stripped["file_output"],
                            "stripped_state": stripped["stripped_state"],
                            "version_output": stripped["version_output"],
                            "version_exit_code": stripped["version_exit_code"],
                            "version_matches_unstripped": (
                                stripped["version_output"]
                                == candidate_record["version_output"]
                                and stripped["version_exit_code"]
                                == candidate_record["version_exit_code"]
                            ),
                        }
                    )
                    if not strip_record["version_matches_unstripped"]:
                        detail = (
                            "stripped copy --version differs from unstripped "
                            "candidate --version"
                        )
                        failures.append(
                            {
                                "phase": "strip.version",
                                "tool": "candidate",
                                "index": None,
                                "timed_out": None,
                                "exit_code": stripped["version_exit_code"],
                                "failure_detail": detail,
                            }
                        )
                        preflight_failed = True
            except OSError as exc:
                failures.append(
                    {
                        "phase": "strip",
                        "tool": "candidate",
                        "index": None,
                        "timed_out": None,
                        "exit_code": None,
                        "failure_detail": str(exc),
                    }
                )
                preflight_failed = True
            candidate_record["stripped_copy"] = strip_record
            binaries["candidate"] = candidate_record

        if reference_path.is_file() and os.access(reference_path, os.X_OK):
            reference_record = describe_binary(reference_path, "reference --version")
            binaries["reference"] = reference_record
            provenance = collect_reference_provenance(args, reference_record)
            evidence["reference_provenance"] = provenance
            if not provenance["size_matches_expected"]:
                failures.append(
                    {
                        "phase": "reference.provenance",
                        "tool": "reference",
                        "index": None,
                        "timed_out": None,
                        "exit_code": None,
                        "failure_detail": (
                            f"reference size {reference_record['size_bytes']} "
                            f"does not match expected {args.expected_reference_size}"
                        ),
                    }
                )
                preflight_failed = True
            if not provenance["sha256_matches_expected"]:
                failures.append(
                    {
                        "phase": "reference.provenance",
                        "tool": "reference",
                        "index": None,
                        "timed_out": None,
                        "exit_code": None,
                        "failure_detail": (
                            f"reference sha256 {reference_record['sha256']} "
                            f"does not match expected "
                            f"{args.expected_reference_sha256}"
                        ),
                    }
                )
                preflight_failed = True
            if not provenance["version_matches_expected"]:
                failures.append(
                    {
                        "phase": "reference.provenance",
                        "tool": "reference",
                        "index": None,
                        "timed_out": None,
                        "exit_code": None,
                        "failure_detail": (
                            f"reference version {reference_record['version_output']!r} "
                            f"does not match expected {REFERENCE_VERSION!r}"
                        ),
                    }
                )
                preflight_failed = True
            if reference_record["stripped_state"] != "stripped":
                failures.append(
                    {
                        "phase": "reference.provenance",
                        "tool": "reference",
                        "index": None,
                        "timed_out": None,
                        "exit_code": None,
                        "failure_detail": (
                            "reference binary stripped state is "
                            f"{reference_record['stripped_state']!r}, expected 'stripped'"
                        ),
                    }
                )
                preflight_failed = True
        evidence["binaries"] = binaries

        if preflight_failed:
            evidence["aborted"] = True
            evidence["abort_reason"] = "preflight or provenance verification failed"
        else:
            environment = dict(os.environ)
            deadline = start_monotonic + args.max_total_seconds
            tools = {
                "candidate": Path(binaries["candidate"]["resolved_path"]),
                "reference": Path(binaries["reference"]["resolved_path"]),
            }
            abort_state = {"abort": False, "reason": None}
            for workload in WORKLOADS:
                if abort_state["abort"]:
                    break
                workload_results.append(
                    run_workload(
                        workload,
                        tools,
                        args,
                        environment,
                        deadline,
                        failures,
                        abort_state,
                    )
                )
            if not abort_state["abort"]:
                csv_result = run_csv_observation(
                    tools,
                    tmpdir,
                    args,
                    environment,
                    deadline,
                    failures,
                    abort_state,
                )
            if abort_state["abort"]:
                evidence["aborted"] = True
                evidence["abort_reason"] = abort_state["reason"]
            evidence["workloads"] = workload_results
            evidence["reported_csv_observation"] = csv_result

    for candidate in evidence.get("binaries", {}).values():
        stripped = candidate.get("stripped_copy")
        if stripped:
            stripped["removed_after_measurement"] = not Path(
                stripped["copy_destination"]
            ).exists()
    evidence["temporary_directory"] = tmpdir_path
    evidence["temporary_directory_removed"] = not Path(tmpdir_path).exists()
    evidence["run"]["end_utc"] = utc_now()
    evidence["run"]["duration_seconds"] = time.monotonic() - start_monotonic
    evidence["exit_status"] = 1 if failures else 0

    output_path = Path(args.output)
    if output_path.parent and str(output_path.parent):
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    if failures:
        sys.stderr.write(
            f"baseline: {len(failures)} failure(s); evidence written to {output_path}\n"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
