#!/usr/bin/env python3
"""Verify dev-side Python scripts import only standard-library or allowlisted local modules."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SCAN_PATHS = ("test", "bench")
LOCAL_MODULE_DIRS = ("test", "bench")
ALLOWED_LOCAL_MODULES = frozenset({"bench_common"})
MIN_PYTHON = (3, 10)


def display_path(path):
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def resolve_scan_path(argument):
    candidate = Path(argument)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    return (ROOT / candidate).resolve()


def collect_local_modules():
    stems = set()
    for directory_name in LOCAL_MODULE_DIRS:
        directory = ROOT / directory_name
        if not directory.is_dir():
            continue
        for path in directory.rglob("*.py"):
            if path.is_file():
                stems.add(path.stem)
    return stems & ALLOWED_LOCAL_MODULES


def collect_python_files(arguments):
    files = []
    failures = []
    for argument in arguments:
        path = resolve_scan_path(argument)
        label = display_path(path)
        if path.is_dir():
            files.extend(
                candidate
                for candidate in path.rglob("*.py")
                if candidate.is_file()
            )
        elif path.is_file():
            if path.suffix == ".py":
                files.append(path)
            else:
                failures.append("not a Python file: %s" % label)
        else:
            failures.append("scan path does not exist: %s" % label)
    return sorted(set(files), key=str), failures


def classify_module(module, line, label, stdlib_names, local_modules, failures):
    if module in stdlib_names:
        return "stdlib"
    if module in local_modules:
        return "local"
    failures.append(
        "%s:%d: disallowed module import '%s' "
        "(not standard library or an allowlisted repository-local module)"
        % (label, line, module)
    )
    return None


def check_file(path, stdlib_names, local_modules):
    failures = []
    counts = {"stdlib": 0, "local": 0}
    label = display_path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        return counts, ["could not read %s: %s" % (label, error)]
    try:
        tree = ast.parse(text, filename=label)
    except SyntaxError as error:
        line = error.lineno if error.lineno is not None else 0
        return counts, [
            "%s:%d: syntax error: %s"
            % (label, line, error.msg or str(error))
        ]
    except ValueError as error:
        return counts, ["%s: syntax error: %s" % (label, error)]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                kind = classify_module(
                    top,
                    node.lineno,
                    label,
                    stdlib_names,
                    local_modules,
                    failures,
                )
                if kind is not None:
                    counts[kind] += 1
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0 or not node.module:
                failures.append(
                    "%s:%d: relative import is not allowed"
                    % (label, node.lineno)
                )
                continue
            top = node.module.split(".")[0]
            kind = classify_module(
                top,
                node.lineno,
                label,
                stdlib_names,
                local_modules,
                failures,
            )
            if kind is not None:
                counts[kind] += 1
    return counts, failures


def main(argv):
    if sys.version_info < MIN_PYTHON or not hasattr(sys, "stdlib_module_names"):
        print(
            "FAIL: Python %d.%d or newer with sys.stdlib_module_names "
            "is required (running %s)"
            % (
                MIN_PYTHON[0],
                MIN_PYTHON[1],
                sys.version.split()[0],
            ),
            file=sys.stderr,
        )
        return 1
    arguments = (
        argv[1:] if len(argv) > 1 else list(DEFAULT_SCAN_PATHS)
    )
    files, failures = collect_python_files(arguments)
    if not files and not failures:
        failures.append("no Python files found to scan")
    stdlib_names = frozenset(sys.stdlib_module_names)
    local_modules = collect_local_modules()
    stdlib_count = 0
    local_count = 0
    for path in files:
        counts, file_failures = check_file(
            path, stdlib_names, local_modules
        )
        stdlib_count += counts["stdlib"]
        local_count += counts["local"]
        failures.extend(file_failures)
    if failures:
        for failure in failures:
            print("FAIL: " + failure, file=sys.stderr)
        return 1
    total = stdlib_count + local_count
    print(
        "passed: python standard-library import gate (%d files, "
        "%d imports: %d stdlib, %d local)"
        % (len(files), total, stdlib_count, local_count)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
