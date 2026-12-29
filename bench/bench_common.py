"""Shared helpers for the Linux x86_64 bench measurement scripts."""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import shlex
import statistics
from pathlib import Path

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
