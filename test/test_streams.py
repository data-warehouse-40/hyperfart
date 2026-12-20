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


def run_new_case():
    with tempfile.TemporaryDirectory(prefix="hyperfart-policy-") as temp:
        root = Path(temp)
        input_file = root / "input.txt"
        input_file.write_text("FILE-DATA\n", encoding="utf-8")
        log = root / "events.jsonl"

        # Input policies: FILE is reopened for each launch, null leaves stdin empty.
        result = subprocess.run(
            [binary, "--input", str(input_file), "-r", "2", command(log, "bench")],
            text=True, capture_output=True, timeout=20)
        assert result.returncode == 0, result.stderr
        events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        assert [e[2] for e in events] == ["FILE-DATA\n", "FILE-DATA\n"], events
        log.unlink()
        result = subprocess.run(
            [binary, "--input", "null", "-r", "2", command(log, "bench")],
            input="PARENT-STDIN\n", text=True, capture_output=True, timeout=20)
        assert result.returncode == 0, result.stderr
        events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        assert [e[2] for e in events] == ["", ""], events

        # Output policies for a single benchmark run.
        log.unlink()
        result = subprocess.run(
            [binary, "--output=null", "-r", "1", command(log, "bench")],
            text=True, capture_output=True, timeout=20)
        assert result.returncode == 0
        assert "CHILD_STDOUT_bench" not in result.stdout
        assert "CHILD_STDERR_bench" not in result.stderr

        result = subprocess.run(
            [binary, "--output=pipe", "-r", "1", command(log, "bench")],
            text=True, capture_output=True, timeout=20)
        assert result.returncode == 0
        assert "CHILD_STDOUT_bench" not in result.stdout
        assert "CHILD_STDERR_bench" not in result.stderr

        big = root / "bigout.py"
        big.write_text("import sys\nsys.stdout.write('x' * 200000)\nsys.stdout.flush()\n",
                       encoding="utf-8")
        result = subprocess.run(
            [binary, "--output=pipe", "-r", "1",
             shlex.join([sys.executable, str(big)])],
            text=True, capture_output=True, timeout=15)
        assert result.returncode == 0, result.stderr
        assert "xxxx" not in result.stdout

        result = subprocess.run(
            [binary, "--output=inherit", "-r", "1", command(log, "bench")],
            text=True, capture_output=True, timeout=20)
        assert result.returncode == 0
        assert "CHILD_STDOUT_bench" in result.stdout
        assert "CHILD_STDERR_bench" in result.stderr

        captured = root / "captured.log"
        result = subprocess.run(
            [binary, "--output=./captured.log", "-r", "2", command(log, "bench")],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert result.returncode == 0, result.stderr
        assert captured.read_text(encoding="utf-8") == "CHILD_STDOUT_bench\n"
        assert "CHILD_STDERR_bench" not in result.stderr

        result = subprocess.run(
            [binary, "--output=./one.log", "--output=./two.log", "-r", "1",
             command(log, "one"), command(log, "two")],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert result.returncode == 0, result.stderr
        assert (root / "one.log").read_text(encoding="utf-8") == "CHILD_STDOUT_one\n"
        assert (root / "two.log").read_text(encoding="utf-8") == "CHILD_STDOUT_two\n"

        result = subprocess.run(
            [binary, "--output=./captured.log", "-w", "1", "-r", "1",
             "--setup", command(log, "setup"),
             "--prepare", command(log, "prepare"),
             "--conclude", command(log, "conclude"),
             "--cleanup", command(log, "cleanup"),
             command(log, "benchmark")],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert result.returncode == 0, result.stderr
        assert captured.read_text(encoding="utf-8") == "CHILD_STDOUT_cleanup\n"

        # Shell calibration output stays suppressed even with inherit output.
        shell = root / "shell-wrapper"
        shell.write_text("#!/bin/sh\n"
                         "if [ \"$2\" = '' ]; then\n"
                         "  echo CALIBRATION_STDOUT\n"
                         "  echo CALIBRATION_STDERR >&2\n"
                         "fi\n"
                         "exec /bin/sh \"$@\"\n", encoding="utf-8")
        shell.chmod(0o755)
        result = subprocess.run(
            [binary, "--shell", str(shell), "--output=inherit", "-r", "1",
             command(log, "bench")],
            text=True, capture_output=True, timeout=25)
        assert result.returncode == 0, result.stderr
        assert "CALIBRATION_STDOUT" not in result.stdout
        assert "CALIBRATION_STDERR" not in result.stderr
        assert "CHILD_STDOUT_bench" in result.stdout
        print("ok: input/output policies, pipe drain, per-launch recreation, calibration")


def run_export_order_case():
    with tempfile.TemporaryDirectory(prefix="hyperfart-order-") as temp:
        root = Path(temp)

        missing = subprocess.run(
            [binary, "--input", "missing.txt", "-r", "1", "true"],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert missing.returncode == 1
        assert "Error: The file 'missing.txt' specified as '--input' does not exist" in missing.stderr

        invalid = subprocess.run(
            [binary, "--output", "foo", "-r", "1", "true"],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert invalid.returncode == 1
        assert "Unknown output policy 'foo'. Use './foo' to output to a file named 'foo'." in invalid.stderr

        conflict = subprocess.run(
            [binary, "--show-output", "--output", "null", "-r", "1", "true"],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert conflict.returncode == 2
        assert "the argument '--show-output' cannot be used with '--output <WHERE>'" in conflict.stderr

        out = root / "setup.json"
        setup = subprocess.run(
            [binary, "-r", "1", "--setup", "exit 5", "--export-json", "setup.json", "true"],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert setup.returncode == 1
        assert "Benchmark" not in setup.stdout
        assert out.exists() and out.read_text(encoding="utf-8") == ""

        out = root / "cleanup.json"
        cleanup = subprocess.run(
            [binary, "-r", "1", "--cleanup", "exit 8", "--export-json", "cleanup.json",
             "true"],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert cleanup.returncode == 1
        assert "Benchmark 1:" in cleanup.stdout
        assert "The cleanup command failed" in cleanup.stderr
        assert out.exists() and out.read_text(encoding="utf-8") == ""

        out = root / "earlier.json"
        later = subprocess.run(
            [binary, "-r", "1", "--export-json", "earlier.json",
             "--export-csv", "missing/out.csv", "true"],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert later.returncode == 1
        assert "Could not create export file 'missing/out.csv'" in later.stderr
        assert out.exists() and out.read_text(encoding="utf-8") == ""

        guard_out = root / "guard.json"
        guard = subprocess.run(
            [binary, "-r", "1", "--export-json", "guard.json", "true && true"],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert guard.returncode == 1
        assert not guard_out.exists()

        later_cmd = subprocess.run(
            [binary, "-r", "1", "true", "false"],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert later_cmd.returncode == 1
        assert "Benchmark 1: true (1 run)" in later_cmd.stdout
        assert "Benchmark 2: false" not in later_cmd.stdout

        partial_json = root / "partial.json"
        partial_csv = root / "partial.csv"
        partial_md = root / "partial.md"
        partial = subprocess.run(
            [binary, "-r", "1", "--export-json", "partial.json",
             "--export-csv", "partial.csv", "--export-markdown", "partial.md",
             "true", "false"],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert partial.returncode == 1
        doc = json.loads(partial_json.read_text(encoding="utf-8"))
        assert len(doc["results"]) == 1
        assert doc["results"][0]["command"] == "true"
        csv_lines = partial_csv.read_text(encoding="utf-8").splitlines()
        assert len(csv_lines) == 2 and csv_lines[1].startswith("true,")
        markdown = partial_md.read_text(encoding="utf-8")
        assert "| `true` |" in markdown and "false" not in markdown

        stdout_run = subprocess.run(
            [binary, "--debug-mode", "-r", "1", "--export-markdown", "-",
             "--export-json", "-", "--export-asciidoc", "-", "--export-orgmode", "-",
             "--export-csv", "-", "sleep 0.123"],
            cwd=str(root), text=True, capture_output=True, timeout=20)
        assert stdout_run.returncode == 0, stdout_run.stderr
        markers = [
            '[cols="<,>,>,<"]',
            '"schema_version": 2',
            "command,time_wall_clock_unit",
            "| Command | Mean Wall Time [ms]",
            "| Command  |  Mean Wall Time [ms]",
        ]
        positions = [stdout_run.stdout.find(marker) for marker in markers]
        assert all(position >= 0 for position in positions), positions
        assert positions == sorted(positions), positions
        assert stdout_run.stdout.endswith("\n\n")
        assert not (root / "-").exists()
        print("ok: policy diagnostics, export creation timing, partial writes, and report before cleanup")


run_new_case()
run_export_order_case()

for mode in ("direct", "shell"):
    for show in (False, True):
        for phase in (None, "setup", "prepare", "benchmark", "conclude", "cleanup"):
            run_case(mode, show, phase)
