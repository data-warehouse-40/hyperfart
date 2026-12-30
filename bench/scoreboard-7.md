# hyperfart increment 10 prepare, parameterized benchmarks, and sleep 0.10 check

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

This increment adds `--prepare` and parameterized benchmarks (`-L`, `-P`, `-D`),
adds parameter fields to JSON, CSV, and Markdown exports, changes the low-run
warning to singular for one run, and runs an alternating sleep 0.10 check
against hyperfine. Recorded on 2026-12-16. Final binary: `bin/hyperfart`, size
339928 bytes, sha256
`dad667879370b05485b47232e47a9c5d9d4068f983c11ad398fe3fc38f0bec62`. Final
`FFLAGS` is `-std=f2023 -Wall -Wextra`. The build remains gfortran-only with no
C source file.

Raw evidence: `bench/raw-sleep010-check.txt` (114 lines, sha256
`20b12e026de5b73e0855ebd02724b2fd466e84d35030ad5a380de3a8a8b59176`). Earlier
raw captures, benchmark scripts, and earlier scoreboard documents are
unchanged.

`make clean`, `make build`, and `make test` on the final tree exited 0 with 0
compiler warnings, 697 `ok:` lines, and 0 failures. Counts: `test_statistics`
80, `test_tokenizer` 22, `test_parameters` 91, `test_shell_syntax` 67,
`test_cli` 267, `test_export` 56, `test_posix` 33, `cli_tests.sh` 81.

Scoreboard 6 timing claims belong to binary `81e8204a...` (206216 bytes). No
full scoreboard session was rerun in this increment. The new binary changes the
timed path only by parameter expansion before runs and by untimed prepare
commands when requested; the recorded-run timer bracket and shell calibration
are unchanged.

## Feature and reference comparison

Parameter, prepare, and export semantics follow hyperfine 2.0.0 (commit
`c5161524980522320c7d3425e714cc0965a869a5`, `src/parameter/*`,
`src/command.rs`, `src/benchmark/mod.rs`, `src/export/*`).

