#!/usr/bin/env python3
"""Integration checks for HYPERFINE_ITERATION and lifecycle environments."""

import base64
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


def offset_child():
    path, phase = sys.argv[2:4]
    offset = os.environ.get("HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET")
    present = offset is not None
    valid = present and len(offset) < 4096 and set(offset) <= {"X"}
    with open(path, "a", encoding="utf-8") as log:
        log.write(json.dumps([phase, present, len(offset) if present else None,
                              valid]) + "\n")


if len(sys.argv) > 1 and sys.argv[1] == "--child":
    child()
    sys.exit(0)
if len(sys.argv) > 1 and sys.argv[1] == "--offset-child":
    offset_child()
    sys.exit(0)

binary = str(Path(sys.argv[1]).resolve())
script = str(Path(__file__).resolve())


def command(log, phase, label="one", failure="ok"):
    return shlex.join([sys.executable, script, "--child", str(log), phase, label, failure])


def offset_command(log, phase):
    return shlex.join([sys.executable, script, "--offset-child", str(log), phase])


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


def run_offset_cases():
    with tempfile.TemporaryDirectory(prefix="hyperfart-offset-") as temp:
        root = Path(temp)
        log = root / "offset.jsonl"

        args = [binary, "-w", "1", "-r", "2",
                "--setup", offset_command(log, "setup"),
                "--prepare", offset_command(log, "prepare"),
                "--conclude", offset_command(log, "conclude"),
                "--cleanup", offset_command(log, "cleanup"),
                offset_command(log, "benchmark")]
        result = subprocess.run(args, text=True, capture_output=True, timeout=30)
        assert result.returncode == 0, result.stderr
        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        assert len(records) == 11, records
        assert all(record[1] and record[3] for record in records), records
        phases = [record[0] for record in records]
        for phase in ("setup", "prepare", "benchmark", "conclude", "cleanup"):
            assert phase in phases, (phase, phases)

        log.unlink()
        args = [binary, "-r", "20", offset_command(log, "benchmark")]
        result = subprocess.run(args, text=True, capture_output=True, timeout=30)
        assert result.returncode == 0, result.stderr
        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        assert len(records) == 20, records
        assert all(record[1] and record[3] for record in records), records
        lengths = {record[2] for record in records}
        assert len(lengths) > 1, lengths

        # An --env or parent assignment is overridden for each launch.
        log.unlink()
        env = os.environ.copy()
        env["HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET"] = "PARENT-SENTINEL"
        result = subprocess.run(
            [binary, "-r", "5", "--env", "HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET=fixed",
             offset_command(log, "benchmark")],
            env=env, text=True, capture_output=True, timeout=30)
        assert result.returncode == 0, result.stderr
        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        assert len(records) == 5, records
        assert all(record[1] and record[3] for record in records), records

        # Calibration launches carry a fresh offset too.
        wrapper = root / "offset-wrapper"
        cal_log = root / "offset-cal.log"
        wrapper.write_text(
            "#!/bin/sh\n"
            "if [ \"${HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET+x}\" = \"x\" ]; then\n"
            "  value=$HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET\n"
            "  bad=$(printf '%s' \"$value\" | tr -d 'X' | wc -c | tr -d ' ')\n"
            "  printf '%s %s\\n' \"$bad\" \"${#value}\" >> offset-cal.log\n"
            "else\n"
            "  printf 'absent\\n' >> offset-cal.log\n"
            "fi\n"
            "exec /bin/sh \"$@\"\n", encoding="utf-8")
        wrapper.chmod(0o755)
        log.unlink()
        result = subprocess.run(
            [binary, "--shell", str(wrapper), "-r", "1",
             offset_command(log, "benchmark")],
            cwd=str(root), text=True, capture_output=True, timeout=25)
        assert result.returncode == 0, result.stderr
        cal_lines = cal_log.read_text(encoding="utf-8").splitlines()
        assert len(cal_lines) >= 51, len(cal_lines)
        cal_lengths = set()
        for line in cal_lines:
            fields = line.split()
            assert len(fields) == 2, line
            assert fields[0] == "0", line
            length = int(fields[1])
            assert 0 <= length < 4096, line
            cal_lengths.add(length)
        assert len(cal_lengths) > 1, cal_lengths
        records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        assert records and all(record[1] and record[3] for record in records), records
        print("ok: randomized offset presence, range, variation, override, and calibration")


