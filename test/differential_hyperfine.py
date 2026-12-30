#!/usr/bin/env python3
"""Differential probes against a built hyperfine 2.0.X reference.

The script runs each probe in a fresh temporary directory with a sanitized
environment, normalizes volatile values, and reports match, diverge,
nondeterministic, or unavailable per probe.  A divergence is recorded, not
treated as a script failure.

Usage:
  differential_hyperfine.py --reference PATH [--candidate PATH] [--report FILE]

Options:
  --reference PATH          Built hyperfine binary to use as the reference.
  --candidate PATH          Binary under test (default: ./bin/hyperfart).
  --report FILE             Write the JSON report to FILE (default: stdout).
  --repeats N               Executions per binary per probe (default: 2).
  --timeout SECONDS         Per-probe timeout (default: 20).
  --filter TEXT             Run only probes whose id contains TEXT.
  --reference-commit SHA    Commit hash recorded in reference provenance.
  --reference-build-command TEXT
                            Build command recorded in reference provenance.
  --reference-toolchain TEXT
                            Toolchain description recorded in provenance.
"""

from __future__ import annotations

import argparse
import base64
import ctypes
import datetime
import errno
import fcntl
import hashlib
import json
import os
import platform
import pty
import re
import select
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import time
from pathlib import Path


CHILD_SCRIPT = r'''#!/usr/bin/env python3
import json, os, signal, sys


def env_snapshot():
    return {k: os.environ[k] for k in sorted(os.environ) if k.startswith("PROBE_")}


def log_record(path, record):
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def apply_behavior(behavior, iteration):
    if not behavior or behavior == "ok":
        return
    parts = behavior.split(":")
    if parts[0] == "exit":
        sys.exit(int(parts[1]))
    if parts[0] == "signal":
        os.kill(os.getpid(), int(parts[1]))
    if parts[0] == "checkprev":
        return
    if parts[0] == "fail_iter":
        target = parts[1]
        code = int(parts[2])
        if iteration == target:
            sys.exit(code)
    sys.exit(0)


def main():
    mode = sys.argv[1]
    if mode == "log":
        path = sys.argv[2]
        label = sys.argv[3]
        behavior = sys.argv[4] if len(sys.argv) > 4 else "ok"
        data = sys.stdin.read()
        iteration_present = "HYPERFINE_ITERATION" in os.environ
        iteration = os.environ.get("HYPERFINE_ITERATION")
        log_record(path, {
            "label": label,
            "iteration": iteration,
            "iteration_present": iteration_present,
            "stdin": data,
            "env": env_snapshot(),
        })
        sys.stdout.write("OUT:" + label + "\n")
        sys.stdout.flush()
        sys.stderr.write("ERR:" + label + "\n")
        sys.stderr.flush()
        apply_behavior(behavior, iteration)
        return
    if mode == "logoffset":
        path = sys.argv[2]
        label = sys.argv[3]
        behavior = sys.argv[4] if len(sys.argv) > 4 else "ok"
        data = sys.stdin.read()
        iteration = os.environ.get("HYPERFINE_ITERATION")
        offset = os.environ.get("HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET")
        prev_path = path + ".offsetprev"
        same = None
        if offset is not None and behavior == "checkprev":
            try:
                with open(prev_path, encoding="utf-8") as handle:
                    previous = handle.read()
            except OSError:
                previous = None
            if previous is not None:
                same = previous == offset
            with open(prev_path, "w", encoding="utf-8") as handle:
                handle.write(offset)
        log_record(path, {
            "label": label,
            "iteration": iteration,
            "iteration_present": "HYPERFINE_ITERATION" in os.environ,
            "stdin": data,
            "env": env_snapshot(),
            "offset_present": offset is not None,
            "offset_format_ok": None if offset is None else (
                len(offset) < 4096 and set(offset) <= {"X"}
            ),
            "offset_same_as_prev": same,
        })
        sys.stdout.write("OUT:" + label + "\n")
        sys.stdout.flush()
        sys.stderr.write("ERR:" + label + "\n")
        sys.stderr.flush()
        apply_behavior(behavior, iteration)
        return
    if mode == "argv":
        path = sys.argv[2]
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(sys.argv[3:], sort_keys=True) + "\n")
        return
    raise SystemExit("unknown child mode")


if __name__ == "__main__":
    main()
'''

SHELL_WRAPPER = r'''#!/bin/sh
printf '%s\n' "$*" >> wrapper.log
if [ "${1-}" = "-c" ] && [ "${2-}" = "" ]; then
  printf 'CALIB_OUT\n'
  printf 'CALIB_ERR\n' >&2
fi
exec /bin/sh "$@"
'''

OFFSET_WRAPPER_MAIN = r'''#!/bin/sh
if [ "${HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET+x}" = "x" ]; then
  value=$HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET
  bad=$(printf '%s' "$value" | tr -d 'X' | wc -c | tr -d ' ')
  len=${#value}
  if [ "$len" -lt 4096 ]; then len_ok=1; else len_ok=0; fi
  printf 'offset=present invalid_chars=%s len_ok=%s\n' "$bad" "$len_ok" >> wrapper-env.log
else
  printf 'offset=absent\n' >> wrapper-env.log
fi
exec /bin/sh "$@"
'''


def child_cmd(log, label, behavior="ok"):
    return shlex.join([sys.executable, "child.py", "log", log, label, behavior])


def child_offset_cmd(log, label, behavior="ok"):
    return shlex.join([sys.executable, "child.py", "logoffset", log, label, behavior])


def argv_cmd(log, *args):
    return shlex.join([sys.executable, "child.py", "argv", log, *args])


SECCOMP_ARCHES = {
    "x86_64": (0xC000003E, 298),
    "aarch64": (0xC00000B7, 241),
}
SECCOMP_RET_ALLOW = 0x7FFF0000
SECCOMP_RET_ERRNO = 0x00050000
PR_SET_NO_NEW_PRIVS = 38
PR_SET_SECCOMP = 22
SECCOMP_MODE_FILTER = 2
BPF_LD_W_ABS = 0x20
BPF_JMP_JEQ_K = 0x15
BPF_RET_K = 0x06
SECCOMP_DATA_NR_OFFSET = 0
SECCOMP_DATA_ARCH_OFFSET = 4


class _SockFilter(ctypes.Structure):
    _fields_ = [
        ("code", ctypes.c_uint16),
        ("jt", ctypes.c_uint8),
        ("jf", ctypes.c_uint8),
        ("k", ctypes.c_uint32),
    ]


class _SockFprog(ctypes.Structure):
    _fields_ = [
        ("len", ctypes.c_uint16),
        ("filter", ctypes.POINTER(_SockFilter)),
    ]


def seccomp_perf_open_spec():
    return SECCOMP_ARCHES.get(platform.machine().lower())


def seccomp_preexec_fn():
    spec = seccomp_perf_open_spec()
    if spec is None:
        raise RuntimeError("seccomp denial is not defined for architecture %s"
                           % platform.machine())
    audit_arch, syscall_nr = spec
    instructions = [
        (BPF_LD_W_ABS, 0, 0, SECCOMP_DATA_ARCH_OFFSET),
        (BPF_JMP_JEQ_K, 1, 0, audit_arch),
        (BPF_RET_K, 0, 0, SECCOMP_RET_ALLOW),
        (BPF_LD_W_ABS, 0, 0, SECCOMP_DATA_NR_OFFSET),
        (BPF_JMP_JEQ_K, 0, 1, syscall_nr),
        (BPF_RET_K, 0, 0, SECCOMP_RET_ERRNO | errno.EACCES),
        (BPF_RET_K, 0, 0, SECCOMP_RET_ALLOW),
    ]
    filters = (_SockFilter * len(instructions))(*[
        _SockFilter(code, jt, jf, k) for code, jt, jf, k in instructions
    ])
    program = _SockFprog(len(filters), ctypes.cast(
        filters, ctypes.POINTER(_SockFilter)))
    keepalive = (filters, program)
    program_ptr = ctypes.cast(ctypes.pointer(program), ctypes.c_void_p).value
    libc = ctypes.CDLL(None, use_errno=True)
    prctl = libc.prctl
    prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                      ctypes.c_ulong, ctypes.c_ulong]
    prctl.restype = ctypes.c_int

    def install():
        _keepalive = keepalive
        ctypes.set_errno(0)
        if prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
            error = ctypes.get_errno()
            raise OSError(error, "prctl(PR_SET_NO_NEW_PRIVS): "
                          + os.strerror(error))
        ctypes.set_errno(0)
        if prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, program_ptr,
                 0, 0) != 0:
            error = ctypes.get_errno()
            raise OSError(error, "prctl(PR_SET_SECCOMP): "
                          + os.strerror(error))

    return install


class Probe:
    def __init__(self, ident, area, description, args, *, focus=None, files=None,
                 stdin=None, env=None, pty_width=None, stderr_pty_width=None,
                 stderr_resize_width=None, stderr_resize_trigger=None,
                 progress=False, timeout=20.0, normalize_numbers=True,
                 platforms=None, unavailable=None, notes="",
                 deny_perf_open=False):
        self.id = ident
        self.area = area
        self.description = description
        self.args = list(args)
        self.focus = tuple(focus) if focus else ("exit", "stdout", "stderr", "effects")
        self.files = dict(files or {})
        self.stdin = stdin
        self.env = dict(env or {})
        self.pty_width = pty_width
        self.stderr_pty_width = stderr_pty_width
        self.stderr_resize_width = stderr_resize_width
        self.stderr_resize_trigger = stderr_resize_trigger
        self.progress = progress
        self.timeout = timeout
        self.normalize_numbers = normalize_numbers
        self.platforms = platforms
        self.unavailable = unavailable
        self.notes = notes
        self.deny_perf_open = deny_perf_open