| behavior | hyperfine 2.0.0 reference | hyperfart implementation |
|---|---|---|
| list splitting | comma list; `\,` -> `,`, `\\` -> `\`, other `\x` kept, trailing `\` kept; empty tokens allowed | `split_parameter_list`; same rules; unit vectors for `foo,,bar`, `,`, `\,`, `\\`, `\\\,`, `\n` pass |
| `-L` expansion order | commands input order innermost, parameter lists CLI order, last list outermost | same; two-command two-list reference gives `c0(a,z)`, `c1(a,z)`, `c0(b,z)`, `c1(b,z)`, `c0(a,y)`, `c1(a,y)`, `c0(b,y)`, `c1(b,y)` |
| `-P` expansion | range values ascending, each iterates all commands input order | same; unit and integration tests verify order |
| range modes | integer if MIN, MAX, step (default 1) parse as integers; otherwise decimal requires `-D` | same; integer 0..10 step 3 -> 0,3,6,9 and 1..3 -> 1,2,3 |
| decimal formatting | observed `0.2 0.4 -D 0.1` -> 0.2,0.3,0.4 and `0.30 0.90 -D 0.30` -> 0.30,0.60,0.90 | scaled integer generation at maximum fractional digits; both observed cases pass; last value stays <= max when step does not divide the range |
| substitution | single left-to-right pass, substituted text not rescanned | `substitute_parameters`; reference `echo {foo} {bar}` with `foo={bar} baz`, `bar=quux` gives `echo {bar} baz quux`; repeated, adjacent, and missing-placeholder cases pass |
| unused parameters | suffix ` (name = value, ...)` in definition order for parameters absent from command template | `parameter_unused_suffix`; report `Command:` and Markdown cell use display text; JSON/CSV `command` uses substituted line without suffix |
| JSON parameters | `"parameters": {"name": {"value": "..."}}` between measurements and summary, sorted keys, omitted when empty | same position and shape; sorted ascending; values escaped; omitted when empty; unit and integration key-order checks pass |
| CSV parameters | `parameter_<name>` columns after metric columns, sorted names, omitted when empty | same; values CSV-escaped; unit and integration checks pass |
| prepare execution | before each warmup and each recorded run, untimed; selected shell or `sh` fallback; 1 or N values after expansion; failure aborts | same; 1 value with one warmup and 2 runs writes 3 lines; `sleep 0.1` prepare reports mean below 0.05 s; failure exits 1 with diagnostic, no report/export |
| prepare substitution | placeholders substituted from current benchmark parameters | same; `-L x 1,2 --prepare 'echo {x} >> FILE'` writes 1 then 2 |
| guard | runs on expanded substituted command lines; explicit `-N` bypasses | same; parameter value `a && b` triggers exit 2 in default direct mode and prints literally under `-N` |
| shell mode | raw substituted command text passed to selected shell | same; `-S -L x 1,2 'echo $(({x}+1))'` prints 2 then 3 |
| prepare count | 1 or equal expanded command count; other count is an error | same; two prepares with one expanded command exits 2; one prepare with two commands works |
| low-run warning | tool policy not in hyperfine | `only 1 recorded run` for one run; `only N recorded runs` for other N below 10 |

Direct-mode tokenization errors and whitespace-only expanded commands remain
exit 2. Guard failures remain exit 2 with the existing diagnostic and no
low-run warning. Non-parameter report lines, JSON/CSV key sets, CSV headers,
and Markdown output are unchanged; existing exact schema checks pass. The new
`--prepare` and parameter options accept separate values only; equals forms
such as `--prepare=CMD` are rejected as unknown options.

## Sleep 0.10 alternating check

Protocol: 3 trials, 20 runs, 2 warmup, alternating block order. Odd trials run
hyperfart first then hyperfine; even trials run hyperfine first then hyperfart.
Both tools run `sleep 0.10`; hyperfine exports CSV. Raw file:
`bench/raw-sleep010-check.txt`, session 22:45:22Z to 22:45:35Z. Final binary
`dad66787...`, 339928 bytes.

Environment and load from the raw capture:

```
utc_timestamp: 2026-12-16T22:45:22Z
uname_srmo: Linux 7.3.8-378.current x86_64 GNU/Linux
cpu_model: AMD Ryzen 9 9950X3D 16-Core Processor
nproc: 32
gfortran_version: GNU Fortran (Solus) 15.2.1 20260604
hyperfine_version: hyperfine 2.0.0
hyperfart_version: hyperfart 0.1.0
uptime_before:  23:45:22 up 2 days,  6:19,  1 user,  load average: 6,24, 3,78, 2,51
```

Session end:

```
utc_timestamp_end: 2026-12-16T22:45:35Z
uptime_after:  23:45:35 up 2 days,  6:19,  1 user,  load average: 5,67, 3,74, 2,51
```

One-minute load readings were 6.24, 5.90, 5.90, 5.67, 5.67, and 5.67; the
value did not rise and fell by 0.57 from start to end. Five-minute load was
3.74 to 3.78; fifteen-minute load was 2.51. Absolute load was high, but the
disruption rule uses load rise above 1 and trial-mean variation above 20%;
neither occurred. Maximum trial-mean variation was 0.051% (hyperfart); the
session was not disrupted and was not rerun. Hyperfine printed no first-run
warning. Hyperfart reported `Outliers: 3` in trial 2 and `Outliers: 1` in
trial 3; all other hyperfart blocks had 0 outliers.

Reported means in seconds:

| tool | trial | position | mean [s] | stddev [s] | min [s] | max [s] |
|---|---:|---|---:|---:|---:|---:|
| hyperfart | 1 | A (first) | 0.100481 | 0.000023 | 0.100437 | 0.100541 |
| hyperfine | 1 | B (second) | 0.10054534395 | 0.00006546914 | 0.100433972 | 0.100740961 |
| hyperfine | 2 | A (first) | 0.10054192900 | 0.00005566040 | 0.100414612 | 0.100648732 |
| hyperfart | 2 | B (second) | 0.100532 | 0.000102 | 0.100386 | 0.100736 |
| hyperfart | 3 | A (first) | 0.100508 | 0.000073 | 0.100420 | 0.100773 |
| hyperfine | 3 | B (second) | 0.10053041400 | 0.00004019030 | 0.100422832 | 0.100590121 |

Summary and amended-rule check:

| tool | trial means [s] | median [s] | spread [s] | range [s] |
|---|---|---:|---:|---|
| hyperfart | 0.100481, 0.100532, 0.100508 | 0.100508 | 0.000051 | 0.100481-0.100532 |
| hyperfine | 0.10054534395, 0.10054192900, 0.10053041400 | 0.10054192900 | 0.00001492995 | 0.10053041400-0.10054534395 |

Derived: ranges overlap from 0.10053041400 to 0.100532 s (1.586 µs). The
hyperfine minus hyperfart median difference is +33.929 µs (hyperfine higher,
hyperfart lower). Because the ranges overlap, the amended rule (no range
overlap, median difference exceeding both spreads, margin at least 1 µs) declares
no difference. Falsifier: non-overlapping ranges with a median difference
exceeding both spreads by at least 1 µs would declare a difference.

Comparison with scoreboard 6 (`81e8204a...`, sleep 0.10):

| session | hyperfart median [range] [s] | hyperfine median [range] [s] | difference | overlap | rule result |
|---|---|---|---|---|---|
| scoreboard 6 | 0.100511 [0.100508-0.100522] | 0.10058818715 [0.10056675815-0.10061506685] | +77.187 µs (hyperfine higher) | no | declared hyperfart lower by 77.187 µs (margin 28.878 µs) |
| alternating check | 0.100508 [0.100481-0.100532] | 0.100541929 [0.100530414-0.100545344] | +33.929 µs (hyperfine higher) | yes | no difference declared |

Against scoreboard 6 per tool: hyperfart new range overlaps the scoreboard 6
range, median difference -3 µs, no shift. Hyperfine new range 0.100530414-
0.100545344 does not overlap scoreboard 6's 0.100566758-0.100615067; median
difference is -46.258 µs, which exceeds the new spread 14.930 µs but is
2.051 µs smaller than the scoreboard 6 spread 48.309 µs, so the amended rule
declares no shift against scoreboard 6 for hyperfine either.

Measured and derived conclusion: the 77.187 µs hyperfart-lower difference from
scoreboard 6 does not persist under this alternating session. The median
estimate changes to 33.929 µs in the same direction (hyperfine higher,
hyperfart lower), with overlapping trial ranges; no difference is declared.
Falsifier for the hypothesis that the scoreboard 6 shift was session or trial
variance: a non-overlapping 77 µs-scale difference persisting across the
alternating blocks and different load; the observed overlap and smaller median
difference do not show that persistence.

Hypothesis outcome: the scoreboard 6 hypothesis that the sleep 0.10 shift came
from session load or trial variance is supported by this session and not
refuted, but the check is not a controlled load experiment: absolute load was
much higher (one-minute 5.67-6.24 versus 1.23-1.36 in scoreboard 6), only three
trials were run, and order alternated. A test that would settle the cause:
repeat the alternating protocol under matched load and with more trials; if a
non-overlapping 77 µs difference returns with matched load, the session-load
hypothesis is refuted.

## Limits

- No `--command-name`, `--env`, `--setup`, `--conclude`, or `--cleanup`.
  Prepare and parameter options accept separate values only; equals forms are
  rejected. Parameter scans are capped at 100000 generated values; decimal scans
  use fixed decimal places from MIN, MAX, and step.
- Shared machine and kernel (`Linux 7.3.8-378.current x86_64`, AMD Ryzen 9
  9950X3D, 32 logical CPUs); warm caches; background desktop processes present.
  Sleep check one-minute load was 5.67-6.24, much higher than scoreboard 6; no
  within-session load rise above 1 and maximum trial-mean variation was 0.051%.
- Sleep check uses three trials, 20 runs, 2 warmup, alternating order; trial
  spreads are coarse and the check compares reported means only. Hyperfine
  startup and overhead display precision is unchanged; hyperfine sleep means use
  CSV precision.
- Scoreboard 6 timing claims remain attached to binary `81e8204a...`; no full
  scoreboard session was rerun for `dad66787...`. The new binary adds only
  parameter expansion before runs and untimed prepare execution when requested.
- Non-parameter report lines and export schemas are unchanged; parameter fields
  are additive and omitted when no parameters exist. Prepare output inherits
  stdout/stderr and is not suppressed; no setup/conclude/cleanup shell
  special handling or Windows support is claimed.
