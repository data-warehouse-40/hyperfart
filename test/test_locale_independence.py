#!/usr/bin/env python3
"""Check environment and locale independence of hyperfart and hyperfart-plot."""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


if len(sys.argv) != 3:
    print(
        "usage: test_locale_independence.py <hyperfart> <hyperfart-plot>",
        file=sys.stderr,
    )
    sys.exit(2)

HYPERFART = str(Path(sys.argv[1]).resolve())
HYPERFART_PLOT = str(Path(sys.argv[2]).resolve())
TIMEOUT = 30
START_TIME = re.compile(rb'"start_time": "([^"]*)"')
START_TIME_VALUE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
COMMA_DECIMAL = re.compile(r"\d,\d")


def run(env, args, binary=HYPERFART):
    return subprocess.run(
        [binary] + args,
        env=env,
        capture_output=True,
        timeout=TIMEOUT,
    )


def assert_equal(label, actual, expected):
    if actual != expected:
        raise AssertionError("%s: expected %r, got %r" % (label, expected, actual))


def check(label, condition):
    if not condition:
        raise AssertionError(label)


def env_matrix(home):
    base = {
        "PATH": "/usr/bin:/bin",
        "HOME": home,
        "LANG": "C",
        "LC_ALL": "C",
        "TZ": "UTC",
        "TERM": "dumb",
    }

    def variant(**changes):
        result = dict(base)
        for key, value in changes.items():
            if value is None:
                result.pop(key, None)
            else:
                result[key] = value
        return result

    return {
        "c": base,
        "minimal": {},
        "minimal_no_path": {"PATH": "/nonexistent"},
        "c_utf8": variant(LC_ALL="C.UTF-8", LANG="C.UTF-8"),
        "lc_all_de": variant(LC_ALL="de_DE.UTF-8", LANG="de_DE.UTF-8"),
        "lc_all_fr": variant(LC_ALL="fr_FR.UTF-8", LANG="fr_FR.UTF-8"),
        "lang_de": variant(LC_ALL=None, LC_NUMERIC=None, LANG="de_DE.UTF-8"),
        "lc_numeric_de": variant(
            LC_ALL=None, LANG="C", LC_NUMERIC="de_DE.UTF-8"
        ),
        "lc_all_c_numeric_de": variant(
            LC_ALL="C", LC_NUMERIC="de_DE.UTF-8", LANG="de_DE.UTF-8"
        ),
        "tz_auckland": variant(TZ="Pacific/Auckland"),
    }


def normalized_json(raw):
    matches = START_TIME.findall(raw)
    assert_equal("start_time occurrence count", len(matches), 1)
    matched = START_TIME_VALUE.match(matches[0].decode("utf-8"))
    check("start_time format %r" % matches[0], matched is not None)
    return START_TIME.sub(b'"start_time": "SENTINEL"', raw)


def json_without_start_time(raw):
    document = json.loads(raw.decode("utf-8"))
    del document["metadata"]["start_time"]
    return document


def assert_no_comma_decimals(label, text, tokens):
    for token in tokens:
        check("%s contains comma decimal %r" % (label, token), token not in text)


def check_version_help(envs, root):
    del root
    outputs = {"--version": {}, "--help": {}}
    for name, env in envs.items():
        for option in ("--version", "--help"):
            result = run(env, [option])
            assert_equal("%s %s exit" % (option, name), result.returncode, 0)
            assert_equal("%s %s stderr" % (option, name), result.stderr, b"")
            outputs[option][name] = result.stdout
    version = outputs["--version"]["c"]
    help_text = outputs["--help"]["c"]
    assert_equal("--version text", version, b"hyperfart 0.1.0\n")
    check(
        "--help starts with the usage heading",
        help_text.startswith(
            b"A command-line benchmarking tool.\n\n"
            b"Usage: hyperfart [OPTIONS] <command>...\n"
        ),
    )
    check("--help contains --version option", b"  -V, --version" in help_text)
    for name in envs:
        assert_equal(
            "--version bytes under %s" % name, outputs["--version"][name], version
        )
        assert_equal(
            "--help bytes under %s" % name, outputs["--help"][name], help_text
        )
    print("ok: version and help across %d environments" % len(envs))