def run_debug_mode_byte_cases():
    debug_report = base64.b64decode(
        "G1sxbUJlbmNobWFyayAxG1swbTogG1sxOzM3bXNsZWVwIDAuMDAxG1swbSAbWzJtKDUwIHJ1bnMp"
        "G1swbQogICAgICAgICAgICAgICAgG1szMm1tZWFuG1swbSAgICAgwrEgICAgICAgG1szMm3Pgxtb"
        "MG0gICAgICAgICAgG1szNm1taW4bWzBtICAgICDigKYgICAgIBtbMzVtbWF4G1swbQogIBtbMW1X"
        "YWxsIFRpbWUgICAgICAbWzMybTEuMCBtcxtbMG0bWzFtICDCsSAgICAgG1szMm0wLjAgbXMbWzBt"
        "G1sxbSAgICAgICAbWzM2bTEuMCBtcxtbMG0bWzFtICDigKYgICAgIBtbMzVtMS4wIG1zG1swbRtb"
        "MW0bWzBtCiAgTWVtb3J5ICAgICAgICAgG1szMm0wLjAgQhtbMG0gICDCsSAgICAgG1szMm0wLjAg"
        "QhtbMG0gICAgICAgIBtbMzZtMC4wIEIbWzBtICAg4oCmICAgICAbWzM1bTAuMCBCG1swbQpPdXRs"
        "aWVyczogV2FsbCBUaW1lIDAsIE1lbW9yeSAwCjk1JSBDSSBbbXNdOiAxLjAwMDAwMCAuLiAxLjAw"
        "MDAwMAogCg==")
    lifecycle_report = base64.b64decode(
        "G1sxbUJlbmNobWFyayAxG1swbTogG1sxOzM3bXNsZWVwIDAuMDAxG1swbSAbWzJtKDIgcnVucykb"
        "WzBtCiAgICAgICAgICAgICAgICAbWzMybW1lYW4bWzBtICAgICDCsSAgICAgICAbWzMybc+DG1sw"
        "bSAgICAgICAgICAbWzM2bW1pbhtbMG0gICAgIOKApiAgICAgG1szNW1tYXgbWzBtCiAgG1sxbVdh"
        "bGwgVGltZSAgICAgIBtbMzJtMS4wIG1zG1swbRtbMW0gIMKxICAgICAbWzMybTAuMCBtcxtbMG0b"
        "WzFtICAgICAgIBtbMzZtMS4wIG1zG1swbRtbMW0gIOKApiAgICAgG1szNW0xLjAgbXMbWzBtG1sx"
        "bRtbMG0KICBNZW1vcnkgICAgICAgICAbWzMybTAuMCBCG1swbSAgIMKxICAgICAbWzMybTAuMCBC"
        "G1swbSAgICAgICAgG1szNm0wLjAgQhtbMG0gICDigKYgICAgIBtbMzVtMC4wIEIbWzBtCk91dGxp"
        "ZXJzOiBXYWxsIFRpbWUgMCwgTWVtb3J5IDAKOTUlIENJIFttc106IDEuMDAwMDAwIC4uIDEuMDAw"
        "MDAwCiAK")
    env = os.environ.copy()
    env.pop("LC_ALL", None)
    env["LC_NUMERIC"] = "C"
    env.pop("HYPERFINE_ITERATION", None)
    result = subprocess.run(
        [binary, "--debug-mode", "--warmup", "0", "--runs", "50", "--style", "full",
         "sleep 0.001"], env=env, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, (result.returncode, result.stderr)
    assert result.stdout.encode("utf-8") == debug_report, "debug_report report bytes differ"
    assert result.stderr == "", result.stderr
    result = subprocess.run(
        [binary, "--debug-mode", "-r", "1", "badcmd"], env=env,
        text=True, capture_output=True, timeout=30)
    assert result.returncode == 1, result.returncode
    assert result.stdout == "", result.stdout
    assert result.stderr == (
        "Error: Invalid --debug-mode command 'badcmd': expected 'sleep <seconds>'\n"
    ), result.stderr
    env["HYPERFINE_ITERATION"] = "parent-sentinel"
    result = subprocess.run(
        [binary, "--debug-mode", "--warmup", "0", "--runs", "2", "--style", "full",
         "--setup", "sleep 0.001", "--prepare", "sleep 0.001",
         "--conclude", "sleep 0.001", "--cleanup", "sleep 0.001",
         "sleep 0.001"], env=env, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, (result.returncode, result.stderr)
    assert result.stdout.encode("utf-8") == lifecycle_report, "debug lifecycle report bytes differ"
    assert result.stderr == "", result.stderr
    print("ok: debug-mode iteration skip preserves exact report, error, and lifecycle bytes")


def run_decimal_boundary_case():
    with tempfile.TemporaryDirectory(prefix="hyperfart-boundary-") as temp:
        root = Path(temp)
        log = root / "boundary.log"
        script = root / "record-boundary.sh"
        script.write_text(
            "#!/bin/sh\n"
            "case \"${HYPERFINE_ITERATION:-}\" in\n"
            "  0|9|10|99|100|999|1000|warmup-0|warmup-9|warmup-10|warmup-99|warmup-100)\n"
            "    printf '%s\\n' \"$HYPERFINE_ITERATION\" >> \"$1\" ;;\n"
            "esac\n"
            "exit 0\n", encoding="utf-8")
        script.chmod(0o755)
        command = shlex.join([str(script), str(log)])
        result = subprocess.run(
            [binary, "--warmup", "101", "--runs", "1001", "--style", "none", command],
            text=True, capture_output=True, timeout=60)
        assert result.returncode == 0, (result.returncode, result.stderr)
        actual = log.read_text(encoding="utf-8").splitlines()
        expected = ["warmup-0", "warmup-9", "warmup-10", "warmup-99", "warmup-100",
                    "0", "9", "10", "99", "100", "999", "1000"]
        assert actual == expected, (actual, expected)
        print("ok: iteration decimal boundaries %s" % ",".join(expected))


run_offset_cases()
run_decimal_boundary_case()
run_debug_mode_byte_cases()

for mode in ("direct", "shell"):
    run_case(mode, None, None)
    run_case(mode, "parent", None)
    run_case(mode, None, "override")
    run_case(mode, "parent", "override")
    run_case(mode, "parent", "")
    run_case(mode, "parent-" + "p" * 4096, "override-" + "o" * 4096, expanded=True)
    run_case(mode, "parent", "override", failure=True)
