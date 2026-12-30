#!/usr/bin/env python3
"""Deterministic own-process signal and SIGPIPE exit-status checks."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 10.0
RUNNING_DELAY = 0.3


def resolve_binary(argument: str) -> Path:
    candidate = Path(argument)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    return (ROOT / candidate).resolve()


def kill_process_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_signal_case(argv: list[str], sig: signal.Signals) -> int:
    process = subprocess.Popen(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    try:
        time.sleep(RUNNING_DELAY)
        if process.poll() is not None:
            stdout, stderr = process.communicate(timeout=TIMEOUT)
            raise AssertionError(
                "process exited before %s: argv=%r returncode=%r "
                "stdout=%r stderr=%r"
                % (sig.name, argv, process.returncode, stdout, stderr)
            )
        process.send_signal(sig)
        try:
            stdout, stderr = process.communicate(timeout=TIMEOUT)
        except subprocess.TimeoutExpired as error:
            kill_process_group(process)
            process.kill()
            stdout, stderr = process.communicate(timeout=TIMEOUT)
            raise AssertionError(
                "process did not exit after %s within %.1f s: argv=%r "
                "returncode=%r stdout=%r stderr=%r"
                % (sig.name, TIMEOUT, argv, process.returncode, stdout, stderr)
            ) from error
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=TIMEOUT)
        kill_process_group(process)
    expected = -int(sig)
    if process.returncode != expected:
        raise AssertionError(
            "expected signal return code %d after %s: argv=%r "
            "returncode=%r stdout=%r stderr=%r"
            % (expected, sig.name, argv, process.returncode, stdout, stderr)
        )
    kill_process_group(process)
    if stdout != b"":
        raise AssertionError(
            "expected empty stdout after %s: argv=%r stdout=%r"
            % (sig.name, argv, stdout)
        )
    if stderr != b"":
        raise AssertionError(
            "expected empty stderr after %s: argv=%r stderr=%r"
            % (sig.name, argv, stderr)
        )
    return process.returncode


def run_sigpipe_case(argv: list[str]) -> int:
    read_fd, write_fd = os.pipe()
    os.close(read_fd)
    process = subprocess.Popen(
        argv,
        stdout=write_fd,
        stderr=subprocess.PIPE,
        restore_signals=True,
    )
    os.close(write_fd)
    try:
        try:
            _, stderr = process.communicate(timeout=TIMEOUT)
        except subprocess.TimeoutExpired as error:
            process.kill()
            _, stderr = process.communicate(timeout=TIMEOUT)
            raise AssertionError(
                "process did not exit on closed stdout pipe within %.1f s: "
                "argv=%r returncode=%r stderr=%r"
                % (TIMEOUT, argv, process.returncode, stderr)
            ) from error
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=TIMEOUT)
    expected = -int(signal.SIGPIPE)
    if process.returncode != expected:
        raise AssertionError(
            "expected SIGPIPE return code %d: argv=%r returncode=%r "
            "stderr=%r"
            % (expected, argv, process.returncode, stderr)
        )
    if stderr != b"":
        raise AssertionError(
            "expected empty stderr on closed stdout pipe: argv=%r stderr=%r"
            % (argv, stderr)
        )
    return process.returncode


def write_plot_fixture(path: Path) -> None:
    document = {
        "schema_version": 2,
        "metadata": {
            "hyperfart_version": "0.1.0",
            "start_time": "2026-01-01T00:00:00Z",
            "platform": {"os": "Linux", "architecture": "x86_64"},
        },
        "primary_metric": "time_wall_clock",
        "results": [
            {
                "command": "true",
                "measurements": [
                    {
                        "time_wall_clock": {"value": 0.1, "unit": "second"},
                        "exit_code": 0,
                    }
                ],
                "summary": {},
            }
        ],
    }
    path.write_text(json.dumps(document), encoding="utf-8")


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(
            "usage: test_signals_exit_codes.py <hyperfart> <hyperfart-plot>",
            file=sys.stderr,
        )
        return 2
    hyperfart = resolve_binary(argv[1])
    hyperfart_plot = resolve_binary(argv[2])
    for label, binary in (
        ("hyperfart", hyperfart),
        ("hyperfart-plot", hyperfart_plot),
    ):
        if not binary.is_file():
            print("FAIL: missing %s binary: %s" % (label, binary), file=sys.stderr)
            return 1

    with tempfile.TemporaryDirectory(prefix="hyperfart-signals-") as temp:
        root = Path(temp)
        fifo = root / "input.fifo"
        os.mkfifo(fifo)
        fixture = root / "input.json"
        write_plot_fixture(fixture)

        for sig in (signal.SIGTERM, signal.SIGINT):
            run_signal_case(
                [
                    str(hyperfart),
                    "--runs",
                    "1",
                    "--warmup",
                    "0",
                    "--style",
                    "none",
                    "sleep 2",
                ],
                sig,
            )
            run_signal_case([str(hyperfart_plot), str(fifo)], sig)
        print(
            "ok: own-process SIGTERM and SIGINT terminate hyperfart and "
            "hyperfart-plot by signal"
        )

        for case in (
            [str(hyperfart), "--version"],
            [str(hyperfart), "--runs", "1", "--warmup", "0", "true"],
            [str(hyperfart_plot), "--version"],
            [str(hyperfart_plot), str(fixture)],
        ):
            run_sigpipe_case(case)
        print(
            "ok: closed stdout pipe terminates hyperfart and hyperfart-plot "
            "with SIGPIPE"
        )

    print(
        "passed: signal and exit-code checks "
        "(8 cases: 4 own-process signals, 4 closed-pipe SIGPIPE)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
