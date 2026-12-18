#!/usr/bin/env python3
"""Check child stream policies across benchmark and lifecycle phases."""

import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


if len(sys.argv) > 1 and sys.argv[1] == "--child":
    phase, path, fail = sys.argv[2:]
    data = sys.stdin.read()
    with open(path, "a", encoding="utf-8") as log:
        log.write(json.dumps([phase, os.environ.get("HYPERFINE_ITERATION"), data]) + "\n")
    print("CHILD_STDOUT_" + phase, flush=True)
    print("CHILD_STDERR_" + phase, file=sys.stderr, flush=True)
    sys.exit(7 if fail == "fail" else 0)

binary = str(Path(sys.argv[1]).resolve())
script = str(Path(__file__).resolve())


def command(log, phase, fail=False):
    return shlex.join([sys.executable, script, "--child", phase, str(log),
                       "fail" if fail else "ok"])


def run_case(mode, show_output, fail_phase=None):
    with tempfile.TemporaryDirectory(prefix="hyperfart-streams-") as temp:
        root = Path(temp)
        log = root / "events.jsonl"
        shell = root / "shell-wrapper"
        shell.write_text("#!/bin/sh\n"
                         "if [ \"$2\" = '' ]; then\n"
                         "  echo CALIBRATION_STDOUT\n"
                         "  echo CALIBRATION_STDERR >&2\n"
                         "fi\n"
                         "exec /bin/sh \"$@\"\n", encoding="utf-8")
        shell.chmod(0o755)
        args = [binary, "-w", "2", "-r", "2"]
        args += ["--shell", str(shell)] if mode == "shell" else ["--shell=none"]
        if show_output:
            args.append("--show-output")
        for option, phase in [("--setup", "setup"), ("--prepare", "prepare"),
                              ("--conclude", "conclude"), ("--cleanup", "cleanup")]:
            args += [option, command(log, phase, phase == fail_phase)]
        args.append(command(log, "benchmark", fail_phase == "benchmark"))
        env = os.environ.copy()
        env.pop("HYPERFINE_ITERATION", None)
        result = subprocess.run(args, input="PARENT_STDIN_MARKER\n", env=env,
                                text=True, capture_output=True, timeout=90)
        expected_status = 1 if fail_phase is not None else 0
        assert result.returncode == expected_status, (args, result.returncode, result.stderr)
        events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        expected = [["setup", None, ""]]
        for value in ("warmup-0", "warmup-1", "0", "1"):
            expected += [["prepare", value, ""], ["benchmark", value, ""]]
            expected.append(["conclude", value, ""])
        expected.append(["cleanup", None, ""])
        if fail_phase is not None:
            expected = expected[:next(i for i, event in enumerate(expected) if event[0] == fail_phase) + 1]
        assert events == expected, (mode, show_output, fail_phase, events, expected)
        for phase in ("setup", "prepare", "benchmark", "conclude", "cleanup"):
            count = sum(event[0] == phase for event in expected) if show_output else 0
            for stream, output in (("STDOUT", result.stdout), ("STDERR", result.stderr)):
                marker = "CHILD_" + stream + "_" + phase
                assert output.count(marker) == count, (mode, show_output, fail_phase, marker, output)
        assert "CALIBRATION_STDOUT" not in result.stdout
        assert "CALIBRATION_STDERR" not in result.stderr
        if fail_phase is not None:
            assert result.stderr, "parent diagnostic missing after child failure"
        else:
            assert result.stdout, "parent report missing"
        print(f"ok: {mode} show={show_output} failure={fail_phase} ({len(events)} events)")


for mode in ("direct", "shell"):
    for show in (False, True):
        for phase in (None, "setup", "prepare", "benchmark", "conclude", "cleanup"):
            run_case(mode, show, phase)