def debug_export_paths(root):
    return {
        "json": root / "report.json",
        "csv": root / "report.csv",
        "markdown": root / "report.md",
        "asciidoc": root / "report.adoc",
        "orgmode": root / "report.org",
    }


def run_debug_exports(env, paths):
    args = [
        "--debug-mode",
        "--warmup",
        "1",
        "--runs",
        "2",
        "--style",
        "full",
        "--export-json",
        str(paths["json"]),
        "--export-csv",
        str(paths["csv"]),
        "--export-markdown",
        str(paths["markdown"]),
        "--export-asciidoc",
        str(paths["asciidoc"]),
        "--export-orgmode",
        str(paths["orgmode"]),
        "sleep 0.123",
    ]
    result = run(env, args)
    assert_equal("debug report exit", result.returncode, 0)
    assert_equal("debug report stderr", result.stderr, b"")
    exports = {name: path.read_bytes() for name, path in paths.items()}
    return result.stdout, exports


def check_debug_report(envs, root):
    paths = debug_export_paths(root)
    base_stdout, base_exports = run_debug_exports(envs["c"], paths)
    base_json = normalized_json(base_exports["json"])
    base_object = json_without_start_time(base_exports["json"])
    check("stdout contains 123.0 ms", b"123.0 ms" in base_stdout)
    values = [
        measurement["time_wall_clock"]["value"]
        for result in base_object["results"]
        for measurement in result["measurements"]
    ]
    check("JSON contains measurement value 0.123", 0.123 in values)
    tokens = ("sleep 0,123", "0,123")
    for name in ("csv", "markdown", "asciidoc", "orgmode"):
        export_tokens = tokens + (("123,0",) if name != "csv" else ())
        assert_no_comma_decimals(
            "debug export %s" % name,
            base_exports[name].decode("utf-8"),
            export_tokens,
        )

    for name, env in envs.items():
        if name == "c":
            stdout, exports = base_stdout, base_exports
        else:
            stdout, exports = run_debug_exports(env, paths)
        assert_equal("debug stdout under %s" % name, stdout, base_stdout)
        for export_name in ("csv", "markdown", "asciidoc", "orgmode"):
            assert_equal(
                "debug %s under %s" % (export_name, name),
                exports[export_name],
                base_exports[export_name],
            )
        assert_equal(
            "debug normalized json under %s" % name,
            normalized_json(exports["json"]),
            base_json,
        )
        assert_equal(
            "debug json object under %s" % name,
            json_without_start_time(exports["json"]),
            base_object,
        )
    print("ok: debug report and five exports across %d environments" % len(envs))


def scan_export_paths(root):
    return {
        "json": root / "scan.json",
        "csv": root / "scan.csv",
        "markdown": root / "scan.md",
        "asciidoc": root / "scan.adoc",
        "orgmode": root / "scan.org",
    }


def run_parameter_scan(env, paths):
    args = [
        "--debug-mode",
        "--warmup",
        "0",
        "--runs",
        "1",
        "--parameter-scan",
        "d",
        "0.1",
        "0.3",
        "--parameter-step-size",
        "0.1",
        "--export-json",
        str(paths["json"]),
        "--export-csv",
        str(paths["csv"]),
        "--export-markdown",
        str(paths["markdown"]),
        "--export-asciidoc",
        str(paths["asciidoc"]),
        "--export-orgmode",
        str(paths["orgmode"]),
        "sleep {d}",
    ]
    result = run(env, args)
    assert_equal("parameter scan exit", result.returncode, 0)
    assert_equal("parameter scan stderr", result.stderr, b"")
    exports = {name: path.read_bytes() for name, path in paths.items()}
    return result.stdout, exports