def define_probes():
    probes = []
    add = probes.append

    # ---------------- CLI surface and parsing ----------------
    a = "cli"
    add(Probe("cli_help_long", a, "--help output and exit status", ["--help"],
              focus=("exit", "stdout", "stderr"), normalize_numbers=False))
    add(Probe("cli_help_short", a, "-h output and exit status", ["-h"],
              focus=("exit", "stdout", "stderr"), normalize_numbers=False))
    add(Probe("cli_version_long", a, "--version output and exit status", ["--version"],
              focus=("exit", "stdout", "stderr"), normalize_numbers=False))
    add(Probe("cli_version_short", a, "-V output and exit status", ["-V"],
              focus=("exit", "stdout", "stderr"), normalize_numbers=False))
    add(Probe("cli_help_with_command", a, "--help before a command", ["--help", "true"],
              focus=("exit", "stdout", "stderr"), normalize_numbers=False))
    add(Probe("cli_version_with_command", a, "--version before a command", ["--version", "true"],
              focus=("exit", "stdout", "stderr"), normalize_numbers=False))
    add(Probe("cli_unknown_long", a, "unknown long option", ["--bogus", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_unknown_short", a, "unknown short option", ["-Z", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_missing_command", a, "no command given", [],
              focus=("exit", "stderr")))
    add(Probe("cli_empty_command", a, "empty command argument", ["-r", "1", ""],
              focus=("exit", "stderr")))
    add(Probe("cli_whitespace_command", a, "whitespace-only command argument",
              ["-r", "1", "   "], focus=("exit", "stderr")))
    add(Probe("cli_double_dash", a, "-- ends option parsing", ["-r", "1", "--", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_equals_runs_warmup", a, "--runs= and --warmup= equals forms",
              ["--runs=10", "--warmup=0", "true"], focus=("exit", "stderr")))
    add(Probe("cli_equals_metrics", a, "--metrics= equals form",
              ["--runs=10", "--metrics=time", "true"], focus=("exit", "stderr")))
    add(Probe("cli_equals_lifecycle", a, "lifecycle long equals forms",
              ["--runs=10", "--setup=true", "--prepare=true", "--conclude=true",
               "--cleanup=true", "true"], focus=("exit", "stderr")))
    add(Probe("cli_equals_env", a, "--env= equals form",
              ["--runs=10", "--env=A=1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_equals_command_name", a, "--command-name= equals form",
              ["--runs=10", "--command-name=x", "true"], focus=("exit", "stderr")))
    add(Probe("cli_equals_output_input", a, "--output= and --input= equals forms",
              ["--runs=10", "--output=null", "--input=null", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_equals_ignore_failure", a, "--ignore-failure= equals form",
              ["--runs=10", "--ignore-failure=all-non-zero", "false"], focus=("exit",)))
    add(Probe("cli_equals_param_list", a, "--parameter-list= equals form",
              ["--parameter-list=x", "a,b", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_equals_param_scan", a, "--parameter-scan= equals form",
              ["--parameter-scan=n", "1", "2", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_short_attached_runs", a, "attached short value -r1",
              ["-r1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_short_equals_runs", a, "short equals value -r=1",
              ["-r=1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_short_attached_warmup", a, "attached short value -w0",
              ["-w0", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_short_attached_name", a, "attached short value -nfoo",
              ["-r", "10", "-nfoo", "true"], focus=("exit", "stderr")))
    add(Probe("cli_short_attached_prepare", a, "attached short value -ptrue",
              ["-r", "10", "-ptrue", "true"], focus=("exit", "stderr")))
    add(Probe("cli_short_attached_ignore", a, "attached short form -i=all-non-zero",
              ["-r", "10", "-i=all-non-zero", "false"], focus=("exit",)))
    add(Probe("cli_ignore_failure_separate_token", a, "-i followed by a separate token",
              ["-r", "1", "-i", "false"], focus=("exit",)))
    add(Probe("cli_ignore_failure_empty_equals", a, "empty -i= value",
              ["-r", "1", "-i=", "false"], focus=("exit", "stderr")))
    add(Probe("cli_ignore_failure_whitespace_codes", a, "whitespace around ignore-failure codes",
              ["-r", "1", "--ignore-failure= 1 , 2 ", "sh -c 'exit 1'"],
              focus=("exit", "stderr")))
    add(Probe("cli_ignore_failure_out_of_range_code", a, "ignore-failure code above 255",
              ["-r", "1", "--ignore-failure=256", "false"], focus=("exit", "stderr")))
    add(Probe("cli_repeated_runs", a, "repeated --runs option",
              ["-r", "1", "-r", "2", "true"], focus=("exit", "stderr")))
    add(Probe("cli_repeated_warmup", a, "repeated --warmup option",
              ["-w", "0", "-w", "0", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_repeated_metrics", a, "repeated --metrics option",
              ["--metrics", "default", "--metrics", "default", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_repeated_style", a, "repeated --style option",
              ["--style", "none", "--style", "basic", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_repeated_shell_long", a, "repeated --shell option",
              ["--shell", "sh", "--shell", "sh", "-r", "1", "sleep 0.02"],
              focus=("exit", "stderr"), timeout=25.0))
    add(Probe("cli_repeated_shell_short", a, "repeated -S option",
              ["-S", "-S", "-r", "1", "true"], focus=("exit",)))
    add(Probe("cli_repeated_no_shell_short", a, "repeated -N option",
              ["-N", "-N", "-r", "1", "true"], focus=("exit",)))
    add(Probe("cli_repeated_show_output", a, "repeated --show-output option",
              ["--show-output", "--show-output", "-r", "10", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_conflict_runs_min", a, "--runs conflicts with --min-runs",
              ["-r", "1", "-m", "2", "true"], focus=("exit",)))
    add(Probe("cli_conflict_runs_max", a, "--runs conflicts with --max-runs",
              ["-r", "1", "-M", "2", "true"], focus=("exit",)))
    add(Probe("cli_conflict_min_max", a, "--min-runs above --max-runs",
              ["-m", "2", "-M", "1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_conflict_shell_short", a, "-S conflicts with -N",
              ["-S", "-N", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_conflict_shell_long", a, "-S conflicts with --shell",
              ["-S", "--shell", "sh", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_conflict_no_shell_long", a, "-N conflicts with --shell",
              ["-N", "--shell", "sh", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_conflict_show_output_output", a, "--show-output conflicts with --output",
              ["--show-output", "--output", "null", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_conflict_show_output_style", a, "--show-output conflicts with --style",
              ["--show-output", "--style", "none", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_show_output_equals", a, "--show-output= value rejected",
              ["--show-output=1", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_hidden_reference_value", a, "hidden --reference with value",
              ["--reference", "true", "true"], focus=("exit", "stderr")))
    add(Probe("cli_hidden_reference_bare", a, "hidden --reference without value",
              ["--reference", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_hidden_min_benchmarking_time", a, "hidden --min-benchmarking-time",
              ["--min-benchmarking-time", "0", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("cli_hidden_debug_mode", a, "hidden --debug-mode",
              ["--debug-mode", "--style", "none", "-r", "1", "sleep 0.1"],
              focus=("exit", "stderr")))
    add(Probe("cli_abbrev_option", a, "abbreviated long option rejected",
              ["--run", "1", "true"], focus=("exit", "stderr")))
    add(Probe("cli_short_n_equals", a, "-n= equals form",
              ["-r", "1", "-n=foo", "true"], focus=("exit", "stderr")))
    add(Probe("cli_standalone_unit_option", a, "standalone --unit option absent in both tools",
              ["--unit", "ms", "-r", "1", "true"], focus=("exit", "stderr")))

    # ---------------- Exits and diagnostics ----------------
    a = "exits"
    add(Probe("exit_runs_zero", a, "runs 0 rejected", ["-r", "0", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_runs_negative", a, "negative runs rejected", ["-r", "-1", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_warmup_negative", a, "negative warmup rejected",
              ["-w", "-1", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_runs_noninteger", a, "non-integer runs rejected",
              ["-r", "abc", "true"], focus=("exit", "stderr")))
    add(Probe("exit_missing_runs_value", a, "missing --runs value", ["--runs"],
              focus=("exit", "stderr")))
    add(Probe("exit_missing_warmup_value", a, "missing -w value", ["-w"],
              focus=("exit", "stderr")))
    add(Probe("exit_no_command_after_options", a, "option given without command",
              ["-r", "1"], focus=("exit", "stderr")))
    add(Probe("exit_shell_empty", a, "empty --shell value",
              ["--shell", "", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_shell_whitespace", a, "whitespace-only --shell value",
              ["--shell", "   ", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_shell_unterminated", a, "unterminated quote in --shell",
              ["--shell", "'unterminated", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_guard_operator", a, "unquoted operator guard diagnostic",
              ["-r", "1", "rm -rf cache/ && ./my_command"],
              focus=("exit", "stdout", "stderr")))
    add(Probe("exit_guard_assignment", a, "leading assignment guard diagnostic",
              ["-r", "1", "A=1 echo hi"], focus=("exit", "stdout", "stderr")))
    add(Probe("exit_runtime_not_found", a, "spawn of missing command",
              ["-r", "10", "nonexistent-command-xyz"],
              focus=("exit", "stdout", "stderr")))
    add(Probe("exit_metrics_unknown", a, "unknown metric diagnostic",
              ["--metrics", "bogus", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_metrics_unit_invalid", a, "invalid metric unit diagnostic",
              ["--metrics", "time_wall_clock:NS", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_metrics_unit_mismatch", a, "unit for wrong metric kind",
              ["--metrics", "time_wall_clock:MiB", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_metrics_empty", a, "empty --metrics value",
              ["--metrics", "", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_metrics_duplicate", a, "duplicate metric selection",
              ["--metrics", "time_wall_clock,time_wall_clock", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_metrics_preset_unit", a, "preset combined with unit",
              ["--metrics", "time:ms", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_metrics_missing_value", a, "missing --metrics value",
              ["--metrics"], focus=("exit", "stderr")))
    add(Probe("exit_input_missing", a, "missing --input file",
              ["--input", "missing", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_input_missing_equals", a, "missing --input= file",
              ["--input=missing", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_output_policy_invalid", a, "single-component --output path",
              ["--output", "foo", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_ignore_failure_bad_mode", a, "non-numeric ignore-failure mode",
              ["--ignore-failure=abc", "-r", "1", "false"], focus=("exit", "stderr")))
    add(Probe("exit_export_missing_dir", a, "export into missing directory",
              ["--export-json", "missing/out.json", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_export_directory_path", a, "export path is a directory",
              ["--export-json", ".", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_export_empty_path", a, "empty export path",
              ["--export-json", "", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_export_missing_value", a, "missing export value",
              ["--export-json"], focus=("exit", "stderr")))
    add(Probe("exit_export_duplicate", a, "duplicate export option",
              ["--export-json", "a.json", "--export-json", "b.json", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_env_bad_assignment", a, "env value without equals",
              ["--env", "NOEQUALS", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_env_bad_name", a, "invalid env variable name",
              ["--env", "1A=2", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_env_missing_value", a, "missing --env value", ["--env"],
              focus=("exit", "stderr")))
    add(Probe("exit_param_scan_bad_number", a, "non-numeric parameter scan bound",
              ["-P", "n", "a", "b", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_param_scan_empty_range", a, "parameter scan min above max",
              ["-P", "n", "3", "1", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_param_scan_zero_step", a, "parameter scan zero step",
              ["-P", "n", "1", "3", "-D", "0", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_param_scan_negative_step", a, "parameter scan negative step",
              ["-P", "n", "1", "3", "-D", "-1", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_param_scan_decimal_no_step", a, "decimal scan without step",
              ["-P", "d", "0.1", "0.3", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_param_scan_too_large", a, "parameter scan above 100000 values",
              ["-P", "n", "0", "100000", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_param_scan_missing_values", a, "incomplete -P arguments",
              ["-P", "n", "1"], focus=("exit", "stderr")))
    add(Probe("exit_param_list_duplicate_name", a, "duplicate --parameter-list name",
              ["-L", "x", "a,b", "-L", "x", "c,d", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_param_list_step_conflict", a, "-L conflicts with -D",
              ["-L", "x", "a,b", "-D", "1", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_param_step_without_scan", a, "-D without -P",
              ["-D", "1", "-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("exit_prepare_count_mismatch", a, "wrong number of --prepare values",
              ["-r", "1", "-p", "true", "-p", "true", "true", "true", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_conclude_count_mismatch", a, "wrong number of --conclude values",
              ["-r", "1", "-C", "true", "-C", "true", "true", "true", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_output_count_mismatch", a, "wrong number of --output values",
              ["-r", "1", "--output", "null", "--output", "null",
               "true", "true", "true"], focus=("exit", "stderr")))
    add(Probe("exit_env_count_mismatch", a, "wrong number of --env values",
              ["-r", "1", "--env", "A=1", "--env", "A=2",
               "true", "true", "true"], focus=("exit", "stderr")))
    add(Probe("exit_name_too_many", a, "more command names than commands",
              ["-r", "1", "-n", "a", "-n", "b", "true"], focus=("exit", "stderr")))
    add(Probe("exit_name_count_expanded", a, "name count mismatch with parameters",
              ["-L", "x", "1,2", "-r", "1", "-n", "a", "-n", "b", "-n", "c", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_setup_repeated", a, "repeated --setup",
              ["-r", "1", "-s", "true", "-s", "true", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_cleanup_repeated", a, "repeated --cleanup",
              ["-r", "1", "-c", "true", "-c", "true", "true"],
              focus=("exit", "stderr")))
    add(Probe("exit_missing_command_after_dd", a, "no command after --",
              ["-r", "1", "--"], focus=("exit", "stderr")))
    add(Probe("diagnostics_error_prefix_full", a,
              "full-style Error: prefix color on an invalid metric",
              ["--style", "full", "--metrics", "bogus", "true"],
              focus=("exit", "stderr"), normalize_numbers=False))

    # ---------------- Child streams ----------------
    a = "streams"
    files_in = {"input.txt": "FILE-DATA\n"}
    add(Probe("stream_stdin_default", a, "default child stdin is empty",
              ["-r", "1", child_cmd("events.jsonl", "bench")],
              focus=("exit", "effects"), stdin="PARENT-STDIN\n",
              env={"PROBE_A": None}))
    add(Probe("stream_stdin_input_null", a, "--input null leaves child stdin empty",
              ["--input", "null", "-r", "1", child_cmd("events.jsonl", "bench")],
              focus=("exit", "effects"), stdin="PARENT-STDIN\n"))
    add(Probe("stream_stdin_input_file", a, "--input FILE feeds file content",
              ["--input", "input.txt", "-r", "1", child_cmd("events.jsonl", "bench")],
              focus=("exit", "effects"), files=files_in, stdin="PARENT-STDIN\n"))
    add(Probe("stream_stdout_suppressed", a, "child stdout/stderr suppressed by default",
              ["-r", "1", child_cmd("events.jsonl", "bench")],
              focus=("exit", "stdout_markers", "stderr_markers", "effects")))
    add(Probe("stream_show_output", a, "--show-output inherits child stdout/stderr",
              ["-r", "1", "--show-output", child_cmd("events.jsonl", "bench")],
              focus=("exit", "stdout_markers", "stderr_markers", "effects")))
    add(Probe("stream_output_null", a, "--output=null policy",
              ["--output=null", "-r", "1", child_cmd("events.jsonl", "bench")],
              focus=("exit", "stdout_markers", "stderr_markers")))
    add(Probe("stream_output_pipe", a, "--output=pipe policy",
              ["--output=pipe", "-r", "1", child_cmd("events.jsonl", "bench")],
              focus=("exit", "stdout_markers", "stderr_markers")))
    add(Probe("stream_output_inherit", a, "--output=inherit policy",
              ["--output=inherit", "-r", "1", child_cmd("events.jsonl", "bench")],
              focus=("exit", "stdout_markers", "stderr_markers")))
    add(Probe("stream_output_file", a, "--output file captures stdout only",
              ["--output=./captured.log", "-r", "1",
               child_cmd("events.jsonl", "bench")],
              focus=("exit", "effects")))
    add(Probe("stream_output_file_truncates", a, "--output file is recreated per run",
              ["--output=./captured.log", "-r", "2",
               child_cmd("events.jsonl", "bench")],
              focus=("exit", "effects")))
    add(Probe("stream_output_per_command", a, "per-command --output policies",
              ["--output=./one.log", "--output=./two.log", "-r", "1",
               child_cmd("events.jsonl", "one"), child_cmd("events.jsonl", "two")],
              focus=("exit", "effects")))
    add(Probe("stream_lifecycle_suppressed", a, "lifecycle child streams suppressed by default",
              ["-w", "1", "-r", "1",
               "--setup", child_cmd("events.jsonl", "setup"),
               "--prepare", child_cmd("events.jsonl", "prepare"),
               "--conclude", child_cmd("events.jsonl", "conclude"),
               "--cleanup", child_cmd("events.jsonl", "cleanup"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "stdout_markers", "stderr_markers", "effects")))
    add(Probe("stream_lifecycle_show_output", a, "lifecycle child streams inherited with --show-output",
              ["-w", "1", "-r", "1", "--show-output",
               "--setup", child_cmd("events.jsonl", "setup"),
               "--prepare", child_cmd("events.jsonl", "prepare"),
               "--conclude", child_cmd("events.jsonl", "conclude"),
               "--cleanup", child_cmd("events.jsonl", "cleanup"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "stdout_markers", "stderr_markers", "effects")))
    add(Probe("stream_warmup_recorded_markers", a, "warmup and recorded child stream markers",
              ["-w", "1", "-r", "2", "--show-output",
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "stdout_markers", "stderr_markers", "effects")))
    add(Probe("stream_calibration_suppressed", a, "shell calibration output suppressed",
              ["--shell", "./shell-wrapper", "--show-output", "-r", "1",
               child_cmd("events.jsonl", "bench")],
              files={"shell-wrapper": (SHELL_WRAPPER, 0o755)},
              focus=("exit", "stdout_markers", "stderr_markers", "effects"),
              timeout=25.0))
    add(Probe("stream_output_warmup_lifecycle_policy", a, "--output policy applies to lifecycle and warmup",
              ["--output=./captured.log", "-w", "1", "-r", "1",
               "--setup", child_cmd("events.jsonl", "setup"),
               "--prepare", child_cmd("events.jsonl", "prepare"),
               "--conclude", child_cmd("events.jsonl", "conclude"),
               "--cleanup", child_cmd("events.jsonl", "cleanup"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "effects")))

    # ---------------- Iteration environment and precedence ----------------
    a = "iteration"
    add(Probe("iter_warmup_recorded_direct", a, "warmup and recorded iteration values in direct mode",
              ["-w", "2", "-r", "2", child_cmd("events.jsonl", "bench")],
              focus=("exit", "effects")))
    add(Probe("iter_warmup_recorded_shell", a, "warmup and recorded iteration values in shell mode",
              ["-S", "-w", "2", "-r", "2", child_cmd("events.jsonl", "bench")],
              focus=("exit", "effects"), timeout=25.0))
    add(Probe("iter_lifecycle_parent_direct", a, "lifecycle iteration values with parent value",
              ["-w", "1", "-r", "2",
               "--setup", child_cmd("events.jsonl", "setup"),
               "--prepare", child_cmd("events.jsonl", "prepare"),
               "--conclude", child_cmd("events.jsonl", "conclude"),
               "--cleanup", child_cmd("events.jsonl", "cleanup"),
               child_cmd("events.jsonl", "benchmark")],
              env={"HYPERFINE_ITERATION": "parent"}, focus=("exit", "effects")))
    add(Probe("iter_lifecycle_parent_shell", a, "lifecycle iteration values with parent value in shell mode",
              ["-S", "-w", "1", "-r", "2",
               "--setup", child_cmd("events.jsonl", "setup"),
               "--prepare", child_cmd("events.jsonl", "prepare"),
               "--conclude", child_cmd("events.jsonl", "conclude"),
               "--cleanup", child_cmd("events.jsonl", "cleanup"),
               child_cmd("events.jsonl", "benchmark")],
              env={"HYPERFINE_ITERATION": "parent"}, focus=("exit", "effects"),
              timeout=25.0))
    add(Probe("iter_env_override_lifecycle", a, "--env overrides iteration for non-benchmark phases",
              ["--env", "HYPERFINE_ITERATION=override PROBE_A=one",
               "-w", "1", "-r", "2",
               "--setup", child_cmd("events.jsonl", "setup"),
               "--prepare", child_cmd("events.jsonl", "prepare"),
               "--conclude", child_cmd("events.jsonl", "conclude"),
               "--cleanup", child_cmd("events.jsonl", "cleanup"),
               child_cmd("events.jsonl", "benchmark")],
              env={"HYPERFINE_ITERATION": "parent", "PROBE_B": "inherited"},
              focus=("exit", "effects")))
    add(Probe("iter_env_empty_override", a, "empty --env HYPERFINE_ITERATION value",
              ["--env", "HYPERFINE_ITERATION=", "-w", "1", "-r", "2",
               "--setup", child_cmd("events.jsonl", "setup"),
               "--cleanup", child_cmd("events.jsonl", "cleanup"),
               child_cmd("events.jsonl", "benchmark")],
              env={"HYPERFINE_ITERATION": "parent"}, focus=("exit", "effects")))
    add(Probe("iter_expanded_params_restart", a, "iteration numbering restarts per expanded benchmark",
              ["-L", "item", "a,b", "-w", "1", "-r", "2",
               "--env", "PROBE_A={item}",
               "--setup", child_cmd("events.jsonl", "setup-{item}"),
               "--cleanup", child_cmd("events.jsonl", "cleanup-{item}"),
               child_cmd("events.jsonl", "{item}")],
              focus=("exit", "effects")))
    add(Probe("iter_expanded_env_per_command", a, "per-command --env value applies to each expanded command",
              ["-L", "item", "a,b", "-r", "1",
               "--env", "PROBE_A=first", "--env", "PROBE_A=second",
               child_cmd("events.jsonl", "{item}")],
              focus=("exit", "effects")))
    add(Probe("iter_offset_presence_direct", a, "randomized environment offset on all child launches",
              ["-w", "1", "-r", "1",
               "--setup", child_offset_cmd("offset.jsonl", "setup"),
               "--prepare", child_offset_cmd("offset.jsonl", "prepare"),
               "--conclude", child_offset_cmd("offset.jsonl", "conclude"),
               "--cleanup", child_offset_cmd("offset.jsonl", "cleanup"),
               child_offset_cmd("offset.jsonl", "benchmark")],
              focus=("exit", "effects")))
    add(Probe("iter_offset_varies", a, "randomized offset differs across child launches",
              ["-r", "3", child_offset_cmd("offset.jsonl", "benchmark", "checkprev")],
              focus=("exit", "effects")))
    add(Probe("iter_offset_shell_calibration", a, "randomized offset on shell calibration launches",
              ["--shell", "./offset-wrapper", "-r", "1",
               child_cmd("events.jsonl", "bench")],
              files={"offset-wrapper": (OFFSET_WRAPPER_MAIN, 0o755)},
              focus=("exit", "effects"), timeout=25.0))

    # ---------------- Lifecycle commands ----------------
    a = "lifecycle"
    add(Probe("life_order_direct", a, "lifecycle order in direct mode",
              ["-w", "1", "-r", "2",
               "--setup", child_cmd("events.jsonl", "setup"),
               "--prepare", child_cmd("events.jsonl", "prepare"),
               "--conclude", child_cmd("events.jsonl", "conclude"),
               "--cleanup", child_cmd("events.jsonl", "cleanup"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "effects")))
    add(Probe("life_order_shell", a, "lifecycle order in shell mode",
              ["-S", "-w", "1", "-r", "2",
               "--setup", child_cmd("events.jsonl", "setup"),
               "--prepare", child_cmd("events.jsonl", "prepare"),
               "--conclude", child_cmd("events.jsonl", "conclude"),
               "--cleanup", child_cmd("events.jsonl", "cleanup"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "effects"), timeout=25.0))
    add(Probe("life_shell_selection_custom", a, "custom shell used for benchmark and lifecycle commands",
              ["--shell", "./shell-wrapper", "-r", "1",
               "--setup", "true", "--prepare", "true",
               "--conclude", "true", "--cleanup", "true", "true"],
              files={"shell-wrapper": (SHELL_WRAPPER, 0o755)},
              focus=("exit", "effects"), timeout=25.0))
    add(Probe("life_direct_mode_uses_shell", a, "lifecycle commands use a shell in direct mode",
              ["-r", "1",
               "--setup", "printf 'setup\\n' >> life.log",
               "--prepare", "printf 'prepare\\n' >> life.log",
               "--conclude", "printf 'conclude\\n' >> life.log",
               "--cleanup", "printf 'cleanup\\n' >> life.log",
               "true"], focus=("exit", "effects")))
    add(Probe("life_parameters_substitution", a, "parameter substitution in lifecycle commands",
              ["-L", "x", "a,b", "-r", "1",
               "--setup", child_cmd("events.jsonl", "setup-{x}"),
               "--prepare", child_cmd("events.jsonl", "prepare-{x}"),
               "--conclude", child_cmd("events.jsonl", "conclude-{x}"),
               "--cleanup", child_cmd("events.jsonl", "cleanup-{x}"),
               child_cmd("events.jsonl", "benchmark-{x}")],
              focus=("exit", "effects")))
    add(Probe("life_env_visibility", a, "environment overrides reach lifecycle and benchmark commands",
              ["--env", "PROBE_A=one", "-r", "1",
               "--setup", child_cmd("events.jsonl", "setup"),
               "--prepare", child_cmd("events.jsonl", "prepare"),
               "--conclude", child_cmd("events.jsonl", "conclude"),
               "--cleanup", child_cmd("events.jsonl", "cleanup"),
               child_cmd("events.jsonl", "benchmark")],
              env={"PROBE_B": "parent"}, focus=("exit", "effects")))
    add(Probe("life_failure_setup", a, "setup failure stops before runs and emits no report",
              ["-r", "1", "--setup", child_cmd("events.jsonl", "setup", "exit:5"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "stdout", "effects")))
    add(Probe("life_failure_setup_export", a, "setup failure export file state",
              ["-r", "1", "--export-json", "out.json",
               "--setup", child_cmd("events.jsonl", "setup", "exit:5"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "stdout", "effects")))
    add(Probe("life_failure_prepare", a, "prepare failure stops before benchmark",
              ["-r", "1", "--prepare", child_cmd("events.jsonl", "prepare", "exit:6"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "stdout", "effects")))
    add(Probe("life_failure_conclude", a, "conclude failure stops before report",
              ["-r", "1", "--conclude", child_cmd("events.jsonl", "conclude", "exit:7"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "stdout", "effects")))
    add(Probe("life_failure_benchmark", a, "benchmark failure stops session",
              ["-r", "1", child_cmd("events.jsonl", "benchmark", "exit:7")],
              focus=("exit", "stdout", "effects")))
    add(Probe("life_failure_cleanup", a, "cleanup failure report state",
              ["-r", "1", "--cleanup", child_cmd("events.jsonl", "cleanup", "exit:8"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "stdout", "effects")))
    add(Probe("life_failure_cleanup_export", a, "cleanup failure export file state",
              ["-r", "1", "--export-json", "out.json",
               "--cleanup", child_cmd("events.jsonl", "cleanup", "exit:8"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "stdout", "effects")))
    add(Probe("life_ignore_failure_lifecycle", a, "--ignore-failure does not ignore lifecycle failures",
              ["-r", "1", "-i", "--setup", child_cmd("events.jsonl", "setup", "exit:5"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "effects")))
    add(Probe("life_prepare_warmup_count", a, "prepare and conclude run around warmup and recorded runs",
              ["-w", "2", "-r", "2",
               "--prepare", child_cmd("events.jsonl", "prepare"),
               "--conclude", child_cmd("events.jsonl", "conclude"),
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "effects")))
    add(Probe("life_failure_setup_signal", a, "setup terminated by SIGTERM",
              ["-r", "1", "--setup", "sh -c 'kill -TERM $$'", "true"],
              focus=("exit", "stdout", "stderr", "effects")))
    add(Probe("life_failure_prepare_signal", a, "prepare terminated by SIGTERM",
              ["-r", "1", "--prepare", "sh -c 'kill -TERM $$'", "true"],
              focus=("exit", "stdout", "stderr", "effects")))
    add(Probe("life_failure_conclude_signal", a, "conclude terminated by SIGTERM",
              ["-r", "1", "--conclude", "sh -c 'kill -TERM $$'", "true"],
              focus=("exit", "stdout", "stderr", "effects")))
    add(Probe("life_failure_cleanup_signal", a, "cleanup terminated by SIGTERM",
              ["-r", "1", "--cleanup", "sh -c 'kill -TERM $$'", "true"],
              focus=("exit", "stdout", "stderr", "effects")))

    # ---------------- Debug inputs ----------------
    a = "debug"
    add(Probe("debug_invalid_command", a, "invalid debug benchmark command",
              ["--debug-mode", "--style", "none", "-r", "1", "badcmd"],
              focus=("exit", "stderr"), normalize_numbers=False))
    add(Probe("debug_invalid_sleep_parse", a, "malformed debug sleep seconds",
              ["--debug-mode", "--style", "none", "-r", "1", "sleep abc"],
              focus=("exit", "stderr"), normalize_numbers=False))
    add(Probe("debug_invalid_sleep_empty", a, "empty debug sleep seconds",
              ["--debug-mode", "--style", "none", "-r", "1", "sleep "],
              focus=("exit", "stderr"), normalize_numbers=False))
    add(Probe("debug_invalid_shell_overhead", a, "invalid debug custom shell overhead",
              ["--debug-mode", "--style", "none", "-r", "1",
               "--shell", "badcmd", "sleep 0.1"],
              focus=("exit", "stderr"), normalize_numbers=False))
    add(Probe("debug_invalid_shell_overhead_parse", a, "malformed debug shell overhead sleep",
              ["--debug-mode", "--style", "none", "-r", "1",
               "--shell", "sleep abc", "sleep 0.1"],
              focus=("exit", "stderr"), normalize_numbers=False))
    add(Probe("debug_invalid_setup_command", a, "invalid debug setup command",
              ["--debug-mode", "--style", "none", "-r", "1",
               "--setup", "badcmd", "sleep 0.1"],
              focus=("exit", "stderr"), normalize_numbers=False))
    add(Probe("debug_invalid_prepare_command", a, "invalid debug prepare command",
              ["--debug-mode", "--style", "none", "-r", "1",
               "--prepare", "badcmd", "sleep 0.1"],
              focus=("exit", "stderr"), normalize_numbers=False))
    add(Probe("debug_invalid_conclude_command", a, "invalid debug conclude command",
              ["--debug-mode", "--style", "none", "-r", "1",
               "--conclude", "badcmd", "sleep 0.1"],
              focus=("exit", "stderr"), normalize_numbers=False))
    add(Probe("debug_invalid_cleanup_command", a, "invalid debug cleanup command",
              ["--debug-mode", "--style", "none", "-r", "1",
               "--cleanup", "badcmd", "sleep 0.1"],
              focus=("exit", "stderr"), normalize_numbers=False))
    add(Probe("debug_valid_lifecycle_export", a, "valid debug lifecycle commands with JSON export",
              ["--debug-mode", "--style", "none", "-r", "1",
               "--export-json", "out.json",
               "--setup", "sleep 0.1", "--prepare", "sleep 0.2",
               "--conclude", "sleep 0.3", "--cleanup", "sleep 0.4",
               "sleep 0.5"],
              focus=("exit", "effects")))

    # ---------------- Run-count selection and bounds ----------------
    a = "runs"
    add(Probe("runs_exact_count", a, "exact -r count observed by child log",
              ["-r", "3", child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "effects")))
    add(Probe("runs_exact_with_warmup", a, "warmup excluded from recorded count",
              ["-w", "2", "-r", "3", child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "effects")))
    add(Probe("runs_equals_count", a, "exact --runs= count",
              ["--runs=2", child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "effects")))
    add(Probe("runs_auto_default_debug", a, "default automatic selection estimate in debug mode",
              ["--debug-mode", "--style", "none", "--export-json", "out.json", "sleep 0.1"],
              focus=("exit", "stderr", "effects")))
    add(Probe("runs_auto_min_time_and_min_runs_debug", a, "min-benchmarking-time and min-runs in debug mode",
              ["--debug-mode", "--style", "none", "--min-benchmarking-time", "0.25",
               "-m", "5", "-M", "10", "--export-json", "out.json", "sleep 0.1"],
              focus=("exit", "stderr", "effects")))
    add(Probe("runs_auto_max_bound_debug", a, "max-runs cap in debug mode",
              ["--debug-mode", "--style", "none", "--min-benchmarking-time", "3",
               "-M", "20", "--export-json", "out.json", "sleep 0.1"],
              focus=("exit", "stderr", "effects")))
    add(Probe("runs_max_alone_lowers_min", a, "max-runs alone lowers default minimum",
              ["-M", "2", child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "effects")))
    add(Probe("runs_min_alone", a, "min-runs alone with zero minimum time",
              ["-m", "3", "--min-benchmarking-time", "0",
               child_cmd("events.jsonl", "benchmark")],
              focus=("exit", "effects")))
    add(Probe("runs_debug_prepare_overhead", a, "preparation overhead lowers run count",
              ["--debug-mode", "--style", "none", "--min-benchmarking-time", "1",
               "-m", "1", "-M", "5", "--prepare", "sleep 0.4",
               "--export-json", "out.json", "sleep 0.2"],
              focus=("exit", "stderr", "effects")))
    add(Probe("runs_debug_conclude_overhead", a, "conclusion overhead lowers run count",
              ["--debug-mode", "--style", "none", "--min-benchmarking-time", "1",
               "-m", "1", "-M", "5", "--conclude", "sleep 0.4",
               "--export-json", "out.json", "sleep 0.2"],
              focus=("exit", "stderr", "effects")))
    add(Probe("runs_debug_shell_overhead", a, "shell overhead lowers run count in debug mode",
              ["--debug-mode", "--style", "none", "--min-benchmarking-time", "1",
               "-m", "1", "-M", "5", "--shell", "sleep 0.3",
               "--export-json", "out.json", "sleep 0.2"],
              focus=("exit", "stderr", "effects")))
    add(Probe("runs_debug_min_max_range", a, "min-runs and max-runs bound debug selection",
              ["--debug-mode", "--style", "none", "--min-benchmarking-time", "0",
               "-m", "2", "-M", "4", "--export-json", "out.json", "sleep 0.1"],
              focus=("exit", "stderr", "effects")))
    add(Probe("runs_min_zero", a, "-m 0 rejected", ["-m", "0", "true"],
              focus=("exit", "stderr")))
    add(Probe("runs_max_zero", a, "-M 0 rejected", ["-M", "0", "true"],
              focus=("exit", "stderr")))

    # ---------------- Metrics and units ----------------
    a = "metrics"
    for metric in ("time_wall_clock", "time_cpu", "time_user", "time_system",
                   "memory_peak_resident"):
        add(Probe("metrics_base_" + metric, a, "select " + metric + " in CSV",
                  ["--metrics", metric, "--export-csv", "out.csv", "-r", "1", "true"],
                  focus=("exit", "effects")))
    for metric in ("cpu_cycles", "instructions", "cache_references",
                   "cache_misses", "branch_misses"):
        supported = ["linux"] if metric in (
            "cache_references", "cache_misses", "branch_misses") else ["linux", "darwin"]
        add(Probe("metrics_counter_" + metric, a, "select counter " + metric,
                  ["--metrics", metric, "--export-csv", "out.csv", "-r", "1", "true"],
                  focus=("exit", "effects"), platforms=supported,
                  notes="On macOS only cpu_cycles and instructions are supported by the reference."))
    add(Probe("metrics_preset_default_csv", a, "default metrics preset in CSV",
              ["--metrics", "default", "--export-csv", "out.csv", "-r", "1", "true"],
              focus=("exit", "effects")))
    add(Probe("metrics_preset_time_csv", a, "time metrics preset in CSV",
              ["--metrics", "time", "--export-csv", "out.csv", "-r", "1", "true"],
              focus=("exit", "effects")))
    add(Probe("metrics_preset_all_raw_csv", a, "all preset in direct mode selects available metrics",
              ["--metrics", "all", "--export-csv", "out.csv", "-r", "1", "true"],
              focus=("exit", "effects")))
    add(Probe("metrics_preset_all_shell_csv", a, "all preset in shell mode omits counters",
              ["-S", "--metrics", "all", "--export-csv", "out.csv", "-r", "1", "true"],
              focus=("exit", "effects"), timeout=25.0))
    add(Probe("metrics_shell_explicit_counter", a, "explicit counter selection rejected with shell",
              ["-S", "--metrics", "cpu_cycles", "-r", "1", "true"],
              focus=("exit", "stderr"), timeout=25.0))
    add(Probe("metrics_preset_default_json", a, "default metrics JSON export shape",
              ["--metrics", "default", "--export-json", "out.json", "-r", "1", "true"],
              focus=("exit", "effects")))
    add(Probe("metrics_preset_time_json", a, "time metrics JSON export shape",
              ["--metrics", "time", "--export-json", "out.json", "-r", "1", "true"],
              focus=("exit", "effects")))
    add(Probe("metrics_counter_json_shape", a, "counter measurements in JSON",
              ["--metrics", "cpu_cycles,instructions", "--export-json", "out.json",
               "-r", "1", "true"], focus=("exit", "effects")))
    add(Probe("metrics_json_environment", a, "environment object and display name in JSON",
              ["--env", "A=1 PROBE_B=two", "--export-json", "out.json",
               "-r", "1", "true"], focus=("exit", "effects")))
    add(Probe("metrics_unit_time_ascii_us", a, "time unit us canonicalized",
              ["--metrics", "time_wall_clock:us", "--export-csv", "out.csv",
               "-r", "1", "true"], focus=("exit", "effects")))
    add(Probe("metrics_unit_time_micro", a, "time unit µs accepted",
              ["--metrics", "time_wall_clock:µs", "--export-csv", "out.csv",
               "-r", "1", "true"], focus=("exit", "effects")))
    add(Probe("metrics_unit_time_multi", a, "time units ns ms min h in one selection",
              ["--metrics", "time_wall_clock:ns,time_cpu:ms,time_user:min,time_system:h",
               "--export-csv", "out.csv", "-r", "1", "true"],
              focus=("exit", "effects")))
    for unit in ("B", "kB", "MB", "GB", "TB", "KiB", "MiB", "GiB", "TiB"):
        add(Probe("metrics_unit_memory_" + unit, a, "memory unit " + unit,
                  ["--metrics", "memory_peak_resident:" + unit,
                   "--export-csv", "out.csv", "-r", "1", "true"],
                  focus=("exit", "effects")))
    add(Probe("metrics_counter_units_csv", a, "counter units count k M B",
              ["--metrics", "cpu_cycles:count,instructions:k,cache_references:M,cache_misses:B",
               "--export-csv", "out.csv", "-r", "1", "true"],
              focus=("exit", "effects")))
    add(Probe("metrics_auto_units_markdown", a, "automatic display unit in Markdown",
              ["--export-markdown", "out.md", "-r", "1", "sleep 0.05"],
              focus=("exit", "effects")))
    add(Probe("metrics_auto_units_memory_markdown", a, "automatic memory display unit in Markdown",
              ["--metrics", "memory_peak_resident", "--export-markdown", "out.md",
               "-r", "1", "true"], focus=("exit", "effects")))
    add(Probe("metrics_cache_references_darwin_unavailable", a,
              "cache_references unsupported on macOS reference",
              ["--metrics", "cache_references", "--export-csv", "out.csv", "-r", "1", "true"],
              focus=("exit", "stderr"), platforms=["darwin"]))
    add(Probe("metrics_permission_denied", a,
              "explicit counter selection under seccomp EACCES on perf_event_open",
              ["--metrics", "cpu_cycles", "-r", "1", "true"],
              focus=("exit", "stdout", "stderr", "effects"),
              platforms=["linux"], deny_perf_open=True))
    add(Probe("metrics_permission_denied_all_csv", a,
              "all preset omits counters denied by seccomp EACCES on perf_event_open",
              ["--metrics", "all", "--export-csv", "out.csv", "-r", "1", "true"],
              focus=("exit", "effects"),
              platforms=["linux"], deny_perf_open=True))

    # ---------------- Exports ----------------
    a = "exports"
    add(Probe("export_json_basic", a, "JSON export schema and metadata",
              ["-r", "2", "--export-json", "out.json", "true"],
              focus=("exit", "effects")))
    add(Probe("export_json_single_run", a, "JSON export with one run",
              ["-r", "1", "--export-json", "out.json", "true"],
              focus=("exit", "effects")))
    add(Probe("export_json_parameters", a, "JSON parameter and environment fields",
              ["-r", "1", "-L", "x", "1,2", "--export-json", "out.json", "true"],
              focus=("exit", "effects")))
    add(Probe("export_json_name", a, "JSON name field for named command",
              ["-r", "1", "-n", "alias", "--export-json", "out.json", "true"],
              focus=("exit", "effects")))
    add(Probe("export_json_environment", a, "JSON environment metadata with --env",
              ["-r", "1", "--env", "A=1", "--export-json", "out.json", "true"],
              focus=("exit", "effects")))
    add(Probe("export_json_failure_creates_empty_file", a, "JSON export file created before failed command",
              ["-r", "1", "--export-json", "out.json", "false"],
              focus=("exit", "effects")))
    add(Probe("export_json_intermediate_partial", a, "intermediate JSON export after first benchmark",
              ["-r", "1", "--export-json", "out.json", "true", "false"],
              focus=("exit", "effects")))
    add(Probe("export_csv_basic", a, "CSV export schema and rows",
              ["-r", "2", "--export-csv", "out.csv", "true"],
              focus=("exit", "effects")))
    add(Probe("export_csv_numeric_format", a, "CSV numeric notation",
              ["-r", "2", "--export-csv", "out.csv", "true"],
              focus=("exit", "effects", "effect_numeric_formats")))
    add(Probe("export_csv_parameters_order", a, "CSV parameter columns and expansion order",
              ["-r", "1", "-L", "z", "1,2", "-L", "a", "x,y",
               "--export-csv", "out.csv", "true {z} {a}"],
              focus=("exit", "effects")))
    add(Probe("export_csv_quoting", a, "CSV quoting for comma and quote fields",
              ["-r", "1", "-L", "x", "a\\,b", "-n", "name,\"q\"",
               "--export-csv", "out.csv", "true"],
              focus=("exit", "effects")))
    add(Probe("export_csv_truncate_overwrite", a, "CSV export overwrites existing file",
              ["-r", "1", "--export-csv", "out.csv", "true"],
              files={"out.csv": "PREEXISTING-LONG-CONTENT-x" * 10},
              focus=("exit", "effects")))
    add(Probe("export_csv_selected_units", a, "selected CSV metric units and scaling",
              ["--metrics", "time_wall_clock:ms,memory_peak_resident:MiB",
               "--export-csv", "out.csv", "-r", "1", "true"],
              focus=("exit", "effects")))
    add(Probe("export_markdown_two_commands", a, "Markdown table comparison columns",
              ["-r", "2", "--export-markdown", "out.md", "sleep 0.02", "sleep 0.04"],
              focus=("exit", "effects")))
    add(Probe("export_markdown_memory_primary", a, "Markdown header for memory primary metric",
              ["-r", "1", "--metrics", "memory_peak_resident",
               "--export-markdown", "out.md", "true"],
              focus=("exit", "effects")))
    add(Probe("export_markdown_cpu_primary", a, "Markdown header for CPU primary metric",
              ["-r", "2", "--metrics", "time_cpu", "--export-markdown", "out.md", "true"],
              focus=("exit", "effects")))
    add(Probe("export_markdown_single_run", a, "Markdown single-run row omits standard deviation",
              ["-r", "1", "--export-markdown", "out.md", "true"],
              focus=("exit", "effects")))
    add(Probe("export_markdown_asciidoc", a, "AsciiDoc export",
              ["-r", "1", "--export-asciidoc", "out.adoc", "true"],
              focus=("exit", "effects")))
    add(Probe("export_markdown_orgmode", a, "org-mode export",
              ["-r", "1", "--export-orgmode", "out.org", "true"],
              focus=("exit", "effects")))
    add(Probe("export_multiple_supported", a, "JSON, CSV, Markdown exports together",
              ["-r", "1", "--export-json", "out.json", "--export-csv", "out.csv",
               "--export-markdown", "out.md", "true"],
              focus=("exit", "effects")))
    add(Probe("export_multiple_all_formats", a, "all five export formats together",
              ["-r", "1", "--export-json", "out.json", "--export-csv", "out.csv",
               "--export-markdown", "out.md", "--export-asciidoc", "out.adoc",
               "--export-orgmode", "out.org", "true"],
              focus=("exit", "effects")))
    add(Probe("export_stdout_json", a, "JSON export to stdout -",
              ["-r", "1", "--export-json", "-", "true"],
              focus=("exit", "stdout")))
    add(Probe("export_stdout_csv", a, "CSV export to stdout -",
              ["-r", "1", "--export-csv", "-", "true"],
              focus=("exit", "stdout")))
    add(Probe("export_stdout_markdown_style_none", a, "Markdown export to stdout with style none",
              ["-r", "1", "--style", "none", "--export-markdown", "-", "true"],
              focus=("exit", "stdout", "stderr")))
    add(Probe("export_guard_no_file", a, "guard failure before export creation",
              ["-r", "1", "--export-json", "out.json", "true && true"],
              focus=("exit", "effects")))
    add(Probe("export_later_exporter_failure", a, "later exporter failure leaves earlier file",
              ["-r", "1", "--export-json", "out.json", "--export-csv", "missing/out.csv",
               "true"], focus=("exit", "stdout", "effects")))
    add(Probe("export_json_notation", a, "JSON numeric notation class",
              ["-r", "2", "--export-json", "out.json", "true"],
              focus=("exit", "effects", "effect_numeric_formats")))
    add(Probe("export_json_start_time", a, "JSON start_time field format",
              ["-r", "1", "--export-json", "out.json", "sleep 0.05"],
              focus=("exit", "effects")))
    add(Probe("export_csv_empty_file", a, "missing export path in export family",
              ["-r", "1", "--export-csv", "", "true"], focus=("exit", "stderr")))

    # ---------------- Report output ----------------
    a = "report"
    add(Probe("report_default_nontty", a, "default non-TTY report layout",
              ["-r", "10", "sleep 0.05"], focus=("exit", "stdout")))
    add(Probe("report_two_commands", a, "two-command comparison report",
              ["-r", "10", "sleep 0.01", "sleep 0.02"],
              focus=("exit", "stdout")))
    add(Probe("report_single_run", a, "single-run report layout",
              ["-r", "1", "sleep 0.05"], focus=("exit", "stdout")))
    for style in ("auto", "basic", "full", "nocolor", "color", "none"):
        add(Probe("report_style_" + style, a, "--style " + style + " non-TTY",
                  ["-r", "10", "--style", style, "sleep 0.05"],
                  focus=("exit", "stdout", "stderr")))
    add(Probe("report_tty_auto_narrow", a, "TTY auto style at width 60",
              ["-r", "10", "--style", "auto", "sleep 0.05"],
              focus=("exit", "stdout"), pty_width=60))
    add(Probe("report_tty_auto_wide", a, "TTY auto style at width 120",
              ["-r", "10", "--style", "auto", "sleep 0.05"],
              focus=("exit", "stdout"), pty_width=120))
    add(Probe("report_tty_default_narrow", a, "TTY default style at width 60",
              ["-r", "3", "sleep 0.01"],
              focus=("exit", "stdout"), pty_width=60))
    add(Probe("report_tty_default_wide", a, "TTY default style at width 120",
              ["-r", "3", "sleep 0.01"],
              focus=("exit", "stdout"), pty_width=120))
    add(Probe("report_command_names", a, "report uses command names",
              ["-r", "3", "-n", "first name", "-n", "second name",
               "sleep 0.01", "sleep 0.03"], focus=("exit", "stdout")))
    add(Probe("report_parameter_unused_suffix", a, "report display name with unused parameter suffix",
              ["-r", "3", "-L", "x", "1,2", "-n", "name", "sleep 0.0{x}"],
              focus=("exit", "stdout")))
    add(Probe("report_units_explicit", a, "report explicit unit display",
              ["-r", "10", "--metrics", "time_wall_clock:ms", "true"],
              focus=("exit", "stdout")))
    add(Probe("report_low_run_warning", a, "warning for fewer than 10 runs",
              ["-r", "1", "true"], focus=("exit", "stderr")))
    add(Probe("report_fast_shell_warning", a, "fast shell execution warning",
              ["-S", "-r", "1", "-w", "0", "true"],
              focus=("exit", "stderr"), timeout=25.0))
    add(Probe("report_outliers_line", a, "outlier display in report",
              ["-r", "10", "sleep 0.05"], focus=("exit", "stdout")))
    add(Probe("report_auto_units_sleep", a, "automatic display unit for sleep 0.05",
              ["-r", "1", "sleep 0.05"], focus=("exit", "stdout")))

    # ---------------- Parameters, names, shells, guards ----------------
    a = "parameters"
    add(Probe("param_scan_integer_csv", a, "integer parameter scan order and values",
              ["-P", "n", "1", "3", "-r", "1", "--export-csv", "out.csv", "true"],
              focus=("exit", "effects")))
    add(Probe("param_scan_decimal_csv", a, "decimal scan preserves numeric formatting",
              ["-P", "d", "0.30", "0.90", "-D", "0.30", "-r", "1",
               "--export-csv", "out.csv", "true"], focus=("exit", "effects")))
    add(Probe("param_scan_negative_range_csv", a, "negative parameter scan bounds",
              ["-P", "n", "-2", "1", "-r", "1", "--export-csv", "out.csv", "true"],
              focus=("exit", "effects")))
    add(Probe("param_scan_int32_boundary_csv", a, "large int32 scan bounds below overflow",
              ["-P", "n", "2147483645", "2147483646", "-r", "1",
               "--export-csv", "out.csv", "true"], focus=("exit", "effects")))
    add(Probe("param_scan_large_decimal_step", a, "decimal scan above int32 range with step",
              ["-P", "n", "2147483648", "2147483649", "-D", "1", "-r", "1",
               "--export-csv", "out.csv", "true"], focus=("exit", "effects")))
    add(Probe("param_scan_decimal_12_places", a, "decimal scan with 12 decimal places",
              ["-P", "d", "0.123456789012", "0.123456789013", "-D", "0.000000000001",
               "-r", "1", "--export-csv", "out.csv", "true"], focus=("exit", "effects")))
    add(Probe("param_list_cartesian_order_log", a, "Cartesian expansion order with two commands",
              ["-L", "par1", "a,b", "-L", "par2", "z,y", "-r", "1",
               argv_cmd("events.jsonl", "c0", "{par1}", "{par2}"),
               argv_cmd("events.jsonl", "c1", "{par1}", "{par2}")],
              focus=("exit", "effects")))
    add(Probe("param_list_escapes_csv", a, "list escape sequences",
              ["-L", "x", r"a\,b,c\\d,e\nf", "-r", "1",
               "--export-csv", "out.csv", "true"], focus=("exit", "effects")))
    add(Probe("param_list_empty_tokens_csv", a, "empty list tokens allowed",
              ["-L", "x", ",a,", "-r", "1", "--export-csv", "out.csv", "true"],
              focus=("exit", "effects")))
    add(Probe("param_list_empty_name_csv", a, "empty -L variable name",
              ["-L", "", "a,b", "-r", "1", "--export-csv", "out.csv", "true"],
              focus=("exit", "effects")))
    add(Probe("param_scan_empty_name_csv", a, "empty -P variable name",
              ["-P", "", "1", "2", "-r", "1", "--export-csv", "out.csv", "true"],
              focus=("exit", "effects")))
    add(Probe("param_list_duplicate_name_probe", a, "duplicate -L name in parameter family",
              ["-L", "x", "a,b", "-L", "x", "c,d", "-r", "1", "true"],
              focus=("exit", "stderr")))
    add(Probe("param_list_overlapping_substitution", a, "one-pass parameter substitution",
              ["-L", "foo", "{bar} baz", "-L", "bar", "quux", "-r", "1",
               argv_cmd("events.jsonl", "{foo}", "{bar}")],
              focus=("exit", "effects")))
    add(Probe("param_name_positional_csv", a, "names assigned positionally to two commands",
              ["-r", "1", "-n", "first", "-n", "second",
               "--export-csv", "out.csv", "true", "true"],
              focus=("exit", "effects")))
    add(Probe("param_name_one_two_commands_csv", a, "one name for two unparameterized commands",
              ["-r", "1", "-n", "only", "--export-csv", "out.csv", "true", "true"],
              focus=("exit", "effects")))
    add(Probe("param_name_one_expanded_csv", a, "one name applies to expanded benchmarks",
              ["-L", "x", "1,2", "-n", "only", "-r", "1",
               "--export-csv", "out.csv", "true"], focus=("exit", "effects")))
    add(Probe("param_name_placeholder_csv", a, "name placeholder substitution",
              ["-L", "x", "1,2", "-n", "name-{x}", "-r", "1",
               "--export-csv", "out.csv", "true"], focus=("exit", "effects")))
    add(Probe("param_name_unused_suffix_markdown", a, "unused parameter suffix in Markdown",
              ["-L", "x", "1,2", "-n", "wait", "-r", "5",
               "--export-markdown", "out.md", "sleep 0.02"], focus=("exit", "effects")))
    add(Probe("param_unused_env_markdown", a, "environment placeholder marks parameter as used",
              ["-L", "x", "1,2", "--env", "PROBE_A={x}", "-r", "5",
               "--export-markdown", "out.md", "sleep 0.02"], focus=("exit", "effects")))
    add(Probe("param_unused_env_fixed_markdown", a, "unused parameter suffix with fixed environment override",
              ["-L", "x", "1,2", "--env", "PROBE_A=fixed", "-r", "5",
               "--export-markdown", "out.md", "sleep 0.02"], focus=("exit", "effects")))
    add(Probe("param_scan_name_placeholder_csv", a, "scan parameter name placeholder",
              ["-P", "n", "1", "2", "-n", "n-{n}", "-r", "1",
               "--export-csv", "out.csv", "true"], focus=("exit", "effects")))
    tok_cmd = (shlex.quote(sys.executable) +
               " child.py argv events.jsonl a \"b c\" 'd e' \"\" x\\ y")
    add(Probe("param_direct_tokenization", a, "direct command tokenization of quotes and escapes",
              ["-r", "1", tok_cmd], focus=("exit", "effects")))
    add(Probe("param_direct_unterminated_quote", a, "unterminated quote in direct command",
              ["-r", "1", "echo 'unterminated"], focus=("exit", "stderr")))

    a = "shells"
    add(Probe("shell_default_short", a, "shell mode with -S",
              ["-S", "-r", "1", "printf ok > matched.out"],
              focus=("exit", "effects"), timeout=25.0))
    add(Probe("shell_none_short", a, "direct mode with -N",
              ["-N", "-r", "1", argv_cmd("events.jsonl", "a", "b")],
              focus=("exit", "effects")))
    add(Probe("shell_none_long", a, "direct mode with --shell=none",
              ["--shell=none", "-r", "1", argv_cmd("events.jsonl", "a", "b")],
              focus=("exit", "effects")))
    add(Probe("shell_custom_name", a, "custom shell command line",
              ["--shell", "sh", "-r", "1", "printf ok > matched.out"],
              focus=("exit", "effects"), timeout=25.0))
    add(Probe("shell_custom_multitoken", a, "multi-token custom shell",
              ["--shell", "sh -s", "-r", "1", "printf ok > matched.out"],
              focus=("exit", "effects"), timeout=25.0))
    add(Probe("shell_missing_executable_calibration", a, "shell calibration failure for missing executable",
              ["--shell", "/nonexistent-shell", "-r", "1", "true"],
              focus=("exit", "stderr"), timeout=25.0))
    add(Probe("shell_custom_unterminated", a, "unterminated custom shell quote",
              ["--shell", "'unterminated", "-r", "1", "true"],
              focus=("exit", "stderr")))

    a = "guards"
    add(Probe("guard_operator", a, "unquoted && operator guard",
              ["-r", "1", "echo a && echo b"], focus=("exit", "stderr")))
    add(Probe("guard_assignment", a, "leading assignment guard",
              ["-r", "10", "A=1 echo hi"], focus=("exit", "stderr")))
    add(Probe("guard_quoted_operator", a, "quoted operator passes guard",
              ["-r", "10", "echo \"a && b\""], focus=("exit", "stderr")))
    add(Probe("guard_escaped_operator", a, "escaped operator passes guard",
              ["-r", "10", "echo \\&\\&"], focus=("exit", "stderr")))
    add(Probe("guard_attached_operator", a, "attached operator passes guard",
              ["-r", "10", "echo hello>out"], focus=("exit", "stderr")))
    add(Probe("guard_n_bypass", a, "-N bypasses guard",
              ["-r", "10", "-N", "echo hello && echo world"], focus=("exit", "stderr")))
    add(Probe("guard_shell_bypass", a, "shell mode executes operator without guard",
              ["-S", "-r", "10", "sleep 0.01 && true"],
              focus=("exit", "stderr"), timeout=25.0))
    add(Probe("guard_expanded_parameters", a, "guard checks substituted command lines",
              ["-L", "x", "true", "-r", "1", "echo hi && {x}"],
              focus=("exit", "stderr")))
    add(Probe("guard_help_bypass", a, "--help bypasses guard",
              ["--help", "a && b"], focus=("exit",)))
    add(Probe("guard_no_shell_explicit", a, "--shell=none bypasses guard",
              ["--shell=none", "-r", "10", "echo hello && echo world"],
              focus=("exit", "stderr")))

    # ---------------- Partial failure and session behavior ----------------
    a = "failures"
    add(Probe("fail_first_command", a, "first command failure stops with no report",
              ["-r", "1", "false"], focus=("exit", "stdout", "effects")))
    add(Probe("fail_first_command_diagnostic", a, "first command failure diagnostic wording",
              ["-r", "10", "false"], focus=("exit", "stderr")))
    add(Probe("fail_later_command", a, "later command failure after first report",
              ["-r", "10", "true", "false"], focus=("exit", "stdout")))
    add(Probe("fail_ignored_all_runs", a, "ignored all failures still runs all iterations",
              ["-r", "2", "-i", child_cmd("events.jsonl", "bench", "exit:7")],
              focus=("exit", "effects")))
    add(Probe("fail_ignored_all_warning", a, "ignored failure warning wording",
              ["-r", "2", "-i", "false"], focus=("exit", "stderr")))
    add(Probe("fail_ignored_specific_code_accepted", a, "ignored specific exit code accepted",
              ["-r", "2", "--ignore-failure=7",
               child_cmd("events.jsonl", "bench", "exit:7")],
              focus=("exit", "effects")))
    add(Probe("fail_ignored_specific_code_rejected", a, "exit code outside ignore list fails",
              ["-r", "1", "--ignore-failure=7",
               child_cmd("events.jsonl", "bench", "exit:8")],
              focus=("exit", "stdout", "effects")))
    add(Probe("fail_ignored_specific_signal_code", a, "specific-code ignore list with signal",
              ["-r", "1", "--ignore-failure=137",
               child_cmd("events.jsonl", "bench", "signal:9")],
              focus=("exit", "effects")))
    add(Probe("fail_ignored_signal_all_exit_code", a, "ignored signal JSON exit_code",
              ["-r", "1", "-i", "--export-json", "out.json",
               child_cmd("events.jsonl", "bench", "signal:9")],
              focus=("exit", "effects")))
    add(Probe("fail_ignored_exit_status", a, "ignored failure exit status",
              ["-r", "1", "-i", "--export-json", "out.json",
               child_cmd("events.jsonl", "bench", "exit:7")],
              focus=("exit",)))
    add(Probe("fail_warmup_failure", a, "warmup failure stops session",
              ["-w", "1", "-r", "10",
               child_cmd("events.jsonl", "bench", "fail_iter:warmup-0:5")],
              focus=("exit", "stdout", "effects")))
    add(Probe("fail_warmup_failure_diagnostic", a, "warmup failure diagnostic wording",
              ["-w", "1", "-r", "10",
               child_cmd("events.jsonl", "bench", "fail_iter:warmup-0:5")],
              focus=("exit", "stderr")))
    add(Probe("fail_warmup_ignored", a, "ignored warmup failure continues session",
              ["-w", "1", "-r", "2", "-i",
               child_cmd("events.jsonl", "bench", "fail_iter:warmup-0:5")],
              focus=("exit", "effects")))
    add(Probe("fail_signal_diagnostic", a, "signal child diagnostic wording",
              ["-r", "10", child_cmd("events.jsonl", "bench", "signal:9")],
              focus=("exit", "stdout", "stderr")))
    add(Probe("fail_signal_exit_code_json", a, "signal child JSON exit_code",
              ["-r", "10", "-i", "--export-json", "out.json",
               child_cmd("events.jsonl", "bench", "signal:9")],
              focus=("exit", "effects")))
    add(Probe("fail_multiple_commands_log", a, "failure in second command stops before third",
              ["-r", "2",
               child_cmd("events.jsonl", "first"),
               child_cmd("events.jsonl", "second", "exit:5"),
               child_cmd("events.jsonl", "third")],
              focus=("exit", "effects")))
    add(Probe("fail_spawn_missing_command", a, "missing command stops without report",
              ["-r", "10", "nonexistent-command-xyz"],
              focus=("exit", "stdout", "effects")))
    add(Probe("fail_shell_missing_command", a, "shell missing command stops without report",
              ["-S", "-r", "10", "nonexistent-command-xyz"],
              focus=("exit", "stdout", "effects"), timeout=25.0))

    # ---------------- Platform and instrument limits ----------------
    a = "platform"
    add(Probe("platform_macos_reference_unprobed", a, "macOS behavior of the built reference",
              [], unavailable="No macOS host or built macOS reference was reachable from this session."))
    add(Probe("platform_windows_reference_unprobed", a, "Windows behavior of the built reference",
              [], unavailable="No Windows host was reachable and reference Windows behavior is outside this audit."))

    # ---------------- Progress rendering on a stderr TTY ----------------
    a = "progress"
    add(Probe("progress_full_stderr_tty_w80",
              a, "full-style progress bar on an 80-column stderr PTY",
              ["--style", "full", "-r", "2", "-w", "0", "sleep 0.25"],
              focus=("exit", "stderr"), stderr_pty_width=80, progress=True))
    add(Probe("progress_full_stderr_tty_w60",
              a, "full-style progress bar on a 60-column stderr PTY",
              ["--style", "full", "-r", "2", "-w", "0", "sleep 0.25"],
              focus=("exit", "stderr"), stderr_pty_width=60, progress=True))
    add(Probe("progress_nocolor_stderr_tty_w80",
              a, "nocolor-style progress bar on an 80-column stderr PTY",
              ["--style", "nocolor", "-r", "2", "-w", "0", "sleep 0.25"],
              focus=("exit", "stderr"), stderr_pty_width=80, progress=True))
    add(Probe("progress_auto_both_tty_w80",
              a, "automatic style progress bar with stdout and stderr PTYs at 80 columns",
              ["-r", "2", "-w", "0", "sleep 0.25"],
              focus=("exit", "stderr"), pty_width=80, stderr_pty_width=80,
              progress=True))
    add(Probe("progress_basic_stderr_tty_hidden",
              a, "basic-style progress bar hidden on an 80-column stderr PTY",
              ["--style", "basic", "-r", "1", "-w", "0", "sleep 0.05"],
              focus=("exit", "stderr"), stderr_pty_width=80, progress=True))
    add(Probe("progress_warmup_prepare_stderr_tty_w80",
              a, "warmup and prepare progress phases on an 80-column stderr PTY",
              ["--style", "full", "--prepare", "sleep 0.25", "--conclude", "sleep 0.25",
               "-w", "2", "-r", "2", "sleep 0.25"],
              focus=("exit", "stderr"), stderr_pty_width=80, progress=True))
    add(Probe("progress_shell_stderr_tty_w80",
              a, "shell calibration progress phase on an 80-column stderr PTY",
              ["--style", "full", "-S", "-r", "2", "-w", "0", "sleep 0.25"],
              focus=("exit", "stderr"), stderr_pty_width=80, progress=True))
    add(Probe("progress_two_commands_stderr_tty_w80",
              a, "two-command progress headers on an 80-column stderr PTY",
              ["--style", "full", "-r", "1", "-w", "0", "sleep 0.25", "sleep 0.3"],
              focus=("exit", "stderr"), stderr_pty_width=80, progress=True))
    add(Probe("progress_failure_stderr_tty_w80",
              a, "failure clears progress before the plain error line",
              ["--style", "nocolor", "-r", "2", "-w", "0",
               'sh -c "sleep 0.25; exit 1"'],
              focus=("exit", "stderr"), stderr_pty_width=80, progress=True))
    add(Probe("progress_resize_stderr_tty_w80_to_w40",
              a, "mid-run terminal resize from 80 to 40 columns on a stderr PTY",
              ["--style", "nocolor", "-r", "1", "-w", "0", "sleep 0.25"],
              focus=("exit", "stderr"), stderr_pty_width=80,
              stderr_resize_width=40, stderr_resize_trigger="Initial run:",
              progress=True))

    return probes


GENERAL_NUM_RE = re.compile(
    r"(?<![A-Za-z0-9_.])[+-]?(?:(?:\d+\.\d+|\.\d+)(?:[eE][+-]?\d+)?|\d+[eE][+-]?\d+)"
    r"(?=(?:x(?=[^A-Za-z0-9_]|$))|[^A-Za-z0-9_.]|$)"
)
INT_TOKEN_RE = re.compile(r"^[+-]?\d+$")
DEC_TOKEN_RE = re.compile(r"^[+-]?(?:\d+\.\d*|\.\d+)$")
SCI_TOKEN_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)[eE][+-]?\d+$")
FULL_NUM_RE = re.compile(
    r"^[+-]?(?:(?:\d+\.\d+|\.\d+)(?:[eE][+-]?\d+)?|\d+[eE][+-]?\d+|\d+)$"
)
TIMESTAMP_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?")
JSON_NUM_PATTERN = r'-?(?:\d+\.\d+|\d+\.|\.\d+|\d+)(?:[eE][+-]?\d+)?'
JSON_FIELD_RE = re.compile(
    r'("(?:value|mean|stddev|median|min|max)":\s*)(' + JSON_NUM_PATTERN + r')'
)
MEMORY_REPORT_RE = re.compile(
    r"(?m)^((?:Mean|Std\. Dev\.|Median|Min|Max) \[B\]: )\d+$"
)
# The retained console report prints one labeled outlier count per selected
# metric: "Outliers: Wall Time 0, Memory 0". Normalize only the integer counts
# so timing noise does not vary repeat observations; labels (including labels
# with spaces), comma-space separators, and the Outliers prefix stay visible.
OUTLIERS_RE = re.compile(r"(?m)^(Outliers: )(.+)$")
OUTLIERS_PAIR_RE = re.compile(r"^(.*) (\d+)$")
MARKER_RE = re.compile(r"^(?:OUT|ERR|CHILD_[A-Z]+|CALIB_[A-Z]+):")
PANIC_THREAD_ID_RE = re.compile(r"(thread '[^'\n]+') \(\d+\)( panicked)")


def normalize_outliers_line(match):
    pairs = match.group(2).split(", ")
    normalized = []
    for pair in pairs:
        pair_match = OUTLIERS_PAIR_RE.match(pair)
        if pair_match is None:
            return match.group(0)
        normalized.append(pair_match.group(1) + " <n>")
    return match.group(1) + ", ".join(normalized)


def self_check_outliers_normalization():
    cases = {
        "Outliers: Wall Time 0": "Outliers: Wall Time <n>",
        "Outliers: Wall Time 0, Memory 0": "Outliers: Wall Time <n>, Memory <n>",
        "Outliers: CPU time 12, Cache references 3": (
            "Outliers: CPU time <n>, Cache references <n>"),
    }
    for raw, expected in cases.items():
        actual = OUTLIERS_RE.sub(normalize_outliers_line, raw)
        if actual != expected:
            raise SystemExit(
                "differential_hyperfine: outlier normalization self-check failed: "
                + repr(raw) + " -> " + repr(actual))


def normalize_panic_thread_id(text):
    return PANIC_THREAD_ID_RE.sub(r"\1 (<tid>)\2", text)


def self_check_panic_thread_id_normalization():
    location = (
        "thread 'main' (85) panicked at "
        "src/benchmark/executor.rs:341:9:\n"
        "called `Result::unwrap()` on an `Err` value: ParseFloatError")
    expected = (
        "thread 'main' (<tid>) panicked at "
        "src/benchmark/executor.rs:341:9:\n"
        "called `Result::unwrap()` on an `Err` value: ParseFloatError")
    first = "thread 'main' (85) panicked at src/benchmark/executor.rs:341:9:"
    second = "thread 'main' (12345) panicked at src/benchmark/executor.rs:341:9:"
    normalized_first = normalize_panic_thread_id(first)
    normalized_second = normalize_panic_thread_id(second)
    if normalized_first != normalized_second:
        raise SystemExit(
            "differential_hyperfine: panic thread-id normalization self-check "
            "failed to map distinct thread ids to the same text: "
            + repr((normalized_first, normalized_second)))
    if normalized_first != (
            "thread 'main' (<tid>) panicked at "
            "src/benchmark/executor.rs:341:9:"):
        raise SystemExit(
            "differential_hyperfine: panic thread-id normalization "
            "self-check preserved text failed: " + repr(normalized_first))
    if normalize_panic_thread_id(location) != expected:
        raise SystemExit(
            "differential_hyperfine: panic thread-id normalization self-check "
            "changed location or message: "
            + repr(normalize_panic_thread_id(location)))
    for text in ("thread 'main' panicked at src/benchmark/executor.rs:341:9:",
                 "called `Result::unwrap()` on an `Err` value",
                 "thread 'main' (abc) panicked at src/main.rs:1:1:"):
        if normalize_panic_thread_id(text) != text:
            raise SystemExit(
                "differential_hyperfine: panic thread-id normalization "
                "self-check changed text without a numeric thread id: "
                + repr(text))


def numeric_class(token):
    try:
        value = float(token)
    except ValueError:
        return None
    if value == 0.0:
        return None
    token = token.strip().lstrip("+-")
    if "e" in token or "E" in token:
        if abs(value) < 1e-3:
            return None
        return "sci"
    if "." in token:
        return "dec"
    if token.isdigit():
        return "int"
    return None


def placeholder_for(token):
    return "<num>"


def normalize_inline_csv(text):
    lines = text.splitlines(keepends=True)
    output = []
    numeric_cols = None
    expected_cells = None
    for line in lines:
        if line.endswith("\r\n"):
            body, term = line[:-2], "\r\n"
        elif line.endswith("\n") or line.endswith("\r"):
            body, term = line[:-1], line[-1]
        else:
            body, term = line, ""
        if body.startswith("command,"):
            cells = split_csv_cells(body)
            headers = [unquote_csv_cell(cell) for cell in cells]
            numeric_cols = {
                index for index, header in enumerate(headers)
                if re.search(r"_(mean|stddev|median|min|max)$", header)
            }
            expected_cells = len(cells)
            output.append(line)
            continue
        if numeric_cols is not None and body:
            cells = split_csv_cells(body)
            if len(cells) == expected_cells:
                for index in numeric_cols:
                    raw = cells[index]
                    if raw == "":
                        continue
                    value = unquote_csv_cell(raw).strip()
                    if FULL_NUM_RE.match(value):
                        cells[index] = placeholder_for(value)
                output.append(",".join(cells) + term)
                continue
        numeric_cols = None
        expected_cells = None
        output.append(line)
    return "".join(output)


def normalize_general_numbers(text):
    saved = []

    def save_token(match):
        saved.append(match.group(0))
        return "\x00Q" + str(len(saved) - 1) + "\x00"

    text = normalize_inline_csv(text)
    text = JSON_FIELD_RE.sub(
        lambda m: m.group(1) + placeholder_for(m.group(2)), text)
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", save_token, text)
    text = re.sub(r'"[^"\n]*"', save_token, text)
    text = MEMORY_REPORT_RE.sub(r"\1<num>", text)
    text = OUTLIERS_RE.sub(normalize_outliers_line, text)
    text = GENERAL_NUM_RE.sub(lambda m: placeholder_for(m.group(0)), text)
    collapsed = []
    for line in text.splitlines(keepends=True):
        if line.endswith("\r\n"):
            body, term = line[:-2], "\r\n"
        elif line.endswith("\n") or line.endswith("\r"):
            body, term = line[:-1], line[-1]
        else:
            body, term = line, ""
        body = re.sub(r"[ \t]+", " ", body).strip(" \t")
        collapsed.append(body + term)
    text = "".join(collapsed)
    for index, original in enumerate(saved):
        text = text.replace("\x00Q" + str(index) + "\x00", original)
    return text


def strip_timing_warnings(text):
    lines = text.splitlines(keepends=True)
    out = []
    for line in lines:
        plain = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", line)
        if "Warning: The first benchmarking run for this command" in plain:
            if out and out[-1].strip() == "":
                out.pop()
            continue
        out.append(line)
    return "".join(out)


PROGRESS_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
PROGRESS_CLEAR_RE = re.compile(
    r"\x1b\[\d+A\r\x1b\[2K(?:\x1b\[1B\r\x1b\[2K)*\x1b\[\d+A|\r\x1b\[2K")
PROGRESS_BRAILLE = set("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏")
PROGRESS_DURATION_RE = re.compile(r"^(?:\d+d )?\d{2}:\d{2}:\d{2}$")
PROGRESS_NORMAL_ETA_RE = re.compile(r"^<eta~*>$")
PROGRESS_ESTIMATE_BODY_RE = re.compile(
    r"^(?:[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?|<est>)$")
PROGRESS_EFFECTIVE_WIDTH = 80
PROGRESS_SPINNER_PLACEHOLDER = "S"


def progress_display_width(text):
    return len(PROGRESS_ANSI_RE.sub("", text))


def progress_clear_sequence(rows):
    if rows <= 0:
        return ""
    clear_line = "\r\x1b[2K"
    if rows == 1:
        return clear_line
    up = "\x1b[%dA" % (rows - 1)
    return up + clear_line + ("\x1b[1B" + clear_line) * (rows - 1) + up


def parse_progress_clear(raw):
    if raw == "":
        return 0
    if raw == "\r\x1b[2K":
        return 1
    match = re.fullmatch(
        r"\x1b\[(\d+)A\r\x1b\[2K(?:\x1b\[1B\r\x1b\[2K)*\x1b\[(\d+)A", raw)
    if not match or match.group(1) != match.group(2):
        return None
    n = int(match.group(1))
    if n < 1 or raw != progress_clear_sequence(n + 1):
        return None
    return n + 1


def progress_line_rows(line, width):
    if line == "":
        return 1
    line_width = progress_display_width(line)
    if line_width <= 0:
        return 0
    effective = width if width > 0 else PROGRESS_EFFECTIVE_WIDTH
    return (line_width + effective - 1) // effective


def progress_frame_rows(data, width):
    return sum(progress_line_rows(line, width) for line in data.split("\n"))


def split_progress_entries(text):
    if text == "":
        return []
    matches = list(PROGRESS_CLEAR_RE.finditer(text))
    if not matches:
        return [("", text)]
    entries = []
    if matches[0].start() > 0:
        entries.append(("", text[:matches[0].start()]))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        entries.append((match.group(0), text[match.end():end]))
    return entries


def progress_eta_placeholder(width):
    if width >= 5:
        return "<eta" + "~" * (width - 5) + ">"
    return "?" * width


def parse_progress_frame(data, width, issues):
    lines = data.split("\n")
    if len(lines) == 1:
        header = None
        template_line = lines[0]
    elif len(lines) == 2:
        header = lines[0]
        template_line = lines[1]
    else:
        if " ETA " in data:
            issues.append("progress frame has unexpected line count %d" % len(lines))
        return None
    if " ETA " not in template_line or not template_line.endswith(" "):
        if " ETA " in template_line:
            issues.append("progress template missing trailing space")
        return None
    eta_index = template_line.rfind(" ETA ")
    if eta_index < 0:
        return None
    eta_raw = template_line[eta_index + 5:-1]
    prefix = template_line[:eta_index]
    bar_start = len(prefix)
    while bar_start > 0 and prefix[bar_start - 1] in "█░":
        bar_start -= 1
    bar_raw = prefix[bar_start:]
    head = prefix[:bar_start]
    if not head.endswith(" "):
        issues.append("progress template missing separator before bar")
        return None
    head = head[:-1]
    if len(head) < 3 or head[0] != " " or head[2] != " ":
        issues.append("progress template spinner frame malformed")
        return None
    spinner = head[1]
    field_raw = head[3:]
    if spinner != PROGRESS_SPINNER_PLACEHOLDER and spinner not in PROGRESS_BRAILLE:
        issues.append("unrecognized progress spinner glyph %r" % spinner)
        return None
    if PROGRESS_DURATION_RE.match(eta_raw):
        eta_norm = progress_eta_placeholder(len(eta_raw))
    elif PROGRESS_NORMAL_ETA_RE.match(eta_raw):
        eta_norm = eta_raw
    else:
        issues.append("unrecognized progress eta %r" % eta_raw)
        return None
    visible_field = PROGRESS_ANSI_RE.sub("", field_raw)
    template_type = "default"
    if visible_field.startswith("Initial run: "):
        template_type = "initial"
        match = re.fullmatch(
            r"Initial run: ((?:\d+d )?\d{2}:\d{2}:\d{2}|<elapsed>)( *)",
            visible_field)
        if not match:
            issues.append("malformed initial progress field %r" % visible_field)
            return None
        content = "Initial run: <elapsed>"
        target_width = progress_display_width(field_raw)
        field_norm = content
        if progress_display_width(content) < target_width:
            field_norm += " " * (target_width - progress_display_width(content))
    elif visible_field.startswith("Current estimate: "):
        match = re.fullmatch(
            r"(Current estimate: )(\x1b\[[0-9;]*m)?([^ \x1b]+(?: [^\x1b ]+)?)"
            r"(\x1b\[[0-9;]*m)?( *)", field_raw)
        if not match:
            issues.append("malformed estimate progress field %r" % field_raw)
            return None
        prefix_text, open_code, body, close_code, _pad = match.groups()
        parts = body.split(" ", 1)
        value_part = parts[0]
        unit_part = parts[1] if len(parts) > 1 else ""
        if not PROGRESS_ESTIMATE_BODY_RE.match(value_part):
            issues.append("unrecognized estimate progress value %r" % value_part)
            return None
        content = prefix_text + (open_code or "") + "<est>"
        if unit_part:
            content += " " + unit_part
        content += close_code or ""
        target_width = progress_display_width(field_raw)
        field_norm = content
        if progress_display_width(content) < target_width:
            field_norm += " " * (target_width - progress_display_width(content))
    else:
        field_norm = field_raw
    normalized_line = (
        " " + PROGRESS_SPINNER_PLACEHOLDER + " " + field_norm + " " + bar_raw +
        " ETA " + eta_norm + " ")
    message_visible = PROGRESS_ANSI_RE.sub("", field_raw).strip()
    drop = False
    header_present = header is not None and header != ""
    if not header_present and message_visible != "Measuring shell spawning time":
        drop = True
    if template_type == "default" and message_visible == "Initial run":
        drop = True
    if bar_raw and "░" not in bar_raw and "█" in bar_raw:
        drop = True
    normalized = (header + "\n" + normalized_line) if header_present else normalized_line
    return {
        "normalized": normalized,
        "drop": drop,
        "header_present": header_present,
        "bar": bar_raw,
        "field": field_norm,
        "eta": eta_norm,
        "spinner": spinner,
        "template_type": template_type,
    }


def infer_progress_frame_width(data, widths):
    if not data:
        return None
    lines = data.split("\n")
    template_line = lines[-1]
    if " ETA " not in template_line:
        return None
    bar_count = template_line.count("█") + template_line.count("░")
    matches = []
    for candidate in widths:
        effective = candidate if candidate > 0 else PROGRESS_EFFECTIVE_WIDTH
        if bar_count == max(0, effective - 48):
            matches.append(candidate)
    if len(matches) == 1:
        return matches[0]
    return None


def normalize_progress_stream(text, width=80, widths=None):
    issues = []
    entries = split_progress_entries(text)
    kept_widths = set()
    for index, (clear, data) in enumerate(entries):
        if not clear:
            continue
        rows = parse_progress_clear(clear)
        if rows is None:
            issues.append("invalid progress clear structure at entry %d: %r" % (index, clear))
            continue
        if index == 0:
            previous_rows = 0
        else:
            previous_data = entries[index - 1][1]
            if not previous_data:
                previous_rows = 0
            elif widths is None:
                previous_rows = progress_frame_rows(previous_data, width)
            else:
                previous_width = infer_progress_frame_width(previous_data, widths)
                if previous_width is None:
                    issues.append(
                        "cannot infer progress frame width at entry %d" % (index - 1))
                    previous_rows = None
                else:
                    previous_rows = progress_frame_rows(previous_data, previous_width)
        if previous_rows is not None and rows != previous_rows:
            issues.append(
                "progress clear row mismatch at entry %d: clear %d previous %d"
                % (index, rows, previous_rows))
    output = []
    previous_kept_rows = None
    previous_kept_normalized = None
    for clear, data in entries:
        if data == "":
            if clear:
                if previous_kept_rows is not None:
                    output.append(progress_clear_sequence(previous_kept_rows))
                previous_kept_rows = None
                previous_kept_normalized = None
            continue
        parsed = parse_progress_frame(data, width, issues)
        if parsed is not None:
            if parsed["drop"]:
                continue
            normalized = parsed["normalized"]
            if previous_kept_normalized is not None and normalized == previous_kept_normalized:
                continue
            if widths is None:
                frame_width = width
            else:
                frame_width = infer_progress_frame_width(data, widths)
                if frame_width is None:
                    issues.append("cannot infer progress frame width for kept frame")
                    frame_width = widths[0]
                kept_widths.add(frame_width)
            if previous_kept_rows is not None:
                output.append(progress_clear_sequence(previous_kept_rows))
            output.append(normalized)
            previous_kept_rows = progress_frame_rows(data, frame_width)
            previous_kept_normalized = normalized
        else:
            if clear and previous_kept_rows is not None:
                output.append(progress_clear_sequence(previous_kept_rows))
            output.append(data)
            previous_kept_rows = None
            previous_kept_normalized = None
    if widths is not None:
        for candidate in widths:
            if candidate not in kept_widths:
                issues.append(
                    "progress resize probe missing kept frame at width %d" % candidate)
    return "".join(output), issues


def _progress_fixture_line(message, *, spinner="⠋", eta="00:00:00", bar=None,
                           initial=False):
    if bar is None:
        bar = "░" * 32
    if initial:
        field = ("Initial run: " + message).ljust(30)
    else:
        field = message.ljust(30)
    return " " + spinner + " " + field + " " + bar + " ETA " + eta + " "


def _progress_fixture_frame(header, template):
    return (header + "\n" + template) if header else template


def self_check_progress_normalization():
    header = "Benchmark 1: sleep 0.25"
    empty_bar = "░" * 32
    half_bar = "█" * 16 + "░" * 16
    full_bar = "█" * 32
    initial_frame = _progress_fixture_frame(
        header, _progress_fixture_line("00:00:00", initial=True, bar=empty_bar))
    estimate_frame = _progress_fixture_frame(
        header, _progress_fixture_line("Current estimate: 250.5 ms", bar=half_bar))
    colored_header = "\x1b[1mBenchmark 1\x1b[0m: \x1b[1;37msleep 0.25\x1b[0m"
    colored_field = (
        "Current estimate: \x1b[32m250.5 ms\x1b[0m    ")
    colored_frame = _progress_fixture_frame(
        colored_header,
        " ⠋ " + colored_field + " " + half_bar + " ETA 00:00:00 ")
    plain_frame = _progress_fixture_frame(
        header,
        " ⠋ " + "Current estimate: 250.5 ms    " + " " + half_bar +
        " ETA 00:00:00 ")
    narrow_frame = _progress_fixture_frame(
        header,
        " ⠋ " + "Current estimate: 250.5 ms    " + " " + ("█" * 6 + "░" * 6) +
        " ETA 00:00:00 ")

    # Spinner, elapsed/ETA/estimate values, and consecutive duplicate frames.
    repeated = (
        initial_frame + "\x1b[1A\r\x1b[2K\x1b[1B\r\x1b[2K\x1b[1A" +
        _progress_fixture_frame(
            header, _progress_fixture_line(
                "00:00:03", spinner="⠙", eta="00:00:01", initial=True, bar=empty_bar)) +
        "\x1b[1A\r\x1b[2K\x1b[1B\r\x1b[2K\x1b[1A" + estimate_frame +
        "\x1b[1A\r\x1b[2K\x1b[1B\r\x1b[2K\x1b[1A" +
        _progress_fixture_frame(
            header, _progress_fixture_line(
                "Current estimate: 251.2 ms", spinner="⠹", eta="00:00:03",
                bar=half_bar)) +
        "\x1b[1A\r\x1b[2K\x1b[1B\r\x1b[2K\x1b[1A")
    repeated_norm, issues = normalize_progress_stream(repeated, 80)
    if issues:
        raise SystemExit(
            "differential_hyperfine: progress normalization validation self-check "
            "failed on repeated frames: " + repr(issues))
    if repeated_norm.count("\n") != 2:
        raise SystemExit(
            "differential_hyperfine: progress normalization did not collapse "
            "repeated frames: " + repr(repeated_norm))
    for token in ("<elapsed>", "<eta~~~>", "<est>", "250.5", "251.2", "00:00:00"):
        present = token in repeated_norm
        if token.startswith("0") or token.startswith("25"):
            if present:
                raise SystemExit(
                    "differential_hyperfine: progress normalization kept raw value %r: %r"
                    % (token, repeated_norm))
        elif not present:
            raise SystemExit(
                "differential_hyperfine: progress normalization dropped placeholder %r: %r"
                % (token, repeated_norm))
    if PROGRESS_SPINNER_PLACEHOLDER + " " not in repeated_norm:
        raise SystemExit(
            "differential_hyperfine: progress normalization did not replace spinner")

    # ANSI preservation and color difference preservation.
    colored_norm, issues = normalize_progress_stream(colored_frame + "\x1b[1A\r\x1b[2K\x1b[1B\r\x1b[2K\x1b[1A", 80)
    plain_norm, plain_issues = normalize_progress_stream(plain_frame, 80)
    if issues or plain_issues:
        raise SystemExit(
            "differential_hyperfine: progress normalization ANSI self-check issues: "
            + repr((issues, plain_issues)))
    if "\x1b[32m" not in colored_norm or "\x1b[0m" not in colored_norm or \
            "\x1b[1;37m" not in colored_norm:
        raise SystemExit(
            "differential_hyperfine: progress normalization dropped ANSI color: "
            + repr(colored_norm))
    if "\x1b[" in plain_norm or colored_norm == plain_norm:
        raise SystemExit(
            "differential_hyperfine: progress normalization did not preserve color "
            "difference")

    # Bar width and fill preservation.
    narrow_norm, narrow_issues = normalize_progress_stream(narrow_frame, 60)
    wide_norm, wide_issues = normalize_progress_stream(plain_frame, 80)
    if narrow_issues or wide_issues:
        raise SystemExit(
            "differential_hyperfine: progress normalization bar self-check issues: "
            + repr((narrow_issues, wide_issues)))
    if narrow_norm.count("█") != 6 or narrow_norm.count("░") != 6:
        raise SystemExit(
            "differential_hyperfine: progress normalization changed narrow bar: "
            + repr(narrow_norm))
    if wide_norm.count("█") != 16 or wide_norm.count("░") != 16:
        raise SystemExit(
            "differential_hyperfine: progress normalization changed wide bar: "
            + repr(wide_norm))

    # Transient no-header, bare Initial run, and fully-filled frames collapse.
    transient = (
        _progress_fixture_frame(None, _progress_fixture_line("Initial run")) +
        "\r\x1b[2K" +
        _progress_fixture_frame(header, _progress_fixture_line("Initial run")) +
        "\x1b[1A\r\x1b[2K\x1b[1B\r\x1b[2K\x1b[1A" + initial_frame +
        "\x1b[1A\r\x1b[2K\x1b[1B\r\x1b[2K\x1b[1A" +
        _progress_fixture_frame(
            header, _progress_fixture_line("Current estimate: 250.5 ms", bar=full_bar)) +
        "\x1b[1A\r\x1b[2K\x1b[1B\r\x1b[2K\x1b[1A")
    transient_norm, issues = normalize_progress_stream(transient, 80)
    if issues:
        raise SystemExit(
            "differential_hyperfine: progress transient self-check issues: " + repr(issues))
    initial_only, initial_issues = normalize_progress_stream(
        initial_frame + "\x1b[1A\r\x1b[2K\x1b[1B\r\x1b[2K\x1b[1A", 80)
    if initial_issues or transient_norm != initial_only:
        raise SystemExit(
            "differential_hyperfine: progress transient frames not dropped: %r versus %r"
            % (transient_norm, initial_only))

    # Clear validation rejects a clear whose row count mismatches the frame.
    invalid_clear = initial_frame + "\r\x1b[2K" + estimate_frame
    _bad_norm, bad_issues = normalize_progress_stream(invalid_clear, 80)
    if not bad_issues:
        raise SystemExit(
            "differential_hyperfine: progress clear validation accepted a short clear")

    # Idempotence over every fixture and width.
    for raw, width in ((repeated, 80), (colored_frame, 80), (plain_frame, 80),
                       (narrow_frame, 60), (transient, 80), (invalid_clear, 80)):
        first, first_issues = normalize_progress_stream(raw, width)
        second, second_issues = normalize_progress_stream(first, width)
        if first_issues and raw != invalid_clear:
            raise SystemExit(
                "differential_hyperfine: progress idempotence fixture issues: "
                + repr(first_issues))
        if not first_issues and (second != first or second_issues):
            raise SystemExit(
                "differential_hyperfine: progress normalization not idempotent: %r -> %r "
                "(issues %r)" % (first, second, second_issues))

    # Resize validation uses each previous frame's own width for its clear rows.
    wide_resize_frame = _progress_fixture_frame(
        header, _progress_fixture_line("00:00:00", initial=True, bar=empty_bar))
    narrow_resize_frame = _progress_fixture_frame(
        header, _progress_fixture_line("00:00:00", initial=True, bar=""))
    narrow_resize_estimate = _progress_fixture_frame(
        header, _progress_fixture_line("Current estimate: 250.5 ms", bar=""))
    resize_raw = (
        wide_resize_frame + progress_clear_sequence(2) + narrow_resize_frame +
        progress_clear_sequence(3) + narrow_resize_estimate +
        progress_clear_sequence(3))
    resize_norm, resize_issues = normalize_progress_stream(
        resize_raw, widths=(80, 40))
    if resize_issues:
        raise SystemExit(
            "differential_hyperfine: progress resize self-check issues: "
            + repr(resize_issues))
    if resize_norm.count("░") != 32:
        raise SystemExit(
            "differential_hyperfine: progress resize self-check lost wide bar: "
            + repr(resize_norm))
    if (progress_clear_sequence(2) not in resize_norm or
            progress_clear_sequence(3) not in resize_norm):
        raise SystemExit(
            "differential_hyperfine: progress resize self-check lost width clears: "
            + repr(resize_norm))
    resize_second, resize_second_issues = normalize_progress_stream(
        resize_norm, widths=(80, 40))
    if resize_second != resize_norm or resize_second_issues:
        raise SystemExit(
            "differential_hyperfine: progress resize normalization not idempotent: "
            + repr((resize_norm, resize_second, resize_second_issues)))
    _wide_only_norm, wide_only_issues = normalize_progress_stream(
        wide_resize_frame + progress_clear_sequence(2), widths=(80, 40))
    if not any("missing kept frame" in issue for issue in wide_only_issues):
        raise SystemExit(
            "differential_hyperfine: progress resize self-check accepted missing width")
    _wide_wrong_clear, wrong_clear_issues = normalize_progress_stream(
        wide_resize_frame + progress_clear_sequence(3) + narrow_resize_frame,
        widths=(80, 40))
    if not any("clear row mismatch" in issue for issue in wrong_clear_issues):
        raise SystemExit(
            "differential_hyperfine: progress resize self-check accepted wrong clear")


def normalize_json_text(text):
    formats = set()
    def repl(match):
        token = match.group(2)
        cls = numeric_class(token)
        if cls:
            formats.add(cls)
        return match.group(1) + placeholder_for(token)
    text = JSON_FIELD_RE.sub(repl, text)
    return text, sorted(formats)


def split_csv_cells(line):
    cells = []
    current = []
    in_quotes = False
    i = 0
    while i < len(line):
        ch = line[i]
        if in_quotes:
            current.append(ch)
            if ch == '"':
                if i + 1 < len(line) and line[i + 1] == '"':
                    current.append('"')
                    i += 1
                else:
                    in_quotes = False
        else:
            if ch == '"':
                in_quotes = True
                current.append(ch)
            elif ch == ",":
                cells.append("".join(current))
                current = []
            else:
                current.append(ch)
        i += 1
    cells.append("".join(current))
    return cells


def unquote_csv_cell(cell):
    if len(cell) >= 2 and cell.startswith('"') and cell.endswith('"'):
        return cell[1:-1].replace('""', '"')
    return cell


def normalize_csv_text(text):
    lines = text.splitlines(keepends=True)
    if not lines:
        return text, []
    numeric_cols = set()
    output = []
    formats = set()
    for line_index, line in enumerate(lines):
        if line.endswith("\r\n"):
            body, term = line[:-2], "\r\n"
        elif line.endswith("\n") or line.endswith("\r"):
            body, term = line[:-1], line[-1]
        else:
            body, term = line, ""
        cells = split_csv_cells(body)
        if line_index == 0:
            headers = [unquote_csv_cell(cell) for cell in cells]
            for index, header in enumerate(headers):
                if re.search(r"_(mean|stddev|median|min|max)$", header):
                    numeric_cols.add(index)
            output.append(body + term)
            continue
        for index in numeric_cols:
            if index >= len(cells):
                continue
            raw = cells[index]
            if raw == "":
                continue
            value = unquote_csv_cell(raw)
            if FULL_NUM_RE.match(value.strip()):
                token = value.strip()
                cls = numeric_class(token)
                if cls:
                    formats.add(cls)
                a = placeholder_for(token)
                cells[index] = a
        output.append(",".join(cells) + term)
    return "".join(output), sorted(formats)


class Context:
    def __init__(self, tmp, probe, reference, candidate):
        self.tmp = tmp
        self.probe = probe
        self.reference = reference
        self.candidate = candidate


def base_environment(tmp, probe):
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(tmp),
        "TMPDIR": str(tmp),
        "LANG": "C",
        "LC_ALL": "C",
        "TZ": "UTC",
        "TERM": "xterm-256color" if (probe.pty_width or probe.stderr_pty_width) else "dumb",
    }
    for key, value in probe.env.items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    return env


def write_fixtures(tmp, probe):
    fixtures = {"child.py": (CHILD_SCRIPT, 0o755)}
    fixtures.update(probe.files)
    initial = {}
    for rel, spec in fixtures.items():
        if isinstance(spec, tuple):
            content, mode = spec
        else:
            content, mode = spec, 0o644
        path = tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode("utf-8")
        path.write_bytes(data)
        os.chmod(path, mode)
        initial[rel] = data
    return initial


def normalize_paths(text, ctx):
    variants = {str(ctx.tmp), os.path.realpath(str(ctx.tmp))}
    for variant in sorted(variants, key=len, reverse=True):
        if variant:
            text = text.replace(variant, "<TMP>")
    for path, token in ((sys.executable, "<PYTHON>"),
                        (ctx.reference, "<BIN>"),
                        (ctx.candidate, "<BIN>")):
        if path:
            text = text.replace(path, token)
            real = os.path.realpath(path)
            if real and real != path:
                text = text.replace(real, token)
    return text


def normalize_text(text, ctx, *, normalize_numbers=True, relpath=None):
    text = normalize_paths(text, ctx)
    text = TIMESTAMP_RE.sub("<TIMESTAMP>", text)
    text = normalize_panic_thread_id(text)
    if relpath is not None and relpath.endswith(".offsetprev"):
        return "<OFFSET>"
    if not normalize_numbers:
        return text
    if relpath is not None:
        if relpath.endswith(".json"):
            normalized, _ = normalize_json_text(text)
            return normalized
        if relpath.endswith(".csv"):
            normalized, _ = normalize_csv_text(text)
            return normalized
    return strip_timing_warnings(normalize_general_numbers(text))


def extract_markers(text):
    if not text:
        return []
    return [line for line in text.splitlines() if MARKER_RE.match(line)]


def collect_effects(tmp, initial, ctx):
    effects = {}
    numeric_formats = {}
    files = []
    for root, dirs, names in os.walk(tmp):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            path = Path(root) / name
            rel = path.relative_to(tmp).as_posix()
            files.append((rel, path))
    for rel, path in sorted(files):
        data = path.read_bytes()
        if rel in initial and initial[rel] == data:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = "<base64:" + base64.b64encode(data).decode("ascii") + ">"
            effects[rel] = text
            continue
        if rel.endswith(".offsetprev"):
            effects[rel] = "<OFFSET>"
            continue
        if rel.endswith(".json"):
            normalized, formats = normalize_json_text(normalize_paths(text, ctx))
            normalized = TIMESTAMP_RE.sub("<TIMESTAMP>", normalized)
            effects[rel] = normalized
            if formats:
                numeric_formats[rel] = formats
        elif rel.endswith(".csv"):
            normalized, formats = normalize_csv_text(normalize_paths(text, ctx))
            normalized = TIMESTAMP_RE.sub("<TIMESTAMP>", normalized)
            effects[rel] = normalized
            if formats:
                numeric_formats[rel] = formats
        else:
            effects[rel] = normalize_text(
                text, ctx, normalize_numbers=ctx.probe.normalize_numbers, relpath=rel)
    return effects, numeric_formats


def run_plain(binary, probe, tmp, ctx_env):
    args = [binary] + probe.args
    stdin_bytes = probe.stdin.encode("utf-8") if probe.stdin is not None else None
    preexec_fn = seccomp_preexec_fn() if probe.deny_perf_open else None
    started = time.monotonic()
    try:
        result = subprocess.run(
            args, cwd=str(tmp), env=ctx_env,
            input=stdin_bytes,
            stdin=None if stdin_bytes is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=probe.timeout, start_new_session=True,
            preexec_fn=preexec_fn)
        return result.returncode, result.stdout, result.stderr, False, time.monotonic() - started
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout or b""
        err = exc.stderr or b""
        return None, out, err, True, time.monotonic() - started
    except subprocess.SubprocessError as exc:
        if preexec_fn is not None:
            raise SystemExit(
                "differential_hyperfine: seccomp denial instrument failed "
                "for probe %s: %s" % (probe.id, exc))
        raise


def run_pty_stdout(binary, probe, tmp, ctx_env):
    master, slave = pty.openpty()
    if probe.pty_width:
        fcntl.ioctl(slave, termios.TIOCSWINSZ,
                    struct.pack("HHHH", 24, probe.pty_width, 0, 0))
    args = [binary] + probe.args
    started = time.monotonic()
    proc = subprocess.Popen(
        args, cwd=str(tmp), env=ctx_env, stdin=subprocess.DEVNULL,
        stdout=slave, stderr=subprocess.PIPE, start_new_session=True)
    os.close(slave)
    out = bytearray()
    err = bytearray()
    err_fd = proc.stderr.fileno()
    timed_out = False
    deadline = started + probe.timeout
    closed = set()
    try:
        while True:
            if time.monotonic() > deadline:
                timed_out = True
                break
            watched = [fd for fd in (master, err_fd) if fd not in closed]
            if not watched:
                break
            ready, _, _ = select.select(watched, [], [], 0.05)
            for fd in ready:
                try:
                    data = os.read(fd, 4096)
                except OSError:
                    data = b""
                if not data:
                    closed.add(fd)
                    continue
                if fd == master:
                    out.extend(data)
                else:
                    err.extend(data)
            if proc.poll() is not None and all(
                    not select.select([fd], [], [], 0)[0]
                    for fd in (master, err_fd) if fd not in closed):
                break
        if timed_out:
            try:
                os.killpg(proc.pid, 15)
            except OSError:
                pass
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, 9)
                except OSError:
                    pass
                proc.wait()
        else:
            proc.wait()
    finally:
        try:
            os.close(master)
        except OSError:
            pass
        try:
            proc.stderr.close()
        except OSError:
            pass
    rc = None if timed_out else proc.returncode
    return rc, bytes(out), bytes(err), timed_out, time.monotonic() - started


def run_pty_streams(binary, probe, tmp, ctx_env):
    master_fds = []
    read_fds = {}
    slave_map = {}
    resize_fd = None
    if probe.pty_width:
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ,
                    struct.pack("HHHH", 24, probe.pty_width, 0, 0))
        master_fds.append(master)
        read_fds[master] = "stdout"
        slave_map["stdout"] = slave
    if probe.stderr_pty_width:
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ,
                    struct.pack("HHHH", 24, probe.stderr_pty_width, 0, 0))
        master_fds.append(master)
        read_fds[master] = "stderr"
        slave_map["stderr"] = slave
        if probe.stderr_resize_width is not None:
            resize_fd = slave
    args = [binary] + probe.args
    started = time.monotonic()
    proc = subprocess.Popen(
        args, cwd=str(tmp), env=ctx_env, stdin=subprocess.DEVNULL,
        stdout=slave_map.get("stdout") if probe.pty_width else subprocess.PIPE,
        stderr=slave_map.get("stderr") if probe.stderr_pty_width else subprocess.PIPE,
        start_new_session=True)
    for name, slave in slave_map.items():
        if name == "stderr" and resize_fd is not None:
            continue
        os.close(slave)
    buffers = {"stdout": bytearray(), "stderr": bytearray()}
    if not probe.pty_width:
        read_fds[proc.stdout.fileno()] = "stdout"
    if not probe.stderr_pty_width:
        read_fds[proc.stderr.fileno()] = "stderr"
    closed = set()
    timed_out = False
    resized = False
    resize_trigger = (probe.stderr_resize_trigger.encode("utf-8")
                      if probe.stderr_resize_trigger is not None else None)
    deadline = started + probe.timeout
    try:
        while True:
            if time.monotonic() > deadline:
                timed_out = True
                break
            watched = [fd for fd in read_fds if fd not in closed]
            if not watched:
                break
            ready, _, _ = select.select(watched, [], [], 0.05)
            for fd in ready:
                try:
                    data = os.read(fd, 4096)
                except OSError:
                    data = b""
                if not data:
                    closed.add(fd)
                    continue
                buffers[read_fds[fd]].extend(data)
                if (resize_fd is not None and not resized and
                        read_fds[fd] == "stderr" and
                        resize_trigger is not None and
                        resize_trigger in buffers["stderr"]):
                    fcntl.ioctl(resize_fd, termios.TIOCSWINSZ,
                                struct.pack("HHHH", 24, probe.stderr_resize_width,
                                            0, 0))
                    resized = True
            if proc.poll() is not None and all(
                    not select.select([fd], [], [], 0)[0]
                    for fd in read_fds if fd not in closed):
                break
        if timed_out:
            try:
                os.killpg(proc.pid, 15)
            except OSError:
                pass
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, 9)
                except OSError:
                    pass
                proc.wait()
        else:
            proc.wait()
    finally:
        for master in master_fds:
            try:
                os.close(master)
            except OSError:
                pass
        if resize_fd is not None:
            try:
                os.close(resize_fd)
            except OSError:
                pass
        try:
            if proc.stdout is not None:
                proc.stdout.close()
        except OSError:
            pass
        try:
            if proc.stderr is not None:
                proc.stderr.close()
        except OSError:
            pass
    rc = None if timed_out else proc.returncode
    return (rc, bytes(buffers["stdout"]), bytes(buffers["stderr"]), timed_out,
            time.monotonic() - started)


def observe(binary, probe, root_tmp, ctx_base):
    tmp = Path(tempfile.mkdtemp(prefix="hf-diff-", dir=str(root_tmp)))
    try:
        initial = write_fixtures(tmp, probe)
        env = base_environment(tmp, probe)
        ctx = Context(tmp, probe, ctx_base["reference"], ctx_base["candidate"])
        if probe.stderr_pty_width is not None:
            rc, out, err, timed_out, _ = run_pty_streams(binary, probe, tmp, env)
        elif probe.pty_width:
            rc, out, err, timed_out, _ = run_pty_stdout(binary, probe, tmp, env)
        else:
            rc, out, err, timed_out, _ = run_plain(binary, probe, tmp, env)
        stdout_raw = out.decode("utf-8", "replace")
        stderr_raw = err.decode("utf-8", "replace")
        if probe.pty_width or probe.stderr_pty_width:
            stdout_raw = stdout_raw.replace("\r\n", "\n")
            stderr_raw = stderr_raw.replace("\r\n", "\n")
        stdout = normalize_text(
            stdout_raw, ctx, normalize_numbers=probe.normalize_numbers)
        if probe.progress:
            progress_widths = None
            if probe.stderr_resize_width is not None:
                progress_widths = (probe.stderr_pty_width or 80,
                                   probe.stderr_resize_width)
            raw_normalized, progress_issues = normalize_progress_stream(
                stderr_raw, probe.stderr_pty_width or 80, widths=progress_widths)
            if progress_issues:
                raise SystemExit(
                    "differential_hyperfine: progress normalization validation "
                    "failed for probe %s: %s" % (probe.id, "; ".join(progress_issues)))
            stderr = normalize_paths(raw_normalized, ctx)
        else:
            stderr = normalize_text(
                stderr_raw, ctx, normalize_numbers=probe.normalize_numbers)
        effects, numeric_formats = collect_effects(tmp, initial, ctx)
        return {
            "exit": rc,
            "timed_out": timed_out,
            "stdout": stdout,
            "stderr": stderr,
            "stdout_markers": extract_markers(stdout_raw),
            "stderr_markers": extract_markers(stderr_raw),
            "effects": effects,
            "effect_numeric_formats": numeric_formats,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def stable_value(observation, field):
    if field not in observation:
        raise ValueError("probe focus names unknown field: " + field)
    return observation[field]


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def binary_provenance(path, *, reference=False, args=None):
    resolved = str(Path(path).resolve())
    info = {
        "path": path,
        "resolved_path": resolved,
        "size_bytes": os.path.getsize(resolved),
        "sha256": sha256_file(resolved),
    }
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", "/tmp"),
        "TMPDIR": os.environ.get("TMPDIR", "/tmp"),
        "LANG": "C", "LC_ALL": "C", "TZ": "UTC", "TERM": "dumb",
    }
    try:
        result = subprocess.run(
            [resolved, "--version"], env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        info["version_command_exit"] = result.returncode
        info["version"] = result.stdout.decode("utf-8", "replace").strip()
        info["version_stderr"] = result.stderr.decode("utf-8", "replace").strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        info["version"] = None
        info["version_error"] = str(exc)
    if reference:
        commit = None
        source_root = None
        cursor = Path(resolved).parent
        for _ in range(6):
            if (cursor / ".git").exists():
                source_root = str(cursor)
                break
            if cursor.parent == cursor:
                break
            cursor = cursor.parent
        if source_root:
            try:
                git = subprocess.run(
                    ["git", "-C", source_root, "rev-parse", "HEAD"],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, timeout=10)
                if git.returncode == 0:
                    commit = git.stdout.decode().strip()
            except (OSError, subprocess.TimeoutExpired):
                commit = None
        info["source_root"] = source_root
        info["commit"] = (args.reference_commit if args and args.reference_commit else commit)
        inferred_build = None
        if source_root and (Path(source_root) / "Cargo.toml").is_file() \
                and (Path(source_root) / "Cargo.lock").is_file() \
                and resolved.endswith("/target/release/hyperfine"):
            inferred_build = "cargo build --release --locked"
        info["build_command"] = (
            args.reference_build_command if args and args.reference_build_command
            else (inferred_build if inferred_build else
                  "not supplied (pass --reference-build-command)"))
        embedded_rustc = None
        try:
            with open(resolved, "rb") as handle:
                matched = re.search(rb"rustc version ([^\x00\n]+)", handle.read())
            if matched:
                embedded_rustc = "rustc " + matched.group(1).decode("utf-8", "replace").strip()
        except OSError:
            embedded_rustc = None
        info["toolchain"] = (
            args.reference_toolchain if args and args.reference_toolchain
            else (embedded_rustc if embedded_rustc else
                  "not supplied (pass --reference-toolchain)"))
        info["embedded_rustc"] = embedded_rustc
    return info


def host_facts():
    facts = {
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "utc_date": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    paranoid = Path("/proc/sys/kernel/perf_event_paranoid")
    try:
        facts["perf_event_paranoid"] = paranoid.read_text(encoding="utf-8").strip()
    except OSError:
        facts["perf_event_paranoid"] = None
    for tool in ("rustc", "cargo"):
        executable = shutil.which(tool)
        if executable:
            try:
                result = subprocess.run(
                    [executable, "--version"], stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
                facts["host_" + tool] = result.stdout.decode("utf-8", "replace").strip()
            except (OSError, subprocess.TimeoutExpired):
                facts["host_" + tool] = None
        else:
            facts["host_" + tool] = None
    return facts


def main():
    self_check_outliers_normalization()
    self_check_progress_normalization()
    self_check_panic_thread_id_normalization()
    parser = argparse.ArgumentParser(
        description="Run differential hyperfine 2.0.X probes against a candidate binary.")
    parser.add_argument("--reference", required=True, help="built hyperfine reference binary")
    parser.add_argument("--candidate", default="./bin/hyperfart", help="candidate binary")
    parser.add_argument("--report", default=None, help="write JSON report to this file")
    parser.add_argument("--repeats", type=int, default=2, help="executions per binary per probe")
    parser.add_argument("--timeout", type=float, default=20.0, help="per-probe timeout seconds")
    parser.add_argument("--filter", default=None, help="only run probes whose id contains text")
    parser.add_argument("--reference-commit", default=None)
    parser.add_argument("--reference-build-command", default=None)
    parser.add_argument("--reference-toolchain", default=None)
    args = parser.parse_args()

    if args.repeats < 1:
        parser.error("--repeats must be at least 1")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    for label, path in (("reference", args.reference), ("candidate", args.candidate)):
        if not os.path.isfile(path) or not os.access(path, os.X_OK):
            print(f"differential_hyperfine: {label} binary missing or not executable: {path}",
                  file=sys.stderr)
            return 2
    reference_path = os.path.abspath(args.reference)
    candidate_path = os.path.abspath(args.candidate)

    probes = define_probes()
    seen_ids = set()
    valid_focus = {"exit", "stdout", "stderr", "effects", "stdout_markers",
                   "stderr_markers", "effect_numeric_formats"}
    for probe in probes:
        if not probe.id or probe.id in seen_ids:
            print(f"differential_hyperfine: duplicate or empty probe id: {probe.id!r}",
                  file=sys.stderr)
            return 2
        seen_ids.add(probe.id)
        for field in probe.focus:
            if field not in valid_focus:
                print(f"differential_hyperfine: probe {probe.id} has invalid focus field {field}",
                      file=sys.stderr)
                return 2
        if not isinstance(probe.args, list) or not all(isinstance(a, str) for a in probe.args):
            print(f"differential_hyperfine: probe {probe.id} args must be strings",
                  file=sys.stderr)
            return 2
    if args.filter:
        probes = [probe for probe in probes if args.filter in probe.id]
        if not probes:
            print("differential_hyperfine: filter matched no probes", file=sys.stderr)
            return 2

    reference_info = binary_provenance(reference_path, reference=True, args=args)
    candidate_info = binary_provenance(candidate_path)
    host = host_facts()
    current_platform = platform.system().lower()

    results = []
    by_status = {}
    by_area = {}

    root_tmp = Path(tempfile.mkdtemp(prefix="hf-diff-root-"))
    try:
        for probe in probes:
            if probe.timeout == 20.0:
                probe.timeout = args.timeout
            record = {
                "id": probe.id,
                "area": probe.area,
                "description": probe.description,
                "args": probe.args,
                "focus": list(probe.focus),
                "notes": probe.notes,
            }
            if probe.unavailable:
                record.update({
                    "status": "unavailable",
                    "unavailable_reason": probe.unavailable,
                    "observations": None,
                    "repeat_consistent": None,
                })
                results.append(record)
                by_status["unavailable"] = by_status.get("unavailable", 0) + 1
                area_counts = by_area.setdefault(probe.area, {})
                area_counts["unavailable"] = area_counts.get("unavailable", 0) + 1
                continue
            if probe.platforms and current_platform not in probe.platforms:
                record.update({
                    "status": "unavailable",
                    "unavailable_reason": (
                        "probe requires platform " + ", ".join(probe.platforms) +
                        "; current platform is " + current_platform),
                    "observations": None,
                    "repeat_consistent": None,
                })
                results.append(record)
                by_status["unavailable"] = by_status.get("unavailable", 0) + 1
                area_counts = by_area.setdefault(probe.area, {})
                area_counts["unavailable"] = area_counts.get("unavailable", 0) + 1
                continue
            if probe.deny_perf_open:
                spec = seccomp_perf_open_spec()
                if spec is None:
                    record.update({
                        "status": "unavailable",
                        "unavailable_reason": (
                            "seccomp perf_event_open denial is defined only for "
                            "x86_64 (audit arch 0xc000003e, syscall 298) and "
                            "aarch64 (audit arch 0xc00000b7, syscall 241); "
                            "current machine is " + platform.machine()),
                        "observations": None,
                        "repeat_consistent": None,
                    })
                    results.append(record)
                    by_status["unavailable"] = by_status.get("unavailable", 0) + 1
                    area_counts = by_area.setdefault(probe.area, {})
                    area_counts["unavailable"] = area_counts.get("unavailable", 0) + 1
                    continue
                audit_arch, syscall_nr = spec
                seccomp_note = (
                    "seccomp BPF audit arch 0x%08x, perf_event_open syscall %d, "
                    "returns SECCOMP_RET_ERRNO|EACCES; PR_SET_NO_NEW_PRIVS set "
                    "before exec." % (audit_arch, syscall_nr))
                record["notes"] = (record["notes"] + " " + seccomp_note).strip()

            ctx_base = {"reference": reference_path, "candidate": candidate_path}
            runs = {"reference": [], "candidate": []}
            for binary_key, binary_path in (("reference", reference_path),
                                            ("candidate", candidate_path)):
                for _ in range(args.repeats):
                    runs[binary_key].append(
                        observe(binary_path, probe, root_tmp, ctx_base))

            repeat_consistent = {}
            repeat_differences = {}
            unfocused_differences = {}
            for binary_key in ("reference", "candidate"):
                values = runs[binary_key]
                first = values[0]
                differing = []
                for field in probe.focus:
                    if any(run.get(field) != first.get(field) for run in values[1:]):
                        differing.append(field)
                        samples = []
                        for run in values:
                            samples.append(run.get(field))
                        repeat_differences[binary_key + "." + field] = samples
                for field in first:
                    if field in probe.focus:
                        continue
                    if any(run.get(field) != first.get(field) for run in values[1:]):
                        unfocused_differences[binary_key + "." + field] = [
                            run.get(field) for run in values]
                repeat_consistent[binary_key] = not differing
            if not all(repeat_consistent.values()):
                status = "nondeterministic"
                notes = record["notes"]
                differing_fields = sorted(repeat_differences)
                if notes:
                    notes += " "
                notes += ("Focused fields varying across repeats: " +
                          ", ".join(differing_fields) + ".")
            else:
                ref_obs = runs["reference"][0]
                cand_obs = runs["candidate"][0]
                matched = True
                for field in probe.focus:
                    if ref_obs[field] != cand_obs[field]:
                        matched = False
                        break
                status = "match" if matched else "diverge"
                notes = record["notes"]
            record.update({
                "status": status,
                "notes": notes,
                "observations": {
                    "reference": runs["reference"][0],
                    "candidate": runs["candidate"][0],
                },
                "repeat_consistent": repeat_consistent,
            })
            if repeat_differences:
                record["repeat_differences"] = repeat_differences
            if unfocused_differences:
                record["unfocused_repeat_differences"] = unfocused_differences

            results.append(record)
            by_status[status] = by_status.get(status, 0) + 1
            area_counts = by_area.setdefault(probe.area, {})
            area_counts[status] = area_counts.get(status, 0) + 1
    finally:
        shutil.rmtree(root_tmp, ignore_errors=True)

    report = {
        "harness": {
            "name": "differential_hyperfine.py",
            "version": "1",
            "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"),
            "repeats": args.repeats,
            "timeout_seconds": args.timeout,
            "filter": args.filter,
            "normalization": (
                "Timings, memory values, timestamps, randomized offset values, "
                "temporary paths, and executable paths are normalized. "
                "Horizontal whitespace in stdout/stderr text is collapsed, "
                "timing-dependent initial-outlier warnings are removed, and "
                "CSV and JSON numeric notation classes are tracked separately in "
                "effect_numeric_formats; scientific tokens below 1e-3 are ignored "
                "because near-zero measurements switch representation. Rust panic "
                "thread ids of the form \"thread 'main' (<n>) panicked\" are "
                "normalized to \"thread 'main' (<tid>) panicked\" while panic "
                "location and message remain visible. Progress "
                "probes use normalize_progress_stream, which validates raw clear "
                "sequences against each previous frame's row count at its terminal "
                "width (including per-frame width inference for a mid-run resize "
                "probe), canonicalizes clears from the previous kept frame, replaces "
                "spinner glyphs and elapsed/ETA/estimate values with width-preserving "
                "placeholders while preserving ANSI, unit text, spacing, and bar fill, "
                "and drops transient or duplicate frames."),
            "stability_scope": (
                "Repeat consistency and status compare the fields listed in each "
                "probe's focus; variation in other recorded fields is retained "
                "under unfocused_repeat_differences."),
            "environment": (
                "Each probe runs in a fresh temporary directory with only PATH, "
                "HOME, TMPDIR, LANG=C, LC_ALL=C, TZ=UTC, and TERM set, plus "
                "probe-specific overrides; ambient HYPERFINE_*, color, and "
                "locale variables are removed."),
            "marker_pattern": MARKER_RE.pattern,
        },
        "reference": reference_info,
        "candidate": candidate_info,
        "host": host,
        "summary": {
            "total_probes": len(results),
            "by_status": by_status,
            "by_area": by_area,
        },
        "probes": results,
    }
    payload = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.report:
        try:
            Path(args.report).write_text(payload, encoding="utf-8")
        except OSError as exc:
            print(f"differential_hyperfine: cannot write report: {exc}", file=sys.stderr)
            return 2
    else:
        sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
