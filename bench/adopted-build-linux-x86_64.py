#!/usr/bin/env python3
"""Record adopted-build measurements for hyperfart and a pinned hyperfine 2.0.0.

The script builds and gates one named configuration at a time, then runs two
complete measurement passes with `bench/baseline-linux-x86_64.py` against the
production binary produced by the adopted Makefile link recipe.  Each state is
merged into the evidence JSON so bounded invocations can record one state at a
time without losing raw per-sample results.

The script uses only the Python 3 standard library and the recorded system
tools.  It does not modify production source, tests, CI, or historical bench
evidence.

Usage:
  python3 bench/adopted-build-linux-x86_64.py \
    --state O2 --passes 2 --output bench/adopted-build-linux-x86_64.json
  python3 bench/adopted-build-linux-x86_64.py \
    --state Os --passes 2 --output bench/adopted-build-linux-x86_64.json
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path


sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE_SCRIPT = REPO_ROOT / "bench" / "baseline-linux-x86_64.py"
DEFAULT_OUTPUT = REPO_ROOT / "bench" / "adopted-build-linux-x86_64.json"
DEFAULT_REFERENCE = "/tmp/hf-ref-impl/target/release/hyperfine"
BASELINE_COMMIT = "067bd36ea4903b8cf5422f1f48f25d69186c1baf"
REFERENCE_SHA256 = "81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf"
REFERENCE_SIZE_BYTES = 1390536
REFERENCE_VERSION = "hyperfine 2.0.0"
REFERENCE_PIN = "c5161524980522320c7d3425e714cc0965a869a5"
REFERENCE_BUILD_COMMAND = "cargo +1.99.1 build --release --locked"
REFERENCE_TOOLCHAIN = (
    "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
)
BASE_FLAGS = "-std=f2023 -Wall -Wextra -I src"

STATE_SPECS = {
    "default": {
        "flags": BASE_FLAGS,
        "override_fflags": True,
        "description": (
            "Pre-adoption warning-fixed default flags with production link "
            "stripping from the adopted Makefile."
        ),
    },
    "O2": {
        "flags": f"{BASE_FLAGS} -O2",
        "override_fflags": True,
        "description": (
            "Warning-fixed O2 flags with production link stripping from the "
            "adopted Makefile."
        ),
    },
    "Os": {
        "flags": f"{BASE_FLAGS} -Os",
        "override_fflags": False,
        "description": (
            "Adopted production configuration: Makefile FFLAGS with -Os and "
            "production-only link-time stripping."
        ),
    },
}
STATE_ORDER = ("default", "O2", "Os")
BUILD_TIMEOUT_SECONDS = 180.0
GATE_TIMEOUT_SECONDS = 300.0
MEASUREMENT_TIMEOUT_SECONDS = 360.0


class ExperimentError(RuntimeError):
    pass


def utc_now() -> str:
    return (
        datetime.datetime.now(datetime.timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def load_baseline_module():
    spec = importlib.util.spec_from_file_location(
        "hyperfart_baseline_measure_adopted", BASELINE_SCRIPT
    )
    if spec is None or spec.loader is None:
        raise ExperimentError(f"cannot load baseline script: {BASELINE_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_shell(command: str, timeout: float) -> dict:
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


def run_read_command(argv: list[str], timeout: float = 30.0) -> dict:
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
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "command": argv,
            "exit_code": None,
            "stdout": "",
            "stderr": "",
            "error": str(exc),
        }


def is_compiler_diagnostic(line: str) -> bool:
    if line.startswith("ok:"):
        return False
    if re.match(r"^[^:\n]+:\d+(?::\d+)?:\s*(?:Warning|Error):", line):
        return True
    if re.match(r"^\s*(?:Warning|Error):\s", line):
        return True
    if re.search(r"(?:^|[\s/])ld(?:\.\w+)?:\s*(?:warning|error):", line, re.I):
        return True
    return False


def extract_diagnostics(output: str) -> dict:
    lines = output.splitlines()
    warning_lines = []
    error_lines = []
    warning_indexes = []
    for index, line in enumerate(lines):
        if not is_compiler_diagnostic(line):
            continue
        if re.search(r"(?i)\bwarning:", line):
            warning_lines.append(line)
            warning_indexes.append(index)
        if re.search(r"(?i)\berror:", line):
            error_lines.append(line)
    ranges: list[tuple[int, int]] = []
    for index in warning_indexes:
        start = max(0, index - 8)
        end = min(len(lines), index + 4)
        if ranges and start <= ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], max(ranges[-1][1], end))
        else:
            ranges.append((start, end))
    warning_blocks = ["\n".join(lines[start:end]) for start, end in ranges]
    return {
        "warning_line_count": len(warning_lines),
        "warning_lines": warning_lines,
        "warning_blocks": warning_blocks,
        "warning_clean": len(warning_lines) == 0,
        "error_line_count": len(error_lines),
        "error_lines": error_lines,
        "error_clean": len(error_lines) == 0,
    }


def combine_output(result: dict) -> str:
    stdout = result.get("stdout", "")
    stderr = result.get("stderr", "")
    if stdout and stderr and not stdout.endswith("\n"):
        return stdout + "\n" + stderr
    return stdout + stderr


def describe_binary(path: Path, version_label: str, module) -> dict:
    record = module.describe_binary(path, version_label)
    record["stripped_state"] = module.parse_stripped_state(
        record.get("file_output", "")
    )
    return record


def describe_test_binaries(module) -> dict:
    records = []
    for path in sorted((REPO_ROOT / "bin").glob("test_*")):
        records.append(
            describe_binary(
                path, f"{path.name} --version not invoked", module
            )
        )
    return {
        "count": len(records),
        "all_unstripped": all(
            record["stripped_state"] == "not stripped" for record in records
        ),
        "binaries": records,
    }


def extract_link_command(output: str) -> str | None:
    lines = [
        line.strip()
        for line in output.splitlines()
        if " -o bin/hyperfart" in line and not line.strip().startswith("make")
    ]
    return lines[-1] if lines else None


def effective_makefile_variables(module, flags: str, override: bool) -> dict:
    text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    variables = {}
    for name in ("FC", "FFLAGS", "TEST_FFLAGS", "CC", "CFLAGS"):
        match = re.search(rf"^{name}\s*=\s*(.*)$", text, re.MULTILINE)
        if match:
            variables[name] = match.group(1).strip()
    default_fflags = variables.get("FFLAGS")
    link_recipe = None
    for line in text.splitlines():
        stripped = line.strip()
        if "$(APP_OBJS)" in stripped and "-o $@" in stripped:
            link_recipe = stripped
    return {
        "fc": variables.get("FC"),
        "cc": variables.get("CC"),
        "cflags": variables.get("CFLAGS"),
        "makefile_fflags": default_fflags,
        "makefile_test_fflags": variables.get("TEST_FFLAGS"),
        "effective_fflags": flags,
        "effective_test_fflags_expanded": f"{flags} -fcheck=all",
        "fflags_override_used": override,
        "production_link_recipe": link_recipe,
        "production_link_strip_flag_present": (
            "PRODUCTION_LDFLAGS" in (link_recipe or "")
        ),
        "notes": (
            "effective_fflags is the Makefile default for Os and the explicit "
            "FFLAGS override for the comparison states."
        ),
    }


def build_and_gate(state_name: str, spec: dict, module) -> dict:
    flags = spec["flags"]
    override = spec["override_fflags"]
    if override:
        flag_arg = f" FFLAGS={shlex.quote(flags)}"
        build_command = f"make clean && make build{flag_arg}"
        gate_command = (
            f"make clean && make build{flag_arg} && make test{flag_arg}"
        )
    else:
        build_command = "make clean && make build"
        gate_command = "make clean && make build && make test"

    build_result = run_shell(build_command, BUILD_TIMEOUT_SECONDS)
    build_output = combine_output(build_result)
    build_diagnostics = extract_diagnostics(build_output)
    binary_path = REPO_ROOT / "bin" / "hyperfart"
    build_record = {
        "state": state_name,
        "description": spec["description"],
        "flags": flags,
        "fflags_override_used": override,
        "build_command": build_command,
        "build_exit_code": build_result["exit_code"],
        "build_timed_out": build_result["timed_out"],
        "build_duration_seconds": build_result["duration_seconds"],
        "build_output": build_output,
        "build_output_sha256": hashlib.sha256(
            build_output.encode("utf-8")
        ).hexdigest(),
        "build_compiler_diagnostics": build_diagnostics,
        "link_command": extract_link_command(build_output),
        "build_binary": None,
        "gate": None,
        "gate_binary": None,
        "gate_binary_matches_build_binary": None,
    }
    if build_result["exit_code"] != 0 or not binary_path.is_file():
        build_record["build_failed"] = True
        return build_record
    build_binary = describe_binary(
        binary_path, f"{state_name} build binary --version", module
    )
    build_record["build_binary"] = build_binary
    if build_binary["stripped_state"] != "stripped":
        build_record["unexpected_stripped_state"] = build_binary["stripped_state"]

    gate_result = run_shell(gate_command, GATE_TIMEOUT_SECONDS)
    gate_output = combine_output(gate_result)
    gate_diagnostics = extract_diagnostics(gate_output)
    gate_lines = gate_output.splitlines()
    fcheck_lines = [
        line
        for line in gate_lines
        if "-fcheck=all" in line and " -c " in line
    ]
    expected_test_flags = f"{flags} -fcheck=all"
    gate_record = {
        "command": gate_command,
        "exit_code": gate_result["exit_code"],
        "timed_out": gate_result["timed_out"],
        "duration_seconds": gate_result["duration_seconds"],
        "output_sha256": hashlib.sha256(
            gate_output.encode("utf-8")
        ).hexdigest(),
        "output_line_count": len(gate_lines),
        "compiler_diagnostics": gate_diagnostics,
        "test_fflags_expected": expected_test_flags,
        "test_fflags_fcheck_lines": fcheck_lines[:3],
        "test_fflags_fcheck_expanded": any(
            expected_test_flags in line for line in fcheck_lines
        ),
        "test_output_tail": gate_lines[-12:],
        "tests_passed": gate_result["exit_code"] == 0
        and not gate_result["timed_out"],
    }
    build_record["gate"] = gate_record
    if gate_result["exit_code"] == 0 and binary_path.is_file():
        gate_binary = describe_binary(
            binary_path, f"{state_name} gate binary --version", module
        )
        build_record["gate_binary"] = gate_binary
        build_record["gate_binary_matches_build_binary"] = (
            gate_binary["size_bytes"] == build_binary["size_bytes"]
            and gate_binary["sha256"] == build_binary["sha256"]
        )
        build_record["gate_test_binaries"] = describe_test_binaries(module)
    return build_record


def run_measurement_pass(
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
            str(BASELINE_SCRIPT),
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
            REFERENCE_PIN,
            "--reference-build-command",
            REFERENCE_BUILD_COMMAND,
            "--reference-toolchain",
            REFERENCE_TOOLCHAIN,
            "--expected-reference-sha256",
            REFERENCE_SHA256,
            "--expected-reference-size",
            str(REFERENCE_SIZE_BYTES),
        ]
        started = time.monotonic()
        completed = subprocess.run(
            argv,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=MEASUREMENT_TIMEOUT_SECONDS,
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
        "variables": effective_makefile_variables(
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


def verify_reference(reference: str, module) -> dict:
    reference_path = Path(reference)
    if not reference_path.is_file() or not os.access(reference_path, os.X_OK):
        raise ExperimentError(f"reference binary missing or not executable: {reference}")
    record = describe_binary(reference_path, "reference --version", module)
    source_dir = reference_path.resolve().parents[2]
    commit_result = run_read_command(
        ["git", "-C", str(source_dir), "rev-parse", "HEAD"]
    )
    source_commit = commit_result.get("stdout", "").strip() or None
    checks = {
        "size_matches_expected": record["size_bytes"] == REFERENCE_SIZE_BYTES,
        "sha256_matches_expected": record["sha256"] == REFERENCE_SHA256,
        "version_matches_expected": record["version_output"] == REFERENCE_VERSION,
        "stripped_state_expected": record["stripped_state"] == "stripped",
        "source_commit_matches_pin": source_commit == REFERENCE_PIN,
    }
    record.update(
        {
            "reference_path": str(reference_path.resolve()),
            "source_checkout": str(source_dir),
            "source_commit": source_commit,
            "pin": REFERENCE_PIN,
            "build_command": REFERENCE_BUILD_COMMAND,
            "toolchain": REFERENCE_TOOLCHAIN,
            "checks": checks,
        }
    )
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise ExperimentError(
            f"reference verification failed: {', '.join(failed)}"
        )
    return record


def repository_provenance() -> dict:
    head = run_read_command(["git", "rev-parse", "HEAD"])
    branch = run_read_command(["git", "branch", "--show-current"])
    status = run_read_command(["git", "status", "--porcelain"])
    log = run_read_command(["git", "log", "--oneline", "-5"])
    makefile_path = REPO_ROOT / "Makefile"
    return {
        "head_commit": head.get("stdout", "").strip(),
        "branch": branch.get("stdout", "").strip(),
        "status_porcelain": status.get("stdout", "").splitlines(),
        "log_oneline": log.get("stdout", "").splitlines(),
        "baseline_commit": BASELINE_COMMIT,
        "makefile_path": str(makefile_path),
        "makefile_sha256": sha256_file(makefile_path),
    }


def initialize_evidence(args: argparse.Namespace, module) -> dict:
    reference = verify_reference(args.reference, module)
    return {
        "schema": 1,
        "kind": "hyperfart-adopted-build-linux-x86_64",
        "script": "bench/adopted-build-linux-x86_64.py",
        "created_utc": utc_now(),
        "repository_at_creation": repository_provenance(),
        "reference": reference,
        "host": module.collect_host(),
        "toolchain": module.collect_toolchain(),
        "state_order": [],
        "states": {},
        "invocations": [],
        "failures": [],
        "notes": [
            "Each state is built and gated from the working tree with the "
            "adopted Makefile, then measured in two complete passes with "
            "bench/baseline-linux-x86_64.py.",
            "Timed passes measure the stripped production binary produced by "
            "the Makefile link recipe; test binaries stay unstripped.",
            "Wall time includes Python spawn and wait overhead; wait4 CPU "
            "includes reaped child CPU; Linux ru_maxrss includes the "
            "inherited-parent floor. Peak RSS and tool-only CPU are not "
            "separated by this instrument.",
        ],
    }


def load_or_initialize(args: argparse.Namespace, module) -> dict:
    output_path = Path(args.output)
    if output_path.is_file():
        evidence = json.loads(output_path.read_text(encoding="utf-8"))
        if evidence.get("kind") != "hyperfart-adopted-build-linux-x86_64":
            raise ExperimentError(
                f"existing output has unexpected kind: {output_path}"
            )
        return evidence
    return initialize_evidence(args, module)


def record_unstripped_check(state_name: str, spec: dict, module) -> dict:
    flags = spec["flags"]
    command = (
        f"make clean && make build FFLAGS={shlex.quote(flags)} "
        "PRODUCTION_LDFLAGS="
    )
    result = run_shell(command, BUILD_TIMEOUT_SECONDS)
    output = combine_output(result)
    diagnostics = extract_diagnostics(output)
    binary_path = REPO_ROOT / "bin" / "hyperfart"
    record = {
        "state": state_name,
        "purpose": (
            "Record the equivalent unstripped binary for this state by "
            "clearing the production-only link strip variable."
        ),
        "command": command,
        "exit_code": result["exit_code"],
        "timed_out": result["timed_out"],
        "duration_seconds": result["duration_seconds"],
        "compiler_diagnostics": diagnostics,
        "output_sha256": hashlib.sha256(output.encode("utf-8")).hexdigest(),
        "binary": None,
    }
    if result["exit_code"] == 0 and binary_path.is_file():
        record["binary"] = describe_binary(
            binary_path, f"{state_name} unstripped check --version", module
        )
    return record


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build, gate, and measure adopted-build configurations for "
            "hyperfart against a pinned hyperfine 2.0.0 reference."
        )
    )
    parser.add_argument(
        "--state",
        choices=[*STATE_ORDER, "all"],
        default="all",
        help=(
            "Configuration to record. 'all' records O2 and Os, the required "
            "adopted-build comparison states; 'default' records the optional "
            "pre-adoption default-flags comparison."
        ),
    )
    parser.add_argument(
        "--passes",
        type=int,
        default=2,
        help="Complete baseline measurement passes per state (default: 2).",
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help=f"Evidence JSON path (default: {DEFAULT_OUTPUT}).",
    )
    parser.add_argument(
        "--reference",
        default=DEFAULT_REFERENCE,
        help=f"Reference binary path (default: {DEFAULT_REFERENCE}).",
    )
    parser.add_argument(
        "--samples", type=int, default=15, help="Timed samples per workload and tool."
    )
    parser.add_argument(
        "--warmup-invocations",
        type=int,
        default=2,
        help="Discarded warmup invocations per workload and tool.",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=30.0,
        help="Per-invocation timeout passed to the baseline script.",
    )
    parser.add_argument(
        "--max-total-seconds",
        type=float,
        default=300.0,
        help="Per-pass global time budget passed to the baseline script.",
    )
    parser.add_argument(
        "--no-unstripped-check",
        action="store_true",
        help="Skip the post-measurement unstripped build check.",
    )
    args = parser.parse_args(argv)
    if args.passes < 1:
        parser.error("--passes must be at least 1")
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
    module = load_baseline_module()
    evidence = load_or_initialize(args, module)
    output_path = Path(args.output)
    states = STATE_ORDER if args.state == "all" else (args.state,)
    failures = evidence.setdefault("failures", [])
    invocations = evidence.setdefault("invocations", [])
    exit_status = 0

    for state_name in states:
        spec = STATE_SPECS[state_name]
        invocation_record = {
            "state": state_name,
            "started_utc": utc_now(),
            "argv": [sys.executable, *sys.argv],
            "passes": args.passes,
            "repository": repository_provenance(),
            "reference": verify_reference(args.reference, module),
        }
        try:
            build_record = build_and_gate(state_name, spec, module)
            if build_record.get("build_failed"):
                raise ExperimentError(f"{state_name} build failed")
            gate = build_record.get("gate")
            if gate is None or not gate.get("tests_passed"):
                raise ExperimentError(f"{state_name} gate failed")
            if build_record["gate_binary"] is None:
                raise ExperimentError(f"{state_name} gate produced no binary")
            if build_record["gate_binary"]["stripped_state"] != "stripped":
                raise ExperimentError(
                    f"{state_name} production binary is not stripped: "
                    f"{build_record['gate_binary']['stripped_state']}"
                )
            if not build_record["gate"].get("test_fflags_fcheck_expanded"):
                raise ExperimentError(
                    f"{state_name} test compile did not use expected "
                    f"{build_record['gate']['test_fflags_expected']}"
                )
            test_binaries = build_record.get("gate_test_binaries")
            if not test_binaries or not test_binaries.get("all_unstripped"):
                raise ExperimentError(
                    f"{state_name} test binaries are not all unstripped"
                )
            if build_record["build_compiler_diagnostics"]["warning_line_count"]:
                raise ExperimentError(
                    f"{state_name} production build emitted warnings"
                )
            if build_record["gate"]["compiler_diagnostics"]["warning_line_count"]:
                raise ExperimentError(
                    f"{state_name} gate emitted compiler warnings"
                )
            pass_records = []
            for pass_index in range(1, args.passes + 1):
                pass_records.append(
                    run_measurement_pass(
                        state_name,
                        pass_index,
                        spec,
                        args,
                        module,
                        build_record,
                    )
                )
            unstripped_check = None
            if not args.no_unstripped_check:
                unstripped_check = record_unstripped_check(
                    state_name, spec, module
                )
            state_record = {
                "state": state_name,
                "spec": spec,
                "build_and_gate": build_record,
                "measurement_passes": pass_records,
                "unstripped_check": unstripped_check,
            }
            evidence["states"][state_name] = state_record
            if state_name not in evidence["state_order"]:
                evidence["state_order"].append(state_name)
        except ExperimentError as exc:
            failures.append(
                {
                    "state": state_name,
                    "failure_detail": str(exc),
                }
            )
            exit_status = 1
        invocation_record["completed_utc"] = utc_now()
        invocations.append(invocation_record)
        evidence["updated_utc"] = utc_now()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    if failures:
        sys.stderr.write(
            f"adopted-build: {len(failures)} failure(s); evidence written to "
            f"{output_path}\n"
        )
        return 1
    return exit_status


if __name__ == "__main__":
    sys.exit(main())