def check_parameter_scan(envs, root):
    paths = scan_export_paths(root)
    base_stdout, base_exports = run_parameter_scan(envs["c"], paths)
    base_object = json_without_start_time(base_exports["json"])
    commands = [result["command"] for result in base_object["results"]]
    assert_equal(
        "parameter scan commands", commands, ["sleep 0.1", "sleep 0.2", "sleep 0.3"]
    )
    values = [
        result["parameters"]["d"]["value"] for result in base_object["results"]
    ]
    assert_equal("parameter scan values", values, ["0.1", "0.2", "0.3"])
    tokens = (
        "sleep 0,1",
        "sleep 0,2",
        "sleep 0,3",
        "0,1",
        "0,2",
        "0,3",
    )
    for label, content in [("stdout", base_stdout.decode("utf-8"))] + [
        (name, base_exports[name].decode("utf-8"))
        for name in ("json", "csv", "markdown", "asciidoc", "orgmode")
    ]:
        assert_no_comma_decimals("parameter scan %s" % label, content, tokens)

    for name, env in envs.items():
        if name == "c":
            stdout, exports = base_stdout, base_exports
        else:
            stdout, exports = run_parameter_scan(env, paths)
        assert_equal("parameter scan stdout under %s" % name, stdout, base_stdout)
        for export_name in ("csv", "markdown", "asciidoc", "orgmode"):
            assert_equal(
                "parameter scan %s under %s" % (export_name, name),
                exports[export_name],
                base_exports[export_name],
            )
        assert_equal(
            "parameter scan json under %s" % name,
            json_without_start_time(exports["json"]),
            base_object,
        )
    print("ok: parameter scan and substitutions across %d environments" % len(envs))


def check_numeric_diagnostics(envs, root):
    missing_export = root / "missing-dir" / "out.json"
    missing_input = root / "missing-input.json"
    cases = [
        (
            "min-benchmarking-time-comma",
            ["--min-benchmarking-time", "0,5", "-r", "1", "true"],
            ("invalid float literal",),
        ),
        (
            "debug-sleep-comma",
            ["--debug-mode", "-r", "1", "sleep 0,123"],
            ("invalid float literal",),
        ),
        (
            "parameter-scan-comma",
            [
                "--parameter-scan",
                "d",
                "0,1",
                "0,3",
                "--debug-mode",
                "-r",
                "1",
                "sleep {d}",
            ],
            ("Invalid decimal",),
        ),
        (
            "missing-export-directory",
            [
                "--debug-mode",
                "-r",
                "1",
                "--export-json",
                str(missing_export),
                "sleep 0.123",
            ],
            ("Could not create export file", "os error 2"),
        ),
        (
            "missing-input-file",
            ["--input", str(missing_input), "-r", "1", "/bin/true"],
            ("does not exist",),
        ),
    ]
    for case_name, args, expected in cases:
        baseline = {}
        for name, env in envs.items():
            result = run(env, args)
            assert_equal(
                "%s %s exit" % (case_name, name), result.returncode, 1
            )
            assert_equal(
                "%s %s stdout" % (case_name, name), result.stdout, b""
            )
            stderr = result.stderr.decode("utf-8")
            for token in expected:
                check(
                    "%s %s stderr contains %r: %r"
                    % (case_name, name, token, stderr),
                    token in stderr,
                )
            if name == "c":
                baseline["stdout"] = result.stdout
                baseline["stderr"] = result.stderr
            else:
                assert_equal(
                    "%s stderr under %s" % (case_name, name),
                    result.stderr,
                    baseline["stderr"],
                )
                assert_equal(
                    "%s stdout under %s" % (case_name, name),
                    result.stdout,
                    baseline["stdout"],
                )
    print(
        "ok: numeric parsing and diagnostics across %d environments (%d cases)"
        % (len(envs), len(cases))
    )


def parse_child_env(stdout):
    values = {}
    for line in stdout.decode("utf-8").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            if key in ("LC_ALL", "LANG", "LC_NUMERIC", "TZ"):
                values[key] = value
    return values


