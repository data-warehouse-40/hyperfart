#!/usr/bin/env python3
"""Validate that automatic-unit report probes avoid the bare true command."""

import importlib.util
import sys
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).resolve().parent / "differential_hyperfine.py"
STYLE_NAMES = ("auto", "basic", "full", "nocolor", "color", "none")


def load_probes():
    spec = importlib.util.spec_from_file_location("differential_hyperfine", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.define_probes()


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

    if failures:
        for failure in failures:
            print("FAIL: " + failure)
        return 1
    print("ok: automatic-unit report probes use stable sleep workloads")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
