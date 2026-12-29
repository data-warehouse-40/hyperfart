#!/usr/bin/env python3
"""End-to-end shell-syntax edge cases for the hyperfart guard and shell modes."""

from pathlib import Path
import subprocess
import sys
import tempfile


TIMEOUT_SECONDS = 30


def guard_error(command, operator):
    return (
        f"Error: Command '{command}' contains unquoted shell syntax "
        f"('{operator}').\n"
        "Explicitly choose how to execute it:\n"
        "  -S / --shell=default  Interpret shell syntax.\n"
        "  -N / --shell=none     Run directly, passing "
        f"'{operator}' as a literal argument.\n"
    ).encode()


def child_lines(stdout):
    prefix = stdout.split(b"Benchmark 1:", 1)[0]
    return prefix.decode().splitlines()


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    if len(sys.argv) != 2:
        print("usage: test_shell_syntax_edge.py <hyperfart-binary>",
              file=sys.stderr)
        return 2

    binary = Path(sys.argv[1]).resolve()
    failures = 0

    with tempfile.TemporaryDirectory() as temp_dir:
        workdir = Path(temp_dir)

        def run(args):
            return subprocess.run(
                [str(binary), *args],
                cwd=workdir,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=TIMEOUT_SECONDS,
                check=False,
            )

        def check_guard_rejection():
            cases = [
                ("echo $(echo a && echo b)", "&&"),
                ("echo $(echo a || echo b)", "||"),
                ("echo $(echo a | cat)", "|"),
                ("echo $(echo a > out)", ">"),
                ("echo $(echo $(echo a && echo b))", "&&"),
                ("echo `echo a && echo b`", "&&"),
                ("echo `true || false`", "||"),
                ("(echo a && echo b)", "&&"),
                ("{ echo a && echo b; }", "&&"),
                ("cat <<EOF\nhello && echo bad\nEOF", "&&"),
                ("cat <<EOF\nhello | grep h\nEOF", "|"),
                ('echo "$(echo "a && b")"', "&&"),
            ]
            for command, operator in cases:
                result = run(["--show-output", "-r", "1", "-w", "0", "--",
                              command])
                check(result.returncode == 1,
                      f"guard exit for {command!r}: {result.returncode}")
                check(result.stdout == b"",
                      f"guard stdout for {command!r}: {result.stdout!r}")
                check(result.stderr == guard_error(command, operator),
                      f"guard stderr for {command!r}: {result.stderr!r}")
            check(not (workdir / "out").exists(),
                  "guard rejection created redirect target out")

        def check_direct_literal():
            cases = [
                ("echo $(printf hi)", ["$(printf hi)"]),
                ("echo `printf hi`", ["`printf hi`"]),
                ("echo $((1+2))", ["$((1+2))"]),
                ("echo $(echo a; echo b)", ["$(echo a; echo b)"]),
                ('echo $(echo "a && b")', ["$(echo a && b)"]),
                ('echo `echo "a && b"`', ["`echo a && b`"]),
            ]
            for command, expected in cases:
                result = run(["--show-output", "-r", "1", "-w", "0", "--",
                              command])
                check(result.returncode == 0,
                      f"direct exit for {command!r}: {result.returncode}")
                check(child_lines(result.stdout) == expected,
                      f"direct stdout for {command!r}: "
                      f"{result.stdout!r}")

            command = "cat <<'EOF'\nhello\nEOF"
            result = run(["--show-output", "-r", "1", "-w", "0", "--",
                          command])
            check(result.returncode == 1,
                  f"direct heredoc exit: {result.returncode}")
            check(result.stderr != b"", "direct heredoc stderr empty")
            check(b"Benchmark" not in result.stdout,
                  "direct heredoc printed a Benchmark report")
            marker = b"Error: Command 'cat <<'EOF'\nhello\nEOF'"
            index = result.stderr.find(marker)
            check(index > 0,
                  f"direct heredoc diagnostic: {result.stderr!r}")
            check(result.stderr[:index].strip() != b"",
                  "direct heredoc child stderr empty")
            exit_marker = b"terminated with non-zero exit code "
            exit_index = result.stderr.find(exit_marker)
            check(exit_index >= 0,
                  f"direct heredoc exit code text: {result.stderr!r}")
            exit_start = exit_index + len(exit_marker)
            exit_end = result.stderr.find(
                b" in the first benchmark run.",
                exit_start,
            )
            check(exit_end > exit_start,
                  f"direct heredoc exit code suffix: {result.stderr!r}")
            exit_value = result.stderr[exit_start:exit_end]
            check(exit_value.isdigit(),
                  f"direct heredoc exit code value: {result.stderr!r}")

        def check_none_bypass():
            cases = [
                (["-N"], "echo $(echo a && echo b)",
                 ["$(echo a && echo b)"]),
                (["-N"], "echo `echo a && echo b`",
                 ["`echo a && echo b`"]),
                (["--shell=none"], "echo $(printf hi)", ["$(printf hi)"]),
                (["--shell=none"], "echo `printf hi`", ["`printf hi`"]),
            ]
            for flags, command, expected in cases:
                result = run(flags + ["--show-output", "-r", "1", "-w", "0",
                                      "--", command])
                check(result.returncode == 0,
                      f"none exit for {command!r}: {result.returncode}")
                check(child_lines(result.stdout) == expected,
                      f"none stdout for {command!r}: {result.stdout!r}")

        def check_shell_execution():
            cases = [
                ("echo `printf hi`", ["hi"]),
                ("echo $(printf hi)", ["hi"]),
                ("echo $((1+2))", ["3"]),
                ("cat <<EOF\nheredoc-line\nEOF", ["heredoc-line"]),
                ("cat <<EOF\nhello && echo bad\nEOF",
                 ["hello && echo bad"]),
                ("cat <<'EOF'\nquoted && $(literal)\nEOF",
                 ["quoted && $(literal)"]),
                ("(echo left; echo right)", ["left", "right"]),
                ("{ echo a && echo b; }", ["a", "b"]),
                ('echo "$(printf \'%s\' "$(printf nested)")"', ["nested"]),
                ("echo \"$(printf '%s' 'a && b')\"", ["a && b"]),
                ("echo 'a\n&&\nb'", ["a", "&&", "b"]),
            ]
            for command, expected in cases:
                result = run(["-S", "--show-output", "-r", "1", "-w", "0",
                              "--", command])
                check(result.returncode == 0,
                      f"shell exit for {command!r}: {result.returncode}")
                check(child_lines(result.stdout) == expected,
                      f"shell stdout for {command!r}: {result.stdout!r}")

        def check_shell_default_alias():
            command = "echo $(printf alias)"
            result = run(["--shell=default", "--show-output", "-r", "1",
                          "-w", "0", "--", command])
            check(result.returncode == 0,
                  f"alias exit: {result.returncode}")
            check(child_lines(result.stdout) == ["alias"],
                  f"alias stdout: {result.stdout!r}")

        groups = [
            ("guard rejection", 12, check_guard_rejection),
            ("direct-mode literal and no-guard cases", 7,
             check_direct_literal),
            ("-N and --shell=none bypass", 4, check_none_bypass),
            ("-S shell execution", 11, check_shell_execution),
            ("--shell=default alias", 1, check_shell_default_alias),
        ]

        for name, count, check_group in groups:
            try:
                check_group()
            except AssertionError as error:
                print(f"FAIL: {name}: {error}", file=sys.stderr)
                failures += 1
            else:
                label = "case" if count == 1 else "cases"
                print(f"ok: {name} ({count} {label})")

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