def check_child_environment(envs, root):
    script = root / "show_env.sh"
    script.write_text(
        r'''#!/bin/sh
for name in LC_ALL LANG LC_NUMERIC TZ; do
  eval "present=\${$name+x}"
  if [ -n "$present" ]; then
    eval "value=\$$name"
    printf '%s=%s\n' "$name" "$value"
  else
    printf '%s=<unset>\n' "$name"
  fi
done
''',
        encoding="utf-8",
    )
    script.chmod(0o755)
    names = (
        "c",
        "lc_all_de",
        "lc_all_fr",
        "lang_de",
        "lc_numeric_de",
        "lc_all_c_numeric_de",
        "c_utf8",
    )
    for name in names:
        env = envs[name]
        result = run(
            env,
            ["--shell=none", "--show-output", "-r", "1", str(script)],
        )
        assert_equal("child env %s exit" % name, result.returncode, 0)
        expected = {
            key: env.get(key, "<unset>")
            for key in ("LC_ALL", "LANG", "LC_NUMERIC", "TZ")
        }
        assert_equal(
            "child env %s values" % name, parse_child_env(result.stdout), expected
        )
        check(
            "child env %s report" % name,
            b"Benchmark 1" in result.stdout,
        )
    shell_env = envs["lc_all_de"]
    result = run(
        shell_env,
        ["-S", "--show-output", "-r", "1", str(script)],
    )
    assert_equal("shell-mode child exit", result.returncode, 0)
    expected = {
        key: shell_env.get(key, "<unset>")
        for key in ("LC_ALL", "LANG", "LC_NUMERIC", "TZ")
    }
    assert_equal(
        "shell-mode child values", parse_child_env(result.stdout), expected
    )
    check("shell-mode child report", b"Benchmark 1" in result.stdout)
    print(
        "ok: child locale pass-through across %d environments (8 runs)"
        % len(names)
    )


def check_plot_locale_independence(envs, root):
    scan_path = root / "scan.json"
    generated = run(
        envs["c"],
        [
            "--debug-mode",
            "--warmup",
            "0",
            "--runs",
            "1",
            "--parameter-scan",
            "d",
            "0.1",
            "0.3",
            "--parameter-step-size",
            "0.1",
            "--export-json",
            str(scan_path),
            "sleep {d}",
        ],
    )
    assert_equal("plot fixture generation exit", generated.returncode, 0)
    assert_equal("plot fixture generation stderr", generated.stderr, b"")
    names = (
        "c",
        "minimal_no_path",
        "lc_all_de",
        "lc_all_fr",
        "lang_de",
        "lc_numeric_de",
    )
    for mode, options in (("summary", []), ("parametrized", ["--parametrized"])):
        outputs = {}
        for name in names:
            result = run(
                envs[name],
                options + [str(scan_path)],
                binary=HYPERFART_PLOT,
            )
            assert_equal("plot %s %s exit" % (mode, name), result.returncode, 0)
            assert_equal("plot %s %s stderr" % (mode, name), result.stderr, b"")
            outputs[name] = result.stdout
        baseline = outputs["c"]
        if mode == "summary":
            check(
                "plot summary contains Command table row 1: sleep 0.1",
                b"1: sleep 0.1" in baseline and b"Command" in baseline and b"Field" in baseline and b"Value" in baseline,
            )
        check(
            "plot %s has no comma-decimal output" % mode,
            COMMA_DECIMAL.search(baseline.decode("utf-8")) is None,
        )
        for name in names:
            assert_equal(
                "plot %s bytes under %s" % (mode, name),
                outputs[name],
                baseline,
            )
    print(
        "ok: hyperfart-plot summary and parametrized across %d environments"
        % len(names)
    )


def main():
    try:
        with tempfile.TemporaryDirectory(prefix="hyperfart-locale-") as temp:
            root = Path(temp)
            home = root / "home"
            home.mkdir()
            envs = env_matrix(str(home))
            groups = ("version", "report", "scan", "diagnostics", "child", "plot")
            roots = {}
            for group in groups:
                directory = root / group
                directory.mkdir()
                roots[group] = directory
            check_version_help(envs, roots["version"])
            check_debug_report(envs, roots["report"])
            check_parameter_scan(envs, roots["scan"])
            check_numeric_diagnostics(envs, roots["diagnostics"])
            check_child_environment(envs, roots["child"])
            check_plot_locale_independence(envs, roots["plot"])
    except AssertionError as error:
        print("FAIL: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
