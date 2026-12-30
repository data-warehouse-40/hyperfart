# hyperfart increment 8 shell-syntax guard and CSV shell validation

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

This increment adds hyperfine 2.0.0's direct-mode shell-syntax guard, records
explicit shell selection in the CLI options, folds the shell-validation capture
from scoreboard 4 into the repository, and re-runs the shell validation with
hyperfine CSV exports. Recorded on 2026-12-16. Final binary: `bin/hyperfart`,
size 201768 bytes, sha256
`513865c27d6ec83a2b0a9d9378c6d91f63fc6868a9cca0e2e172b29b9bfc3756`. Final
`FFLAGS` is `-std=f2023 -Wall -Wextra`. The build remains gfortran-only with no
C source file.

Raw evidence:

- CSV shell validation rerun: `bench/raw-shell-validation-2.txt` (189 lines,
  sha256 `62ce451f99e0117e952a6eeebdc295ad6a6724cb55627a61d02539520e43b125`)
- preserved scoreboard 4 attempt 1: `bench/raw-scoreboard-4-attempt1.txt`
  (sha256 `0a3460290f052449d5602258a69240a7ff275186aa444b4a28197b25451fcbad`)
- prior shell validation capture `bench/raw-shell-validation.txt` and all
  earlier raw captures are unchanged

The timing path did not change in this increment. Scoreboard 4 timing claims
(overhead, startup, and known-duration means) belong to binary `bd37e24c...`
(185008 bytes). No new full scoreboard session was run. The new binary differs
by the guard module, the CLI `shell_explicit` field, the guard call before the
start epoch, and the corresponding tests.

## Environment and provenance

CSV shell validation session environment block from trial 1:

```
utc_timestamp: 2026-12-16T21:51:50Z
uname_srmo: Linux 7.3.8-378.current x86_64 GNU/Linux
cpu_model: AMD Ryzen 9 9950X3D 16-Core Processor
nproc: 32
gfortran_version: GNU Fortran (Solus) 15.2.1 20260604
hyperfine_version: hyperfine 2.0.0
hyperfart_version: hyperfart 0.1.0
uptime_before:  22:51:50 up 2 days,  5:25,  1 user,  load average: 2,40, 3,67, 3,06
hyperfart_binary: ./bin/hyperfart
hyperfart_sha256: 513865c27d6ec83a2b0a9d9378c6d91f63fc6868a9cca0e2e172b29b9bfc3756
hyperfart_size_bytes: 201768
hyperfine_binary: /usr/bin/hyperfine
hyperfine_sha256: 196976251aba6ab6b82fbc25f58b53f7bb21c9802af0d31151f2ca2abc25373d
hyperfine_size_bytes: 1440664
```

Session end:

```
utc_timestamp_end: 2026-12-16T21:52:16Z
uptime_after:  22:52:16 up 2 days,  5:26,  1 user,  load average: 1,66, 3,37, 2,98
```

The validation session ran from 21:51:50Z to 21:52:16Z. One-minute load
averages were 2.40, 2.10, 2.10, 1.78, 1.78, and 1.66; the value never rose
during the session and fell by 0.74 from start to end. Five-minute load was
3.37 to 3.67. Maximum trial-mean variation was 6.5% for the `/bin/sh -c true`
reference; all four sleep blocks were at or below 0.12%. The session was not
disrupted and was not rerun.

`make clean`, `make build`, and `make test` on the final tree exited 0 with 0
warnings, 407 `ok:` lines, and 0 failures. The new scanner test contributes 67
checks and the CLI integration suite now has 63 checks. The final rebuild
reproduced the same binary hash and size recorded in the validation raw file.

## Rule amendment

For future scoreboard documents, replace the overlap rule as follows:

> A difference is declared only when the trial ranges do not overlap, the
> median difference exceeds both spreads, and the margin by which the median
> difference exceeds each spread is at least the resolution of the reported
> values used. The resolution is 1 µs for hyperfart 6-decimal report means;
> hyperfine CSV values are treated at their stored precision.

Applied to scoreboard 4 sleep 0.05: the hyperfine minus hyperfart median
difference was 75.959 µs and exceeded the hyperfine spread 75.955 µs by
0.004 µs. The margin 0.004 µs is below the 1 µs hyperfart resolution, so that
comparison is inconclusive and no difference is declared. This does not edit
the measured numbers in `bench/scoreboard-4.md`. The scoreboard 4 shell
validation section now carries an increment 8 correction note pointing here,
and its attempt-1 capture path points to `bench/raw-scoreboard-4-attempt1.txt`.

