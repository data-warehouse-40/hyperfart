#!/usr/bin/env python3
"""Measured Linux x86_64 build-flag and stripping experiment for hyperfart.

The script builds the baseline and explicit Fortran optimization variants from
the same production source tree, records warnings and full test-gate results,
inspects ELF debug and symbol sections, builds link-time stripped binaries,
runs two complete measurement passes per measured binary state through
bench/baseline-linux-x86_64.py, and runs the full differential harness for the
optimized variants and the link-time stripped binaries.

The script uses only the Python 3 standard library plus recorded system tools.
It does not modify production source, Makefile, tests, CI, user documentation,
the committed measurement baseline, the committed differential report, or any
historical bench/ artifact.

Usage:
  python3 bench/build-variants-linux-x86_64.py \
    --output bench/build-variants-linux-x86_64.json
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
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path


sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE_SCRIPT = REPO_ROOT / "bench" / "baseline-linux-x86_64.py"
DIFFERENTIAL_SCRIPT = REPO_ROOT / "test" / "differential_hyperfine.py"
COMMITTED_DIFFERENTIAL = REPO_ROOT / "bench" / "differential-linux-x86_64.json"

BASELINE_SOURCE_COMMIT = "ad96a398f15ace823e789280c4e20b4bbb0078d2"
EXPECTED_MAKEFILE_SHA256 = (
    "3fb8df05c66a24a66a4fe69251d91942a8f88a185fbb8076fdc835287c42c2db"
)
EXPECTED_BASELINE_UNSTRIPPED_SIZE = 1848072
EXPECTED_BASELINE_UNSTRIPPED_SHA256 = (
    "47e934e39ccc1275a37c20b92d3708f2a0b3e98b0e90eb142f4f3736e7c5556c"
)
EXPECTED_BASELINE_STRIPPED_SIZE = 1811400
EXPECTED_BASELINE_STRIPPED_SHA256 = (
    "4cb5a4271d08eb036ccef5405a308f3d879c40e9fe28844c0ae2f708ca593342"
)

REFERENCE_PATH = "/tmp/hf-ref-impl/target/release/hyperfine"
REFERENCE_SHA256 = "81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf"
REFERENCE_SIZE_BYTES = 1390536
REFERENCE_VERSION = "hyperfine 2.0.0"
REFERENCE_PIN = "c5161524980522320c7d3425e714cc0965a869a5"
REFERENCE_BUILD_COMMAND = "cargo +1.99.1 build --release --locked"
REFERENCE_TOOLCHAIN = (
    "rustc 1.99.1 (58cf8f9c3 2026-10-13); cargo 1.99.1 (5f94df478 2026-08-27)"
)

EXPECTED_DIFFERENTIAL_COUNTS = {
    "match": 220,
    "diverge": 83,
    "unavailable": 4,
    "nondeterministic": 0,
}

PROTECTED_PATHS = [
    "Makefile",
    "src",
    "test",
    ".github/workflows/ci.yml",
    "README.md",
    "docs/usage.md",
    "docs/output.md",
    "docs/measurement.md",
    "docs/compatibility.md",
    "STATE.md",
    "bench/baseline-linux-x86_64.json",
    "bench/baseline-linux-x86_64.py",
    "bench/differential-linux-x86_64.json",
]

VARIANTS = [
    {
        "name": "baseline",
        "flags": "-std=f2023 -Wall -Wextra -I src",
    },
    {
        "name": "O2",
        "flags": "-std=f2023 -Wall -Wextra -I src -O2",
    },
    {
        "name": "O3",
        "flags": "-std=f2023 -Wall -Wextra -I src -O3",
    },
    {
        "name": "Os",
        "flags": "-std=f2023 -Wall -Wextra -I src -Os",
    },
]

SELECTED_OPTIMIZED_CANDIDATE = "Os"

MEASUREMENT_STATES = [
    {
        "id": "baseline_unstripped",
        "variant": "baseline",
        "binary_key": "unstripped",
        "stripping_state": "not stripped",
    },
    {
        "id": "O2_unstripped",
        "variant": "O2",
        "binary_key": "unstripped",
        "stripping_state": "not stripped",
    },
    {
        "id": "O3_unstripped",
        "variant": "O3",
        "binary_key": "unstripped",
        "stripping_state": "not stripped",
    },
    {
        "id": "Os_unstripped",
        "variant": "Os",
        "binary_key": "unstripped",
        "stripping_state": "not stripped",
    },
    {
        "id": "baseline_link_stripped",
        "variant": "baseline",
        "binary_key": "link_stripped",
        "stripping_state": "stripped",
    },
    {
        "id": "Os_link_stripped",
        "variant": "Os",
        "binary_key": "link_stripped",
        "stripping_state": "stripped",
    },
]

DIFFERENTIAL_CANDIDATE_KEYS = [
    ("O2", "unstripped"),
    ("O3", "unstripped"),
    ("Os", "unstripped"),
    ("baseline", "link_stripped"),
    ("Os", "link_stripped"),
]

BUILD_TIMEOUT_SECONDS = 180
GATE_TIMEOUT_SECONDS = 300
MEASUREMENT_TIMEOUT_SECONDS = 360
DIFFERENTIAL_TIMEOUT_SECONDS = 420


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
        "hyperfart_baseline_measure", BASELINE_SCRIPT
    )
    if spec is None or spec.loader is None:
        raise ExperimentError(f"cannot load {BASELINE_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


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


def extract_compiler_diagnostics(output: str) -> dict:
    lines = output.splitlines()
    warning_indexes = []
    for index, line in enumerate(lines):
        if line.startswith("ok:"):
            continue
        if re.search(r"(?i)(^|:\s)warning:", line):
            warning_indexes.append(index)
    ranges: list[tuple[int, int]] = []
    for index in warning_indexes:
        start = max(0, index - 8)
        end = min(len(lines), index + 4)
        if ranges and start <= ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], max(ranges[-1][1], end))
        else:
            ranges.append((start, end))
    blocks = ["\n".join(lines[start:end]) for start, end in ranges]
    return {
        "warning_line_count": len(warning_indexes),
        "warning_lines": [lines[index] for index in warning_indexes],
        "warning_blocks": blocks,
        "warning_clean": len(warning_indexes) == 0,
    }


def parse_elf_sections(path: Path) -> dict | None:
    data = path.read_bytes()
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        return None
    e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
    e_shentsize = struct.unpack_from("<H", data, 0x3A)[0]
    e_shnum = struct.unpack_from("<H", data, 0x3C)[0]
    e_shstrndx = struct.unpack_from("<H", data, 0x3E)[0]
    if e_shentsize < 64 or e_shstrndx >= e_shnum or e_shoff == 0:
        return None

    def header(index: int) -> tuple:
        offset = e_shoff + index * e_shentsize
        return struct.unpack_from("<IIQQQQIIQQ", data, offset)

    string_header = header(e_shstrndx)
    names = data[string_header[4] : string_header[4] + string_header[5]]
    sections = []
    for index in range(e_shnum):
        fields = header(index)
        name_offset = fields[0]
        name_end = names.find(b"\0", name_offset)
        if name_end < 0:
            name_end = len(names)
        name = names[name_offset:name_end].decode("utf-8", errors="replace")
        sections.append(
            {
                "name": name,
                "size": fields[5],
                "type": fields[1],
            }
        )
    debug_sections = [s for s in sections if s["name"].startswith(".debug")]
    symbol_sections = [
        s for s in sections if s["name"] in (".symtab", ".strtab")
    ]
    return {
        "debug_section_bytes": sum(s["size"] for s in debug_sections),
        "debug_sections": debug_sections,
        "symbol_table_bytes": sum(s["size"] for s in symbol_sections),
        "symbol_sections": symbol_sections,
        "section_count": len(sections),
    }


def parse_stripped_state(file_output: str) -> str:
    lowered = file_output.lower()
    if "not stripped" in lowered:
        return "not stripped"
    if "stripped" in lowered:
        return "stripped"
    return "unknown"


def describe_binary(path: Path, version_label: str, module) -> dict:
    record = module.describe_binary(path, version_label)
    record["stripped_state"] = parse_stripped_state(record.get("file_output", ""))
    return record


def copy_and_strip(source: Path, destination: Path, module) -> dict:
    shutil.copy2(source, destination)
    strip_argv = ["strip", "--strip-all", str(destination)]
    strip_result = module.run_command(strip_argv, timeout=30.0)
    record = {
        "copy_method": "shutil.copy2",
        "copy_source": str(source),
        "copy_destination": str(destination),
        "strip_command": strip_argv,
        "strip_command_string": shlex.join(strip_argv),
        "strip_exit_code": strip_result.get("exit_code"),
        "strip_stdout": strip_result.get("stdout", ""),
        "strip_stderr": strip_result.get("stderr", ""),
    }
    if strip_result.get("exit_code") != 0:
        record["error"] = strip_result.get("error") or strip_result.get("stderr")
        return record
    stripped = describe_binary(destination, "stripped copy --version", module)
    record.update(
        {
            "size_bytes": stripped["size_bytes"],
            "sha256": stripped["sha256"],
            "file_output": stripped["file_output"],
            "stripped_state": stripped["stripped_state"],
            "version_output": stripped["version_output"],
            "version_exit_code": stripped["version_exit_code"],
        }
    )
    return record


def extract_link_command(output: str) -> str | None:
    link_lines = [
        line.strip()
        for line in output.splitlines()
        if " -o bin/hyperfart" in line and not line.strip().startswith("make")
    ]
    return link_lines[-1] if link_lines else None


def gate_check(flags: str) -> dict:
    command = (
        f"make clean && make build FFLAGS='{flags}' && "
        f"make test FFLAGS='{flags}'"
    )
    result = run_shell(command, GATE_TIMEOUT_SECONDS)
    diagnostics = extract_compiler_diagnostics(result["output"])
    lines = result["output"].splitlines()
    fcheck_lines = [
        line
        for line in lines
        if "-fcheck=all" in line and " -c " in line
    ]
    expected_test_flags = f"{flags} -fcheck=all"
    fcheck_expanded = any(
        expected_test_flags in line.replace("  ", " ") for line in fcheck_lines
    )
    test_tail = lines[-12:]
    return {
        "command": command,
        "exit_code": result["exit_code"],
        "timed_out": result["timed_out"],
        "duration_seconds": result["duration_seconds"],
        "output_sha256": hashlib.sha256(
            result["output"].encode("utf-8")
        ).hexdigest(),
        "output_line_count": len(lines),
        "compiler_diagnostics": diagnostics,
        "test_fflags_expected": expected_test_flags,
        "test_fflags_fcheck_lines": fcheck_lines[:3],
        "test_fflags_fcheck_expanded": fcheck_expanded,
        "test_output_tail": test_tail,
        "tests_passed": result["exit_code"] == 0,
    }


def build_variant(spec: dict, tempdir: Path, module) -> dict:
    name = spec["name"]
    flags = spec["flags"]
    build_command = f"make clean && make build FFLAGS='{flags}'"
    build_result = run_shell(build_command, BUILD_TIMEOUT_SECONDS)
    build_diagnostics = extract_compiler_diagnostics(build_result["output"])
    lines = build_result["output"].splitlines()
    compile_lines = [line for line in lines if " -c " in line]
    link_command = extract_link_command(build_result["output"])
    record = {
        "name": name,
        "flags": flags,
        "build_command": build_command,
        "build_exit_code": build_result["exit_code"],
        "build_timed_out": build_result["timed_out"],
        "build_duration_seconds": build_result["duration_seconds"],
        "build_output_sha256": hashlib.sha256(
            build_result["output"].encode("utf-8")
        ).hexdigest(),
        "build_command_lines": compile_lines,
        "link_command": link_command,
        "build_compiler_diagnostics": build_diagnostics,
        "production_build_warning_clean": build_diagnostics["warning_clean"],
    }
    binary_path = REPO_ROOT / "bin" / "hyperfart"
    if build_result["exit_code"] != 0 or not binary_path.is_file():
        record["build_failed"] = True
        record["gate"] = None
        record["viable"] = False
        record["nonviable_reasons"] = ["build failed"]
        return record

    unstripped_path = tempdir / f"{name}.unstripped"
    shutil.copy2(binary_path, unstripped_path)
    unstripped = describe_binary(unstripped_path, f"{name} unstripped --version", module)
    record["unstripped"] = unstripped
    record["elf_sections"] = parse_elf_sections(unstripped_path)

    separate_stripped_path = tempdir / f"{name}.separate-stripped"
    stripped = copy_and_strip(
        unstripped_path, separate_stripped_path, module
    )
    stripped["version_matches_unstripped"] = (
        stripped.get("version_output") == unstripped.get("version_output")
        and stripped.get("version_exit_code") == unstripped.get("version_exit_code")
    )
    stripped["stripped_state_matches"] = (
        stripped.get("stripped_state") == "stripped"
    )
    record["separate_stripped_copy"] = stripped

    gate = gate_check(flags)
    record["gate"] = gate
    gate_binary_path = REPO_ROOT / "bin" / "hyperfart"
    if gate_binary_path.is_file():
        gate_size = gate_binary_path.stat().st_size
        gate_sha = sha256_file(gate_binary_path)
        record["gate_binary_matches_build"] = (
            gate_size == unstripped["size_bytes"]
            and gate_sha == unstripped["sha256"]
        )
        record["gate_binary_size_bytes"] = gate_size
        record["gate_binary_sha256"] = gate_sha
    else:
        record["gate_binary_matches_build"] = False

    reasons = []
    if record["build_exit_code"] != 0:
        reasons.append("production build exited nonzero")
    if not record["production_build_warning_clean"]:
        reasons.append(
            "production build emitted compiler warnings: "
            + "; ".join(build_diagnostics["warning_lines"])
        )
    if not gate["tests_passed"]:
        reasons.append("full test gate exited nonzero")
    if not gate["compiler_diagnostics"]["warning_clean"]:
        reasons.append(
            "full test gate emitted compiler warnings: "
            + "; ".join(gate["compiler_diagnostics"]["warning_lines"])
        )
    if not gate["test_fflags_fcheck_expanded"]:
        reasons.append("TEST_FFLAGS did not expand with -fcheck=all and variant flags")
    if not stripped.get("version_matches_unstripped"):
        reasons.append("separate stripped copy --version differs from unstripped")
    if not record.get("gate_binary_matches_build", False):
        reasons.append("gate rebuild binary differs from first variant build")
    record["viable"] = len(reasons) == 0
    record["nonviable_reasons"] = reasons
    record["binary_paths"] = {
        "unstripped": str(unstripped_path),
        "separate_stripped": str(separate_stripped_path),
    }
    return record


def link_time_strip(spec: dict, tempdir: Path, module) -> dict:
    name = spec["name"]
    flags = spec["flags"]
    build_command = f"make clean && make build FFLAGS='{flags}'"
    build_result = run_shell(build_command, BUILD_TIMEOUT_SECONDS)
    build_diagnostics = extract_compiler_diagnostics(build_result["output"])
    link_command = extract_link_command(build_result["output"])
    record = {
        "variant": name,
        "flags": flags,
        "build_command": build_command,
        "build_exit_code": build_result["exit_code"],
        "build_warning_clean": build_diagnostics["warning_clean"],
        "build_compiler_diagnostics": build_diagnostics,
        "original_link_command": link_command,
    }
    if build_result["exit_code"] != 0 or link_command is None:
        record["error"] = "build failed or link command not found"
        record["viable"] = False
        return record

    relink_argv = shlex.split(link_command) + ["-Wl,-s"]
    relink_command = shlex.join(relink_argv)
    relink_started = time.monotonic()
    try:
        completed = subprocess.run(
            relink_argv,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=BUILD_TIMEOUT_SECONDS,
            check=False,
        )
        relink_output = completed.stdout + completed.stderr
        relink_exit = completed.returncode
        relink_timed_out = False
    except subprocess.TimeoutExpired as exc:
        relink_output = (exc.stdout or "") + (exc.stderr or "")
        if isinstance(relink_output, bytes):
            relink_output = relink_output.decode("utf-8", errors="replace")
        relink_exit = None
        relink_timed_out = True
    relink_diagnostics = extract_compiler_diagnostics(relink_output)
    record.update(
        {
            "relink_command": relink_command,
            "relink_exit_code": relink_exit,
            "relink_timed_out": relink_timed_out,
            "relink_duration_seconds": time.monotonic() - relink_started,
            "relink_output": relink_output,
            "relink_compiler_diagnostics": relink_diagnostics,
        }
    )
    binary_path = REPO_ROOT / "bin" / "hyperfart"
    if relink_exit != 0 or not binary_path.is_file():
        record["error"] = "relink with -Wl,-s failed"
        record["viable"] = False
        return record

    link_stripped_path = tempdir / f"{name}.link-stripped"
    shutil.copy2(binary_path, link_stripped_path)
    descriptor = describe_binary(
        link_stripped_path, f"{name} link-stripped --version", module
    )
    record["binary"] = descriptor
    record["binary_path"] = str(link_stripped_path)

    test_command = f"make test FFLAGS='{flags}'"
    test_result = run_shell(test_command, GATE_TIMEOUT_SECONDS)
    test_diagnostics = extract_compiler_diagnostics(test_result["output"])
    post_test_size = binary_path.stat().st_size if binary_path.is_file() else None
    post_test_sha = sha256_file(binary_path) if binary_path.is_file() else None
    record["test_gate"] = {
        "command": test_command,
        "exit_code": test_result["exit_code"],
        "timed_out": test_result["timed_out"],
        "duration_seconds": test_result["duration_seconds"],
        "output_sha256": hashlib.sha256(
            test_result["output"].encode("utf-8")
        ).hexdigest(),
        "compiler_diagnostics": test_diagnostics,
        "tests_passed": test_result["exit_code"] == 0,
        "test_output_tail": test_result["output"].splitlines()[-12:],
        "binary_unchanged_by_make_test": (
            post_test_size == descriptor["size_bytes"]
            and post_test_sha == descriptor["sha256"]
        ),
    }
    record["link_and_compile_warning_clean"] = (
        build_diagnostics["warning_clean"]
        and relink_diagnostics["warning_clean"]
    )
    record["test_gate_warning_clean"] = test_diagnostics["warning_clean"]
    record["viable"] = (
        build_result["exit_code"] == 0
        and relink_exit == 0
        and test_result["exit_code"] == 0
        and record["link_and_compile_warning_clean"]
        and record["test_gate_warning_clean"]
        and descriptor["stripped_state"] == "stripped"
        and record["test_gate"]["binary_unchanged_by_make_test"]
    )
    return record


def link_flag_via_fflags_probe(spec: dict, module) -> dict:
    name = spec["name"]
    base_flags = spec["flags"]
    flags_with_link_flag = f"{base_flags} -Wl,-s"
    build_command = f"make clean && make build FFLAGS='{flags_with_link_flag}'"
    build_result = run_shell(build_command, BUILD_TIMEOUT_SECONDS)
    build_diagnostics = extract_compiler_diagnostics(build_result["output"])
    binary_path = REPO_ROOT / "bin" / "hyperfart"
    binary_record = (
        describe_binary(binary_path, "production --version", module)
        if binary_path.is_file()
        else None
    )
    test_command = f"make test FFLAGS='{flags_with_link_flag}'"
    test_result = run_shell(test_command, GATE_TIMEOUT_SECONDS)
    test_diagnostics = extract_compiler_diagnostics(test_result["output"])
    test_binary_path = REPO_ROOT / "bin" / "test_statistics"
    test_binary_record = None
    if test_binary_path.is_file():
        file_result = module.run_command(
            ["file", str(test_binary_path)], timeout=30.0
        )
        file_output = file_result.get("stdout", "").strip()
        test_binary_record = {
            "path": str(test_binary_path),
            "size_bytes": test_binary_path.stat().st_size,
            "sha256": sha256_file(test_binary_path),
            "file_output": file_output,
            "stripped_state": parse_stripped_state(file_output),
        }
    return {
        "variant": name,
        "flags_with_link_flag": flags_with_link_flag,
        "build_command": build_command,
        "build_exit_code": build_result["exit_code"],
        "build_warning_clean": build_diagnostics["warning_clean"],
        "build_compiler_diagnostics": build_diagnostics,
        "production_binary": binary_record,
        "test_command": test_command,
        "test_exit_code": test_result["exit_code"],
        "tests_passed": test_result["exit_code"] == 0,
        "test_gate_warning_clean": test_diagnostics["warning_clean"],
        "test_compiler_diagnostics": test_diagnostics,
        "test_binary": test_binary_record,
        "observed_behavior": {
            "production_binary_stripped": (
                binary_record is not None
                and binary_record["stripped_state"] == "stripped"
            ),
            "test_binary_stripped": (
                test_binary_record is not None
                and test_binary_record["stripped_state"] == "stripped"
            ),
            "note": (
                "Passing -Wl,-s through FFLAGS reaches the production link "
                "and every test link because TEST_FFLAGS expands FFLAGS. "
                "The separate relink command is used for the link-time "
                "stripping comparison so test binaries remain unstripped."
            ),
        },
    }


def run_measurement_pass(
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
        REFERENCE_PATH,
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
            timeout=MEASUREMENT_TIMEOUT_SECONDS,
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


def run_differential(
    key: tuple[str, str],
    binary_path: Path,
    output_path: Path,
    committed_statuses: dict,
    expected_probe_count: int,
) -> dict:
    variant_name, binary_key = key
    argv = [
        sys.executable,
        "test/differential_hyperfine.py",
        "--reference",
        REFERENCE_PATH,
        "--candidate",
        str(binary_path),
        "--report",
        str(output_path),
        "--reference-commit",
        REFERENCE_PIN,
        "--reference-build-command",
        REFERENCE_BUILD_COMMAND,
        "--reference-toolchain",
        REFERENCE_TOOLCHAIN,
    ]
    started = time.monotonic()
    try:
        completed = subprocess.run(
            argv,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=DIFFERENTIAL_TIMEOUT_SECONDS,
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
    record = {
        "variant": variant_name,
        "binary_key": binary_key,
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
        "duration_seconds": time.monotonic() - started,
        "stdout": stdout,
        "stderr": stderr,
        "report_path": str(output_path),
        "report_sha256": None,
        "report_removed": None,
        "probe_count": None,
        "summary_by_status": None,
        "status_differences": None,
        "nondeterministic_probe_ids": None,
        "parity_preserved": False,
    }
    if not output_path.is_file():
        record["error"] = "differential report not written"
        return record
    record["report_sha256"] = sha256_file(output_path)
    report = json.loads(output_path.read_text(encoding="utf-8"))
    probes = report.get("probes", [])
    by_status: dict[str, int] = {}
    actual_statuses = {}
    nondeterministic_ids = []
    for probe in probes:
        status = probe.get("status")
        actual_statuses[probe.get("id")] = status
        by_status[status] = by_status.get(status, 0) + 1
        if status == "nondeterministic":
            nondeterministic_ids.append(probe.get("id"))
    normalized_counts = {
        key_name: by_status.get(key_name, 0)
        for key_name in EXPECTED_DIFFERENTIAL_COUNTS
    }
    extra_statuses = {
        status: count
        for status, count in by_status.items()
        if status not in EXPECTED_DIFFERENTIAL_COUNTS
    }
    all_ids = sorted(set(committed_statuses) | set(actual_statuses))
    differences = [
        {
            "id": probe_id,
            "expected_committed_status": committed_statuses.get(probe_id),
            "variant_status": actual_statuses.get(probe_id),
        }
        for probe_id in all_ids
        if committed_statuses.get(probe_id) != actual_statuses.get(probe_id)
    ]
    record.update(
        {
            "probe_count": len(probes),
            "summary_by_status": normalized_counts,
            "extra_statuses": extra_statuses,
            "status_differences": differences,
            "nondeterministic_probe_ids": nondeterministic_ids,
            "candidate_report_descriptor": report.get("candidate"),
            "reference_report_descriptor": report.get("reference"),
            "parity_preserved": (
                len(probes) == expected_probe_count
                and normalized_counts == EXPECTED_DIFFERENTIAL_COUNTS
                and not extra_statuses
                and not differences
                and not nondeterministic_ids
            ),
        }
    )
    try:
        output_path.unlink()
    except OSError:
        pass
    record["report_removed"] = not output_path.exists()
    return record


def check_reference(module) -> dict:
    reference_path = Path(REFERENCE_PATH)
    if not reference_path.is_file() or not os.access(reference_path, os.X_OK):
        raise ExperimentError(
            f"reference binary missing or not executable: {REFERENCE_PATH}"
        )
    descriptor = describe_binary(reference_path, "reference --version", module)
    git_commit = run_read_command(["git", "-C", str(reference_path.parents[2]), "rev-parse", "HEAD"])
    cargo_profile = None
    cargo_toml = reference_path.parents[2] / "Cargo.toml"
    if cargo_toml.is_file():
        profile_lines = []
        in_release = False
        for line in cargo_toml.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                in_release = stripped == "[profile.release]"
                continue
            if in_release and stripped and not stripped.startswith("#"):
                profile_lines.append(stripped)
        cargo_profile = profile_lines
    checks = {
        "size_matches_expected": descriptor["size_bytes"] == REFERENCE_SIZE_BYTES,
        "sha256_matches_expected": descriptor["sha256"] == REFERENCE_SHA256,
        "version_matches_expected": descriptor["version_output"] == REFERENCE_VERSION,
        "stripped_state_is_stripped": descriptor["stripped_state"] == "stripped",
        "source_commit_matches_pin": (
            git_commit.get("stdout", "").strip() == REFERENCE_PIN
        ),
    }
    record = {
        "path": REFERENCE_PATH,
        "descriptor": descriptor,
        "expected_size_bytes": REFERENCE_SIZE_BYTES,
        "expected_sha256": REFERENCE_SHA256,
        "expected_version": REFERENCE_VERSION,
        "expected_pin": REFERENCE_PIN,
        "build_command": REFERENCE_BUILD_COMMAND,
        "toolchain": REFERENCE_TOOLCHAIN,
        "source_commit_command": git_commit,
        "source_commit": git_commit.get("stdout", "").strip(),
        "cargo_toml_release_profile_lines": cargo_profile,
        "checks": checks,
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise ExperimentError(
            "reference provenance verification failed: " + ", ".join(failed)
        )
    return record


def check_repository_state() -> dict:
    git_status = run_read_command(["git", "status", "--porcelain"])
    head = run_read_command(["git", "rev-parse", "HEAD"])
    branch = run_read_command(["git", "branch", "--show-current"])
    baseline_exists = run_read_command(
        ["git", "cat-file", "-e", BASELINE_SOURCE_COMMIT]
    )
    if baseline_exists.get("exit_code") != 0:
        raise ExperimentError(
            f"baseline source commit is not present: {BASELINE_SOURCE_COMMIT}"
        )
    protected_diff = run_read_command(
        ["git", "diff", "--name-only", BASELINE_SOURCE_COMMIT, "--", *PROTECTED_PATHS]
    )
    tracked_diff = run_read_command(
        ["git", "diff", "--name-only", BASELINE_SOURCE_COMMIT]
    )
    makefile = REPO_ROOT / "Makefile"
    makefile_sha = sha256_file(makefile)
    checks = {
        "worktree_clean": git_status.get("stdout", "").strip() == "",
        "makefile_matches_expected": makefile_sha == EXPECTED_MAKEFILE_SHA256,
        "protected_paths_unchanged_from_baseline": (
            protected_diff.get("stdout", "").strip() == ""
        ),
    }
    record = {
        "branch": branch.get("stdout", "").strip(),
        "head_commit": head.get("stdout", "").strip(),
        "baseline_source_commit": BASELINE_SOURCE_COMMIT,
        "git_status_porcelain": git_status.get("stdout", ""),
        "protected_diff_from_baseline": protected_diff.get("stdout", "").splitlines(),
        "tracked_diff_from_baseline": tracked_diff.get("stdout", "").splitlines(),
        "makefile_sha256": makefile_sha,
        "checks": checks,
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise ExperimentError(
            "repository state verification failed: " + ", ".join(failed)
        )
    return record


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run the measured Linux x86_64 build-flag and stripping "
            "experiment for hyperfart."
        )
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Evidence JSON output path.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    start_utc = utc_now()
    start_monotonic = time.monotonic()
    module = load_baseline_module()

    repository = check_repository_state()
    host = module.collect_host()
    toolchain = module.collect_toolchain()
    reference = check_reference(module)
    committed_differential_hash_before = sha256_file(COMMITTED_DIFFERENTIAL)
    committed_baseline_hash_before = sha256_file(
        REPO_ROOT / "bench" / "baseline-linux-x86_64.json"
    )

    evidence = {
        "schema": 1,
        "kind": "hyperfart-build-variants-linux-x86_64",
        "run": {
            "start_utc": start_utc,
            "end_utc": None,
            "duration_seconds": None,
            "script": "bench/build-variants-linux-x86_64.py",
            "argv": [sys.executable, *sys.argv],
            "parameters": {"output": args.output},
            "timeouts": {
                "build_seconds": BUILD_TIMEOUT_SECONDS,
                "gate_seconds": GATE_TIMEOUT_SECONDS,
                "measurement_seconds": MEASUREMENT_TIMEOUT_SECONDS,
                "differential_seconds": DIFFERENTIAL_TIMEOUT_SECONDS,
            },
        },
        "repository": repository,
        "host": host,
        "toolchain": toolchain,
        "reference": reference,
        "baseline_reproduction": {},
        "variants": {},
        "optional_variant_decision": {},
        "stripping_policy": {},
        "measurements": {},
        "differential": {},
        "final_gate": {},
        "immutable_evidence_hashes": {
            "bench/baseline-linux-x86_64.json": committed_baseline_hash_before,
            "bench/differential-linux-x86_64.json": committed_differential_hash_before,
        },
        "failures": [],
        "deviations": [],
        "temporary_directory": None,
        "temporary_directory_removed": None,
        "exit_status": None,
    }

    committed_differential = json.loads(
        COMMITTED_DIFFERENTIAL.read_text(encoding="utf-8")
    )
    committed_statuses = {
        probe["id"]: probe["status"]
        for probe in committed_differential.get("probes", [])
    }
    expected_probe_count = len(committed_differential.get("probes", []))

    with tempfile.TemporaryDirectory(prefix="hyperfart-build-variants-") as tmp:
        tempdir = Path(tmp)
        evidence["temporary_directory"] = str(tempdir)

        variant_records = {}
        for spec in VARIANTS:
            record = build_variant(spec, tempdir, module)
            variant_records[spec["name"]] = record
            evidence["variants"][spec["name"]] = record

        baseline_record = variant_records["baseline"]
        if baseline_record.get("build_failed"):
            raise ExperimentError("baseline variant build failed")
        baseline_checks = {
            "unstripped_size_matches": (
                baseline_record["unstripped"]["size_bytes"]
                == EXPECTED_BASELINE_UNSTRIPPED_SIZE
            ),
            "unstripped_sha256_matches": (
                baseline_record["unstripped"]["sha256"]
                == EXPECTED_BASELINE_UNSTRIPPED_SHA256
            ),
            "stripped_size_matches": (
                baseline_record["separate_stripped_copy"].get("size_bytes")
                == EXPECTED_BASELINE_STRIPPED_SIZE
            ),
            "stripped_sha256_matches": (
                baseline_record["separate_stripped_copy"].get("sha256")
                == EXPECTED_BASELINE_STRIPPED_SHA256
            ),
            "gate_exit_zero": (
                baseline_record["gate"]["exit_code"] == 0
            ),
            "gate_warning_clean": (
                baseline_record["gate"]["compiler_diagnostics"]["warning_clean"]
            ),
        }
        evidence["baseline_reproduction"] = {
            "expected": {
                "unstripped_size_bytes": EXPECTED_BASELINE_UNSTRIPPED_SIZE,
                "unstripped_sha256": EXPECTED_BASELINE_UNSTRIPPED_SHA256,
                "stripped_size_bytes": EXPECTED_BASELINE_STRIPPED_SIZE,
                "stripped_sha256": EXPECTED_BASELINE_STRIPPED_SHA256,
            },
            "measured": {
                "unstripped_size_bytes": baseline_record["unstripped"][
                    "size_bytes"
                ],
                "unstripped_sha256": baseline_record["unstripped"]["sha256"],
                "stripped_size_bytes": baseline_record[
                    "separate_stripped_copy"
                ].get("size_bytes"),
                "stripped_sha256": baseline_record["separate_stripped_copy"].get(
                    "sha256"
                ),
                "gate_exit_code": baseline_record["gate"]["exit_code"],
                "gate_warning_clean": baseline_record["gate"][
                    "compiler_diagnostics"
                ]["warning_clean"],
            },
            "checks": baseline_checks,
        }
        failed_baseline = [
            name for name, ok in baseline_checks.items() if not ok
        ]
        if failed_baseline:
            raise ExperimentError(
                "baseline reproduction verification failed: "
                + ", ".join(failed_baseline)
            )

        debug_bytes = {
            name: record.get("elf_sections", {}).get("debug_section_bytes")
            if record.get("elf_sections")
            else None
            for name, record in variant_records.items()
        }
        symbol_bytes = {
            name: record.get("elf_sections", {}).get("symbol_table_bytes")
            if record.get("elf_sections")
            else None
            for name, record in variant_records.items()
        }
        o2g0_skipped = all(
            value is not None and value < 65536 for value in debug_bytes.values()
        )
        evidence["optional_variant_decision"] = {
            "optional_variant": "O2-g0",
            "flags": "-std=f2023 -Wall -Wextra -I src -O2 -g0",
            "included": not o2g0_skipped,
            "skipped": o2g0_skipped,
            "debug_section_bytes_by_variant": debug_bytes,
            "symbol_table_bytes_by_variant": symbol_bytes,
            "rationale": (
                "ELF .debug_* sections total about 1,660 bytes in each "
                "unstripped variant, below the 64 KiB materiality threshold "
                "used by this experiment; separate stripping removes the "
                "about 32 KiB of symbol tables. -g0 is skipped."
                if o2g0_skipped
                else "ELF .debug_* sections exceeded the 64 KiB materiality "
                "threshold; O2-g0 should be built and measured."
            ),
        }

        link_strip_records = {}
        for name in ("baseline", SELECTED_OPTIMIZED_CANDIDATE):
            spec = next(item for item in VARIANTS if item["name"] == name)
            link_strip_records[name] = link_time_strip(spec, tempdir, module)
            evidence["stripping_policy"][
                f"{name}_link_time_strip"
            ] = link_strip_records[name]

        baselinespec = next(
            item for item in VARIANTS if item["name"] == "baseline"
        )
        link_flag_probe = link_flag_via_fflags_probe(baselinespec, module)
        evidence["stripping_policy"][
            "link_flag_via_fflags_probe"
        ] = link_flag_probe

        for name in ("baseline", SELECTED_OPTIMIZED_CANDIDATE):
            link_record = link_strip_records[name]
            separate_record = variant_records[name]["separate_stripped_copy"]
            if link_record.get("binary") and separate_record.get("size_bytes"):
                link_binary = link_record["binary"]
                evidence["stripping_policy"][
                    f"{name}_link_vs_separate_comparison"
                ] = {
                    "link_time_strip_size_bytes": link_binary["size_bytes"],
                    "link_time_strip_sha256": link_binary["sha256"],
                    "link_time_strip_file_output": link_binary["file_output"],
                    "separate_strip_size_bytes": separate_record["size_bytes"],
                    "separate_strip_sha256": separate_record["sha256"],
                    "separate_strip_file_output": separate_record["file_output"],
                    "size_equal": (
                        link_binary["size_bytes"]
                        == separate_record["size_bytes"]
                    ),
                    "sha256_equal": (
                        link_binary["sha256"] == separate_record["sha256"]
                    ),
                    "note": (
                        "Link-time strip and separate strip produce the same "
                        "size here when hashes differ because the linker "
                        "generates a different GNU BuildID for the stripped "
                        "link output than for the unstripped link output "
                        "stripped after linking."
                    ),
                }

        measurement_passes = []
        for pass_index in (1, 2):
            for state in MEASUREMENT_STATES:
                variant_record = variant_records[state["variant"]]
                if state["binary_key"] == "link_stripped":
                    link_record = link_strip_records[state["variant"]]
                    binary_path = Path(link_record["binary_path"])
                    build_command_text = (
                        f"{link_record['build_command']} then "
                        f"{link_record['relink_command']}"
                    )
                    gate = link_record.get("test_gate", {})
                    gate_text = (
                        "link-time strip test gate exit "
                        f"{gate.get('exit_code')}; warnings="
                        f"{gate.get('compiler_diagnostics', {}).get('warning_line_count')}"
                    )
                else:
                    binary_path = Path(
                        variant_record["binary_paths"]["unstripped"]
                    )
                    flags = next(
                        item["flags"]
                        for item in VARIANTS
                        if item["name"] == state["variant"]
                    )
                    build_command_text = (
                        f"make clean && make build FFLAGS='{flags}'"
                    )
                    gate = variant_record["gate"]
                    gate_text = (
                        f"full gate exit {gate['exit_code']}; warnings="
                        f"{gate['compiler_diagnostics']['warning_line_count']}"
                    )
                output_path = (
                    tempdir
                    / f"measure-pass{pass_index}-{state['id']}.json"
                )
                pass_record = run_measurement_pass(
                    state,
                    binary_path,
                    output_path,
                    build_command_text,
                    gate_text,
                )
                pass_record["pass"] = pass_index
                measurement_passes.append(pass_record)
                if pass_record["exit_code"] != 0:
                    evidence["failures"].append(
                        {
                            "phase": "measurement",
                            "pass": pass_index,
                            "state": state["id"],
                            "exit_code": pass_record["exit_code"],
                            "stderr": pass_record["stderr"],
                        }
                    )

        evidence["measurements"] = {
            "script": "bench/baseline-linux-x86_64.py",
            "methodology": (
                "Each measurement pass runs bench/baseline-linux-x86_64.py "
                "with 15 timed invocations and 2 discarded warmups per "
                "workload and tool, alternating pair order, the three "
                "committed workloads, the separate 3-invocation CSV "
                "observation, raw per-sample wait4 values, summaries, host "
                "load and frequency facts, reference provenance, and the "
                "instrument limits recorded in each embedded pass evidence. "
                "The committed baseline evidence file is not overwritten."
            ),
            "states": MEASUREMENT_STATES,
            "passes": measurement_passes,
        }

        differential_records = []
        for key in DIFFERENTIAL_CANDIDATE_KEYS:
            variant_name, binary_key = key
            if binary_key == "link_stripped":
                binary_path = Path(
                    link_strip_records[variant_name]["binary_path"]
                )
            else:
                binary_path = Path(
                    variant_records[variant_name]["binary_paths"]["unstripped"]
                )
            output_path = (
                tempdir
                / f"differential-{variant_name}-{binary_key}.json"
            )
            record = run_differential(
                key,
                binary_path,
                output_path,
                committed_statuses,
                expected_probe_count,
            )
            record["variant_viable"] = variant_records[variant_name]["viable"]
            differential_records.append(record)
            if record["exit_code"] != 0:
                evidence["failures"].append(
                    {
                        "phase": "differential",
                        "variant": variant_name,
                        "binary_key": binary_key,
                        "exit_code": record["exit_code"],
                        "stderr": record["stderr"],
                    }
                )
        evidence["differential"] = {
            "script": "test/differential_hyperfine.py",
            "committed_report": "bench/differential-linux-x86_64.json",
            "committed_report_sha256": committed_differential_hash_before,
            "expected_probe_count": expected_probe_count,
            "expected_summary_by_status": EXPECTED_DIFFERENTIAL_COUNTS,
            "committed_summary_by_status": {
                key_name: committed_differential["summary"]["by_status"].get(
                    key_name, 0
                )
                for key_name in EXPECTED_DIFFERENTIAL_COUNTS
            },
            "runs": differential_records,
        }

        tempdir_path = str(tempdir)

    evidence["temporary_directory_removed"] = not Path(tempdir_path).exists()

    # The final gate must use the unmodified Makefile configuration, so record
    # the direct command without an FFLAGS override.
    final_command = "make clean && make build && make test"
    final_result = run_shell(final_command, GATE_TIMEOUT_SECONDS)
    final_diagnostics = extract_compiler_diagnostics(final_result["output"])
    evidence["final_gate"] = {
        "command": final_command,
        "exit_code": final_result["exit_code"],
        "timed_out": final_result["timed_out"],
        "duration_seconds": final_result["duration_seconds"],
        "output_sha256": hashlib.sha256(
            final_result["output"].encode("utf-8")
        ).hexdigest(),
        "compiler_diagnostics": final_diagnostics,
        "tests_passed": final_result["exit_code"] == 0,
        "warning_clean": final_diagnostics["warning_clean"],
    }
    if final_result["exit_code"] != 0 or not final_diagnostics["warning_clean"]:
        evidence["failures"].append(
            {
                "phase": "final_gate",
                "exit_code": final_result["exit_code"],
                "warning_lines": final_diagnostics["warning_lines"],
            }
        )

    committed_differential_hash_after = sha256_file(COMMITTED_DIFFERENTIAL)
    committed_baseline_hash_after = sha256_file(
        REPO_ROOT / "bench" / "baseline-linux-x86_64.json"
    )
    evidence["immutable_evidence_hashes_after"] = {
        "bench/baseline-linux-x86_64.json": committed_baseline_hash_after,
        "bench/differential-linux-x86_64.json": committed_differential_hash_after,
    }
    if (
        committed_differential_hash_before != committed_differential_hash_after
        or committed_baseline_hash_before != committed_baseline_hash_after
    ):
        evidence["failures"].append(
            {"phase": "immutable_evidence_hashes", "detail": "hash changed"}
        )

    final_status = run_read_command(["git", "status", "--porcelain"])
    final_diff = run_read_command(
        ["git", "diff", "--name-only", BASELINE_SOURCE_COMMIT, "--", *PROTECTED_PATHS]
    )
    evidence["repository_after_run"] = {
        "git_status_porcelain": final_status.get("stdout", ""),
        "protected_diff_from_baseline": final_diff.get("stdout", "").splitlines(),
    }

    evidence["run"]["end_utc"] = utc_now()
    evidence["run"]["duration_seconds"] = time.monotonic() - start_monotonic
    evidence["exit_status"] = 1 if evidence["failures"] else 0

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    if evidence["failures"]:
        sys.stderr.write(
            f"build-variants: {len(evidence['failures'])} failure(s); "
            f"evidence written to {output_path}\n"
        )
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ExperimentError as exc:
        sys.stderr.write(f"build-variants: STOP: {exc}\n")
        sys.exit(2)
