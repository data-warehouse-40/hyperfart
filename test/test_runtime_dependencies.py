#!/usr/bin/env python3
"""Verify product sources and binaries use only allowed runtime dependencies."""

from __future__ import annotations

import fnmatch
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
ALLOWED_SOURCE_SUFFIXES = (".f90", ".c", ".h", ".inc")
ALLOWED_DEPENDENCY_PATTERNS = (
    "linux-vdso.so.1",
    "libc.so.6",
    "libm.so.6",
    "libgcc_s.so.*",
    "libgfortran.so.*",
    "libquadmath.so.*",
    "ld-linux-*.so.*",
)
EXPECTED_VERSION_OUTPUT = {
    "hyperfart": "hyperfart 0.1.0\n",
    "hyperfart-plot": "hyperfart-plot 0.1.0\n",
    "hyperfart-mcp": "hyperfart-mcp 0.1.0\n",
}
DEFAULT_BINARIES = ("./bin/hyperfart", "./bin/hyperfart-plot", "./bin/hyperfart-mcp")
TIMEOUT_SECONDS = 10


def display_path(path):
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def resolve_binary(argument):
    candidate = Path(argument)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    return (ROOT / candidate).resolve()


def allowed_dependency(name):
    return any(
        fnmatch.fnmatchcase(name, pattern)
        for pattern in ALLOWED_DEPENDENCY_PATTERNS
    )


def check_product_sources():
    failures = []
    if not SRC_DIR.is_dir():
        return 0, ["product source directory is missing: src"]
    files = sorted(path for path in SRC_DIR.rglob("*") if path.is_file())
    for path in files:
        if path.suffix not in ALLOWED_SOURCE_SUFFIXES:
            failures.append(
                "product source %s has disallowed extension '%s'"
                % (display_path(path), path.suffix or "<none>")
            )
    return len(files), failures


def check_binary_file(path):
    if not path.exists():
        return ["binary does not exist: %s" % display_path(path)]
    if not path.is_file():
        return ["binary is not a regular file: %s" % display_path(path)]
    try:
        with path.open("rb") as handle:
            magic = handle.read(4)
    except OSError as error:
        return ["could not read binary %s: %s" % (display_path(path), error)]
    if magic != b"\x7fELF":
        return [
            "binary is not an ELF executable: %s (starts with %r)"
            % (display_path(path), magic)
        ]
    return []


def parse_ldd_lines(output, label):
    failures = []
    dependencies = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if "not a dynamic executable" in line or line == "statically linked":
            continue
        if "=>" in line:
            left, right = line.split("=>", 1)
            name = left.strip().split()[0] if left.strip() else ""
            if not name:
                failures.append(
                    "could not parse ldd output line for %s" % label
                )
                continue
            if "not found" in right:
                failures.append(
                    "dependency %s not found for %s"
                    % (Path(name).name, label)
                )
                continue
            dependencies.append(Path(name).name)
        else:
            token = line.split()[0]
            dependencies.append(Path(token).name)
    return dependencies, failures


def check_shared_libraries(path):
    failures = []
    label = display_path(path)
    try:
        result = subprocess.run(
            ["ldd", str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        return [], ["ldd is not available while checking %s" % label]
    except subprocess.TimeoutExpired:
        return [], ["ldd timed out while checking %s" % label]
    except OSError as error:
        return [], ["could not run ldd for %s: %s" % (label, error)]

    combined = result.stdout + "\n" + result.stderr
    if result.returncode != 0:
        failures.append(
            "ldd exited %d while checking %s" % (result.returncode, label)
        )
    if "not a dynamic executable" in combined:
        failures.append(
            "ldd reports 'not a dynamic executable' for %s" % label
        )
    dependencies, parse_failures = parse_ldd_lines(result.stdout, label)
    failures.extend(parse_failures)
    if "not found" in combined and not any(
        "not found" in failure for failure in parse_failures
    ):
        failures.append("ldd reports 'not found' for %s" % label)
    for dependency in sorted(set(dependencies)):
        if not allowed_dependency(dependency):
            failures.append(
                "disallowed dependency %s for %s" % (dependency, label)
            )
    return dependencies, failures


def check_empty_environment(path):
    failures = []
    label = display_path(path)
    basename = path.name
    expected = EXPECTED_VERSION_OUTPUT.get(basename)
    if expected is None:
        return [
            "unexpected binary basename '%s' for %s" % (basename, label)
        ]
    try:
        result = subprocess.run(
            [str(path), "--version"],
            env={"PATH": "/nonexistent"},
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return [
            "%s --version timed out under empty environment" % label
        ]
    except OSError as error:
        return [
            "could not run %s --version under empty environment: %s"
            % (label, error)
        ]
    if result.returncode != 0:
        failures.append(
            "%s --version exited %d under empty environment"
            % (label, result.returncode)
        )
    if result.stdout != expected:
        failures.append(
            "%s --version stdout %r does not match %r under empty environment"
            % (label, result.stdout, expected)
        )
    if result.stderr != "":
        failures.append(
            "%s --version wrote stderr %r under empty environment"
            % (label, result.stderr)
        )
    return failures


def main(argv):
    arguments = argv[1:] if len(argv) > 1 else list(DEFAULT_BINARIES)
    failures = []
    source_count, source_failures = check_product_sources()
    failures.extend(source_failures)
    binaries = [resolve_binary(argument) for argument in arguments]
    dependencies = set()
    for path in binaries:
        binary_failures = check_binary_file(path)
        if binary_failures:
            failures.extend(binary_failures)
            continue
        ldd_dependencies, ldd_failures = check_shared_libraries(path)
        dependencies.update(ldd_dependencies)
        failures.extend(ldd_failures)
        failures.extend(check_empty_environment(path))
    if failures:
        for failure in failures:
            print("FAIL: " + failure, file=sys.stderr)
        return 1
    dependency_summary = ", ".join(sorted(dependencies)) if dependencies else "none"
    print(
        "passed: runtime dependency gate (%d binaries, %d product source files, "
        "dependencies: %s)"
        % (len(binaries), source_count, dependency_summary)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
