#!/usr/bin/env python3
"""Validate that automatic-unit report probes avoid the bare true command."""

import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).resolve().parent / "differential_hyperfine.py"
STYLE_NAMES = ("auto", "basic", "full", "nocolor", "color", "none")


def load_module():
    spec = importlib.util.spec_from_file_location("differential_hyperfine", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_probes():
    return load_module().define_probes()


def parse_sleep(command):
    if not command.startswith("sleep "):
        return None
    try:
        value = float(command[len("sleep "):])
    except ValueError:
        return None
    return value if value >= 0.01 else None


def main():
    probes = load_probes()
    by_id = {probe.id: probe for probe in probes}
    failures = []

    for probe in probes:
        if probe.area != "report" or "stdout" not in probe.focus:
            continue
        if probe.id == "report_units_explicit":
            if "time_wall_clock:ms" not in probe.args:
                failures.append(
                    "report_units_explicit no longer pins an explicit unit")
            continue
        if probe.args and probe.args[-1] == "true":
            failures.append(
                "%s uses bare true with automatic unit selection" % probe.id)

    style_commands = {}
    for name in STYLE_NAMES:
        probe_id = "report_style_" + name
        probe = by_id.get(probe_id)
        if probe is None:
            failures.append("missing probe %s" % probe_id)
            continue
        command = probe.args[-1] if probe.args else ""
        if parse_sleep(command) is None:
            failures.append("%s command is not a stable sleep: %r"
                            % (probe_id, command))
        style_commands[name] = command

    if len(set(style_commands.values())) > 1:
        failures.append("style probe commands differ: %r" % style_commands)
    basic = by_id.get("report_style_basic")
    if basic is None or not basic.args or basic.args[-1] != "sleep 0.05":
        failures.append("report_style_basic does not use sleep 0.05")

    for probe_id in ("metrics_permission_denied",
                     "metrics_permission_denied_all_csv"):
        probe = by_id.get(probe_id)
        if probe is None:
            failures.append("missing probe %s" % probe_id)
            continue
        if not probe.deny_perf_open:
            failures.append("%s does not enable deny_perf_open" % probe_id)
        if probe.unavailable is not None:
            failures.append("%s has unavailable reason %r"
                            % (probe_id, probe.unavailable))
    if "metrics_permission_denied_unprobed" in by_id:
        failures.append("obsolete probe metrics_permission_denied_unprobed present")

    debug_probes = {
        "debug_invalid_command": (
            ["--debug-mode", "--style", "none", "-r", "1", "badcmd"],
            ("exit", "stderr")),
        "debug_invalid_sleep_parse": (
            ["--debug-mode", "--style", "none", "-r", "1", "sleep abc"],
            ("exit", "stderr")),
        "debug_invalid_sleep_empty": (
            ["--debug-mode", "--style", "none", "-r", "1", "sleep "],
            ("exit", "stderr")),
        "debug_invalid_shell_overhead": (
            ["--debug-mode", "--style", "none", "-r", "1",
             "--shell", "badcmd", "sleep 0.1"],
            ("exit", "stderr")),
        "debug_invalid_shell_overhead_parse": (
            ["--debug-mode", "--style", "none", "-r", "1",
             "--shell", "sleep abc", "sleep 0.1"],
            ("exit", "stderr")),
        "debug_invalid_setup_command": (
            ["--debug-mode", "--style", "none", "-r", "1",
             "--setup", "badcmd", "sleep 0.1"],
            ("exit", "stderr")),
        "debug_invalid_prepare_command": (
            ["--debug-mode", "--style", "none", "-r", "1",
             "--prepare", "badcmd", "sleep 0.1"],
            ("exit", "stderr")),
        "debug_invalid_conclude_command": (
            ["--debug-mode", "--style", "none", "-r", "1",
             "--conclude", "badcmd", "sleep 0.1"],
            ("exit", "stderr")),
        "debug_invalid_cleanup_command": (
            ["--debug-mode", "--style", "none", "-r", "1",
             "--cleanup", "badcmd", "sleep 0.1"],
            ("exit", "stderr")),
        "debug_valid_lifecycle_export": (
            ["--debug-mode", "--style", "none", "-r", "1",
             "--export-json", "out.json",
             "--setup", "sleep 0.1", "--prepare", "sleep 0.2",
             "--conclude", "sleep 0.3", "--cleanup", "sleep 0.4",
             "sleep 0.5"],
            ("exit", "effects")),
    }
    for probe_id, (args, focus) in debug_probes.items():
        probe = by_id.get(probe_id)
        if probe is None:
            failures.append("missing probe %s" % probe_id)
            continue
        if probe.area != "debug":
            failures.append("%s has area %r, expected 'debug'"
                            % (probe_id, probe.area))
        if probe.args != args:
            failures.append("%s args %r do not match %r"
                            % (probe_id, probe.args, args))
        if probe.focus != focus:
            failures.append("%s focus %r does not match %r"
                            % (probe_id, probe.focus, focus))
        expected_normalize = not probe_id.startswith("debug_invalid_")
        if probe.normalize_numbers != expected_normalize:
            failures.append("%s normalize_numbers is %r, expected %r"
                            % (probe_id, probe.normalize_numbers,
                               expected_normalize))

    signal_probes = {
        "life_failure_setup_signal": "--setup",
        "life_failure_prepare_signal": "--prepare",
        "life_failure_conclude_signal": "--conclude",
        "life_failure_cleanup_signal": "--cleanup",
    }
    for probe_id, option in signal_probes.items():
        probe = by_id.get(probe_id)
        if probe is None:
            failures.append("missing probe %s" % probe_id)
            continue
        expected_args = ["-r", "1", option, "sh -c 'kill -TERM $$'", "true"]
        if probe.area != "lifecycle":
            failures.append("%s has area %r, expected 'lifecycle'"
                            % (probe_id, probe.area))
        if probe.args != expected_args:
            failures.append("%s args %r do not match %r"
                            % (probe_id, probe.args, expected_args))
        if probe.focus != ("exit", "stdout", "stderr", "effects"):
            failures.append("%s focus %r does not match expected signal focus"
                            % (probe_id, probe.focus))

    module = load_module()
    module.self_check_panic_thread_id_normalization()
    first = module.normalize_panic_thread_id(
        "thread 'main' (17) panicked at src/benchmark/executor.rs:341:9:")
    second = module.normalize_panic_thread_id(
        "thread 'main' (9999) panicked at src/benchmark/executor.rs:341:9:")
    if first != second or first != (
            "thread 'main' (<tid>) panicked at "
            "src/benchmark/executor.rs:341:9:"):
        failures.append("panic thread-id normalization changes id or text: %r"
                        % first)

    if failures:
        for failure in failures:
            print("FAIL: " + failure)
        return 1
    print("ok: automatic-unit report probes use stable sleep workloads")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