Resolution amendment (increment 9): the resolution term is the maximum of 1 µs
and the storage precision for all comparisons, because stored decimal precision
is not instrument resolution. See `bench/scoreboard-6.md`. The measured numbers
in this document are unchanged.

## Direct-mode shell-syntax guard

`src/shell_syntax.f90` implements two pure scanner functions attributed to
hyperfine 2.0.0 (`src/shell_syntax.rs`, `src/main.rs`, commit
`c5161524980522320c7d3425e714cc0965a869a5`):

- `starts_with_assignment(command)` tokenizes the first token and returns true
  when it starts with an ASCII letter or underscore, continues with ASCII
  alphanumerics or underscores, and reaches `=`. Quotes and escapes remain in
  the token, so `'A=1'` and `"A"=1` do not match while `A=$HOME` and
  `_A2='hello world'` do.
- `first_unquoted_operator(command)` scans tokens in command order and returns
  the first token that equals one of `&&`, `||`, `|`, `;`, `>`, `>>`, `<` after
  removing backslash-newline pairs. Tokens split on unquoted spaces, tabs, and
  newlines; single and double quotes group text; backslash escapes the next
  character outside single quotes; `#` at token start skips through the end of
  the line. Attached, quoted, and escaped operators do not match.

The guard runs in `src/main.f90` only when `.not. opts%shell_mode .and. .not.
opts%shell_explicit`, after help and version handling and before the start epoch,
calibration, or any benchmark. It reports the first offending command in input
order and exits 2. No benchmark run, calibration, export file, or report
occurs on guard failure. Explicit `-N` or `--shell=none` sets `shell_explicit`
and bypasses the guard, passing the command text literally. Shell modes
execute shell syntax normally. `--help` and `--version` exit before the guard.

Diagnostic formats (`hyperfart: ` prefix on the first line):

```
hyperfart: command 'rm -rf cache/ && ./my_command' contains unquoted shell syntax ('&&')
Explicitly choose how to execute it:
  -S / --shell=default  Interpret shell syntax.
  -N / --shell=none     Run directly, passing '&&' as a literal argument.
```

```
hyperfart: cannot run 'A=1 echo hi' directly because it starts with a variable assignment
Use -S / --shell=default to run it in a shell.
```

hyperfine reports these guard failures with exit 1; hyperfart uses exit 2 for
usage errors. hyperfine's assignment message also suggests `--env`, which
hyperfart does not implement; the hyperfart message omits it.

Tests: `test/test_shell_syntax.f90` covers all reference assignment,
operator, ignored, malformed, and comment/continuation vectors with 67 passing
checks. `test/test_cli.f90` checks the `shell_explicit` default and set values
for `-S`, `-N`, `--shell bash`, `--shell=default`, `--shell=none`,
`--shell=bash`. `test/cli_tests.sh` adds 10 passing integration checks for the
operator diagnostic, assignment diagnostic, `-N` and `--shell=none` literal
pass-through, `-S` interpretation, quoted, escaped, and attached operators, no
export file on guard failure, and `--help` bypassing the guard. None of the
earlier checks needed changes.

## Shell validation CSV rerun

`bench/shell-validation.sh` now creates a temporary directory with the same
cleanup trap as `bench/control-sleep.sh`, adds `--export-csv` to all three
hyperfine blocks, and prints the CSV after each hyperfine table. The five
blocks, order, 20 runs, and 2 warmup are unchanged. The table below gives the
full-precision hyperfine CSV means and the 6-decimal hyperfart means. Values are
reported means in seconds.

| configuration | trial 1 [s] | trial 2 [s] | trial 3 [s] | median [s] | spread [s] | range [s] |
|---|---:|---:|---:|---:|---:|---|
| hyperfart direct | 0.100605 | 0.100517 | 0.100494 | 0.100517 | 0.000111 | 0.100494-0.100605 |
| hyperfart `-S` | 0.100690 | 0.100637 | 0.100618 | 0.100637 | 0.000072 | 0.100618-0.100690 |
| hyperfine direct | 0.1005456219 | 0.1005891718 | 0.1006346622 | 0.1005891718 | 0.0000890403 | 0.1005456219-0.1006346622 |
| hyperfine `-S` | 0.10066774211 | 0.10067262204 | 0.10067073358 | 0.10067073358 | 0.00000487993 | 0.10066774211-0.10067262204 |
| hyperfine `/bin/sh -c true` | 0.0005468534 | 0.0005716188 | 0.0005359109 | 0.0005468534 | 0.0000357079 | 0.0005359109-0.0005716188 |

