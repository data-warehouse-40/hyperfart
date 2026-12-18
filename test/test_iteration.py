#!/usr/bin/env python3
"""Integration checks for HYPERFINE_ITERATION and lifecycle environments."""

import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


def child():
    path, phase, label, failure = sys.argv[2:6]
    record = [phase, label, os.environ.get("HYPERFINE_ITERATION"),
              os.environ.get("ITERATION_TEST_EXTRA")]
    with open(path, "a", encoding="utf-8") as log:
        log.write(json.dumps(record) + "\n")
    if failure == "fail" and phase == "benchmark" and record[2] == "0":
        sys.exit(7)


if len(sys.argv) > 1 and sys.argv[1] == "--child":
    child()
    sys.exit(0)

binary = str(Path(sys.argv[1]).resolve())
script = str(Path(__file__).resolve())


def command(log, phase, label="one", failure="ok"):
    return shlex.join([sys.executable, script, "--child", str(log), phase, label, failure])


def run_case(mode, parent_value, override, expanded=False, failure=False):
    with tempfile.TemporaryDirectory(prefix="hyperfart-iteration-") as temp:
        log = Path(temp) / "events.jsonl"
        env = os.environ.copy()
        env.pop("HYPERFINE_ITERATION", None)
        env.pop("ITERATION_TEST_EXTRA", None)
        if parent_value is not None:
            env["HYPERFINE_ITERATION"] = parent_value
        args = [binary, "--show-output", "-w", "2", "-r", "12" if expanded else "2"]
        if mode == "shell":
            args.append("-S")
        if expanded:
            args += ["--env", f"HYPERFINE_ITERATION={override} ITERATION_TEST_EXTRA={'x' * 4096}",
                     "--env", "ITERATION_TEST_EXTRA=second", "-L", "item", "first,second"]
        elif override is not None:
            args += ["--env", f"HYPERFINE_ITERATION={override}"]
        for option, phase in [("--setup", "setup"), ("--prepare", "prepare"),
                              ("--conclude", "conclude"), ("--cleanup", "cleanup")]:
            args += [option, command(log, phase, "{item}" if expanded else "one")]
        args.append(command(log, "benchmark", "{item}" if expanded else "one",
                            "fail" if failure else "ok"))
        result = subprocess.run(args, env=env, text=True, capture_output=True, timeout=60)
        expected_status = 1 if failure else 0
        assert result.returncode == expected_status, (args, result.returncode, result.stderr)
        actual = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        expected = []
        labels = ["first", "second"] if expanded else ["one"]
        for index, label in enumerate(labels):
            initial = (override if index == 0 else parent_value) if expanded else (
                override if override is not None else parent_value)
            extra = ("x" * 4096 if index == 0 else "second") if expanded else None
            expected.append(["setup", label, initial, extra])
            values = ["warmup-0", "warmup-1"] + [str(i) for i in range(12 if expanded else 2)]
            for value in values:
                expected += [["prepare", label, value, extra], ["benchmark", label, value, extra]]
                if failure and value == "0":
                    break
                expected.append(["conclude", label, value, extra])
            if not failure:
                expected.append(["cleanup", label, initial, extra])
        if actual != expected:
            for i, (got, want) in enumerate(zip(actual, expected)):
                if got != want:
                    raise AssertionError(f"{mode}: event {i}: got {got!r}, expected {want!r}")
            raise AssertionError(f"{mode}: event counts: got {len(actual)}, expected {len(expected)}")
        print(f"ok: {mode} parent={parent_value is not None} override={override is not None} "
              f"expanded={expanded} failure={failure} ({len(actual)} events)")


for mode in ("direct", "shell"):
    run_case(mode, None, None)
    run_case(mode, "parent", None)
    run_case(mode, None, "override")
    run_case(mode, "parent", "override")
    run_case(mode, "parent", "")
    run_case(mode, "parent-" + "p" * 4096, "override-" + "o" * 4096, expanded=True)
    run_case(mode, "parent", "override", failure=True)