Measured trial means and full-precision spreads are from the raw file. The
table below applies the amended rule. Margin is the smaller of the two values
`|median difference| - spread A` and `|median difference| - spread B`.
Resolution is 1 µs when a hyperfart 6-decimal mean is involved and hyperfine
CSV stored precision otherwise.

| comparison | median A [s] | median B [s] | difference | ranges overlap | spreads [s] | margin | resolution | result |
|---|---:|---:|---:|---|---|---:|---:|---|
| hyperfart `-S` (A) vs hyperfart direct (B) | 0.100637 | 0.100517 | +120.000 µs | no | 0.000072 / 0.000111 | 9.000 µs | 1 µs | declared positive difference (A higher) |
| hyperfine `-S` (A) vs hyperfine direct (B) | 0.10067073358 | 0.1005891718 | +81.56178 µs | no | 0.00000487993 / 0.0000890403 | -7.47852 µs | 0.1 ns | not declared (difference does not exceed direct spread) |
| hyperfart `-S` (A) vs hyperfine `-S` (B) | 0.100637 | 0.10067073358 | -33.73358 µs | yes | 0.000072 / 0.00000487993 | -38.26642 µs | 1 µs | no measurable difference |
| hyperfart direct (A) vs hyperfine direct (B) | 0.100517 | 0.1005891718 | -72.1718 µs | yes | 0.000111 / 0.0000890403 | -38.8282 µs | 1 µs | no measurable difference |
| hyperfart residual (A) vs spawn reference (B) | 0.000120 | 0.0005468534 | -426.8534 µs | no | 0.000039 / 0.0000357079 | 387.8534 µs | 1 µs | declared residual lower than spawn reference |
| hyperfine residual (A) vs spawn reference (B) | 0.00008345024 | 0.0005468534 | -463.40316 µs | no | 0.00008604883 / 0.0000357079 | 377.35433 µs | 0.1 ns | declared residual lower than spawn reference |

Per-trial residuals (shell mode minus direct mode): hyperfart +85, +120, +124
µs (median +120 µs, range 85 to 124 µs); hyperfine +122.12021, +83.45024,
+36.07138 µs (median +83.45024 µs, range 36.07138 to 122.12021 µs). The
hyperfart residual median is 0.219 times the same-session spawn reference
median 546.8534 µs; the largest hyperfart residual 124 µs is 411.9109 µs below
the smallest spawn trial 535.9109 µs. The hyperfine residual median is 0.1526
times the spawn reference median; its largest residual 122.12021 µs is
413.79069 µs below the smallest spawn trial. Both calibrated shell modes are
sleep-duration means near 0.1006 s, far above the spawn reference scale; their
comparison with the spawn reference clears the rule by about 0.100 s, which is
a scale difference between different commands and not a correction test.

Re-evaluation of each scoreboard 4 shell-validation row with full precision:

| scoreboard 4 row | scoreboard 4 result (displayed 0.1 ms hyperfine) | CSV rerun result | changed? |
|---|---|---|---|
| hyperfart `-S` vs hyperfart direct | positive difference, +122 µs, margin 13 µs above `-S` spread; declared | positive difference, +120 µs, margin 9 µs; declared | no, value differs by session |
| hyperfart `-S` vs hyperfine `-S` | overlap, +99 µs; no measurable difference | overlap, -33.73358 µs; no measurable difference | no |
| hyperfart direct vs hyperfine direct | non-overlap, -123 µs, spreads 22/100 µs; declared measurable lower hyperfart direct | overlap, -72.1718 µs, spreads 111/89.0403 µs; not declared | yes, now no measurable difference with CSV precision |
| hyperfine `-S` vs hyperfine direct | overlap, -100 µs; no measurable difference | non-overlap, +81.56178 µs, margin -7.47852 µs against 89.0403 µs direct spread; not declared | no, still no measurable difference |
| residual vs spawn reference | hyperfart residual +122 µs median, 0.199 times 614.6 µs spawn median; max 140 µs below spawn minimum 596.6 µs | hyperfart residual +120 µs median, 0.219 times 546.8534 µs spawn median; hyperfine residual +83.45024 µs median, 0.1526 times spawn median; both residuals below spawn range | conclusion persists, ratios and reference differ by session |

Measured and derived conclusions:

- The guard matches the reference vectors and behavior: default direct mode
  rejects leading assignments and standalone unquoted operators with exit 2,
  explicit `-N` and `--shell=none` bypass the guard, and shell modes execute
  shell syntax. Falsifier: any reference vector mismatch or any existing test
  command rejected in default direct mode; all checks pass and no earlier test
  changed.
- With full-precision CSV means, the hyperfart `-S` versus direct difference
  remains declared at +120 µs (margin 9 µs at 1 µs resolution); hyperfine `-S`
  versus direct is not declared because the difference 81.56178 µs is smaller
  than the direct spread 89.0403 µs; hyperfart `-S` versus hyperfine `-S`
  overlaps and is not declared; hyperfart direct versus hyperfine direct now
  overlaps and is not declared. Falsifier: overlapping ranges or a margin
  below resolution would remove a declaration; the table reports each margin.
- The residual of shell mode over direct mode is 120 µs for hyperfart and
  83.45024 µs for hyperfine, both well below the same-session 546.8534 µs
  shell spawn reference median. Calibration subtracts the mean empty-command
  shell spawn time by construction (`src/main.f90`; hyperfine 2.0.0 commit
  `c5161524980522320c7d3425e714cc0965a869a5`,
  `src/benchmark/executor.rs`). Falsifier for effective correction: a residual
  exceeding the spawn reference by more than trial spreads; neither residual
  does. The external reference uses hyperfine's timer and `/bin/sh -c true`,
  not hyperfart's internal 50-run `-c ""` mean.
- Hypothesis: the positive residual reflects shell startup for `-c "sleep 0.1"`
  differing from the calibrated `-c ""` mean, through forking or execing
  `sleep` and session variance. Test that would settle it: measure `sh -c ""`
  and `sh -c "sleep 0"` with the same timer and compare with raw minus direct;
  if the residual stays when those startup costs match, the hypothesis is
  refuted.
- Rule amendment application: scoreboard 4 sleep 0.05 margin 0.004 µs is below
  the 1 µs hyperfart resolution, so that comparison is inconclusive. Falsifier:
  a margin at least 1 µs with non-overlapping ranges and a median difference
  exceeding both spreads would clear the amended rule; the recorded margin does
  not.

## Limits

- Measurements use one shared machine and kernel (`Linux 7.3.8-378.current
  x86_64`, AMD Ryzen 9 9950X3D, 32 logical CPUs) with warm caches and the fixed
  protocol: 3 trials, 20 runs, 2 warmup for the five validation blocks. Shell
  calibration uses 50 runs of `<shell argv...> -c ""` with `sh` default.
- Load during the validation session was higher than during scoreboard 4:
  one-minute load 2.40 to 1.66 (5-minute 3.37 to 3.67), with background
  desktop processes present. The one-minute value did not rise during the
  session and maximum trial-mean variation was 6.5%, below the 20% disruption
  threshold. Cross-session comparisons include machine-state differences.
- Three trials per configuration give coarse spread estimates; margins near a
  spread or below the 1 µs hyperfart resolution are not declared differences.
  Hyperfine CSV values are stored at finite decimal precision and are treated
  at their stored precision; hyperfart means are reported to 6 decimals (1 µs).
- Hyperfine startup and tool-overhead means in scoreboard 4 remain at their
  displayed precision (0.1 µs startup, 0.1 ms overhead) because scoreboard.sh
  was not changed and no full scoreboard session was rerun in this increment.
- The guard is conservative: it recognizes leading variable assignments and
  the seven listed standalone unquoted operators only. Attached operators,
  other shell syntax, expansions, and quoted or escaped text pass through to
  direct argv parsing. The scanner does not validate balanced quotes; direct
  command parsing still reports its existing tokenizer errors.
- The shell spawn reference uses hyperfine's timer and `/bin/sh -c true`, not
  the internal hyperfart calibration mean; it cannot see the 50-run calibration
  distribution. The `-N` and `--shell=none` bypass and shell-mode execution
  paths are unchanged apart from the CLI explicit-selection field.
- Linux/glibc `dlsym(RTLD_DEFAULT, "environ")` and `__errno_location` remain
  the platform assumptions; the EINTR retry branch was not exercised at
  runtime. No macOS or BSD claim is made.
