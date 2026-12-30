# hyperfart increment 15 audit fixes

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

Recorded on 2026-12-17. Baseline binary: `bin/hyperfart` sha256
`130a9c411f15ddffae8720b81b781ab639e04ed0f3a1a291a87b2ae1ec7ecb24`, size
424008 bytes, 989 `ok:` checks. Final binary: `bin/hyperfart` sha256
`0fc4e4e02b9e546ae75cd2b1e74d59ae1f1d088d89a586de1071c404e750e28b`, size
397024 bytes. `FFLAGS` remains `-std=f2023 -Wall -Wextra`.

## Scope and method

The increment changes output construction in `src/export.f90` to linear time
through `src/string_builder.f90`, changes `src/posix.f90`
`get_process_environment` to call `strlen` on the `c_ptr` and associate
`c_value` with the exact length, adds regression checks in
`test/test_export.f90` and `test/test_posix.f90`, adds the `--env` and
child-memory notes to `README.md`, repeats the sleep 0.05 comparison, and
records the measurements below. Earlier raw captures, scripts, and documents
are unchanged.

The performance comparison ran the baseline binary (saved outside the tree at
`/tmp/opencode/hyperfart-130a9c41`) and the final binary in one session from
2026-12-17T00:27:45Z to 2026-12-17T00:28:47Z. The one-minute load average was
1.17 at start and 2.14 at end; the five-minute load average was 1.52 to 1.75.
The baseline 20000-run JSON case raised the one-minute load average from 1.37
to 2.08 during its own run. Each case ran once with GNU time 1.10
`/usr/bin/time -v -o TIMEFILE`, with hyperfart stdout redirected to `/dev/null`
and stderr to a separate log. Cases were:

- `--runs 5000 /bin/true` and the same command with
  `--export-json FILE`
- `--runs 20000 /bin/true` and the same command with
  `--export-json FILE`
- `-P n 1 1000 --runs 1 '/bin/true {n}'` without an export and with
  `--export-json FILE`, with `--export-csv FILE`, and with
  `--export-markdown FILE`

The export files are `/tmp/opencode/perf/` artifacts; `--export-json` for the
20000-run case writes 3260658 bytes.

Deterministic byte comparison used a probe in `/tmp/opencode/export_probe.f90`
linked once with the baseline `src/export.f90` and once with the new
`src/export.f90` plus `src/string_builder.f90`. The probe builds three results
with quotes, backslashes, a newline, control byte 0x01, UTF-8 bytes, a comma,
Markdown pipe and backticks, stored exit codes 0/5/signal, sorted parameters,
and one 1000-measurement result. Both builds produced identical files:

| output | bytes | sha256 (baseline and new) |
|---|---:|---|
| JSON | 165244 | `a9b0c16df72b276d5a52afdcf6ba4138fcfa5d25445bbb1262618e6e3bcb83db` |
| CSV | 500 | `481c73ae32d5ae51b9cf2060c0c7200c81779e874ca180ba7a62f04e5c3e9eac` |
| Markdown | 262 | `bc14a9565dfd212f3fef3f3f4f5f0e624c724145df545dec3ec676fb24c85315` |

Falsifier for the byte-identity claim: any differing byte from the probe or a
failing existing fixture check. The probe `cmp` calls returned 0 for all three
formats.

## Performance before and after

Wall, user, and system time are seconds from GNU time 1.10; max RSS is kbytes
reported by `/usr/bin/time -v`; export size is bytes. `none` means no export
file was requested. Differences at the 0.01 s wall resolution are at the
instrument resolution.

| case | binary | wall [s] | user [s] | sys [s] | max RSS [kB] | export [bytes] |
|---|---|---:|---:|---:|---:|---:|
| 5000 runs, no export | baseline | 0.75 | 0.63 | 0.12 | 3844 | none |
| 5000 runs, no export | final | 0.74 | 0.63 | 0.12 | 3640 | none |
| 5000 runs, JSON | baseline | 3.26 | 1.94 | 1.31 | 6344 | 815657 |
| 5000 runs, JSON | final | 0.74 | 0.64 | 0.11 | 3704 | 815657 |
| 20000 runs, no export | baseline | 2.99 | 2.54 | 0.49 | 4156 | none |
| 20000 runs, no export | final | 2.97 | 2.53 | 0.48 | 4676 | none |
| 20000 runs, JSON | baseline | 43.74 | 24.65 | 19.00 | 14796 | 3260658 |
| 20000 runs, JSON | final | 2.99 | 2.56 | 0.46 | 4272 | 3260658 |
| 1000 parameter rows, no export | baseline | 0.23 | 0.19 | 0.04 | 4844 | none |
| 1000 parameter rows, no export | final | 0.23 | 0.19 | 0.04 | 4864 | none |
| 1000 parameter rows, JSON | baseline | 2.27 | 1.23 | 1.03 | 5900 | 628043 |
| 1000 parameter rows, JSON | final | 0.24 | 0.20 | 0.03 | 4248 | 628043 |
| 1000 parameter rows, CSV | baseline | 0.24 | 0.20 | 0.03 | 4248 | 108934 |
| 1000 parameter rows, CSV | final | 0.24 | 0.20 | 0.04 | 4408 | 108934 |
| 1000 parameter rows, Markdown | baseline | 0.24 | 0.20 | 0.04 | 4624 | 40190 |
| 1000 parameter rows, Markdown | final | 0.23 | 0.20 | 0.03 | 4400 | 40132 |

The baseline JSON column is quadratic in the output length. `format_json`
appended each measurement block to the whole accumulated string with
`text = text // ...` (baseline `src/export.f90:561-568`), so the total copied
bytes grow as the sum of all prefixes, O(output_length^2). The new code stores
fragments in `string_builder_t`; `sb_ensure_capacity` doubles the allocated
buffer when `needed` exceeds its length (`src/string_builder.f90:34-46`), and
`sb_append` copies only the new fragment. Total buffer copies are O(output
length). `json_escape`, `csv_field`, `markdown_command`, `format_markdown`, and
`format_csv` use the same builder. `write_json_export` uses
`write_json_file`, which flushes the builder through
`write_builder_chunk` when its length reaches `json_chunk_size` (65536 bytes)
and resets the length after each successful write
(`src/export.f90:831-905`). `format_json` remains the test entry point and
builds the complete string through the same fragment helpers.

Derived acceptance results:

- 20000-run JSON export wall time is 2.99 s, equal to the baseline no-export
  wall time 2.99 s (ratio 1.00) and 1.01 times the final no-export wall time
  2.97 s, below the 2.0 times target. Falsifier: a final JSON wall time above
  5.98 s (2.0 times the baseline no-export 2.99 s), or any byte difference from
  the fixtures.
- 20000-run JSON maximum RSS is 4272 kB, 404 kB below the final no-export RSS
  4676 kB and 116 kB above the baseline no-export RSS 4156 kB; the increase
  over either no-export value is below 4 MB. Falsifier: a JSON RSS value more
  than 4096 kB above the same-session no-export value.
- 1000-parameter JSON export overhead is 0.24 s minus 0.23 s = 0.01 s above
  the final no-export value, below the 0.3 s target; baseline overhead was
  2.27 s minus 0.23 s = 2.04 s. Falsifier: a final JSON minus no-export wall
  difference above 0.3 s.
- Export sizes for 5000-run and 20000-run JSON and for 1000-parameter JSON and
  CSV are identical before and after. The Markdown size differs by 58 bytes
  because timing values, percentages, and factor text vary between runs; the
  deterministic probe above shows identical Markdown bytes for identical
  results.

## Memory, valgrind, and binary size

The 20000-run JSON maximum RSS fell from 14796 kB to 4272 kB, a reduction of
10524 kB (measured by GNU time in the session above). The final build is
397024 bytes, 26984 bytes smaller than the baseline 424008 bytes.

Valgrind 3.25.0 results:

- `valgrind --leak-check=full --error-exitcode=1 ./bin/hyperfart --runs 1
  --env 'VG_ENV=value' --export-json /tmp/opencode/vg-export.json true`: exit
  0, `ERROR SUMMARY: 0 errors from 0 contexts`, definitely lost 0 bytes,
  indirectly lost 0 bytes, possibly lost 0 bytes, 1051 bytes still reachable in
  36 blocks. The baseline binary gave the same 0-error count under the same
  command.
- A temporary probe `/tmp/opencode/env_probe.f90` calling
  `set_process_environment`, `get_process_environment`, and
  `unset_process_environment` with a 4098-byte value: exit 0 under valgrind,
  `ERROR SUMMARY: 0 errors from 0 contexts`, 0 bytes lost in all categories.
- `valgrind --leak-check=full --error-exitcode=1 ./bin/test_posix`: every
  parent and child valgrind summary reports `ERROR SUMMARY: 0 errors from 0
  contexts` and 0 definitely lost bytes, but the test process exits 1 because
  two nonexistent-command spawn assertions (`prepared nonexistent command
  message includes errno` and `child status spawn failure: invalid`) do not
  hold under valgrind. Under valgrind the attempted spawn of
  `/nonexistent-hyperfart-command` did not report a `posix_spawnp` errno
  message, and the child exit status became valid. The cause is not verified;
  a labeled hypothesis is that valgrind's spawn/exec intercept changes the
  failure path.
- `valgrind --leak-check=full --error-exitcode=1 ./bin/test_environment`
  exits 1 with 4 errors and 130 bytes definitely lost (23 bytes indirectly
  lost), traced to `test/test_environment.f90` and
  `environment_mod::parse_environment_assignments`. `src/environment.f90` and
  `test/test_environment.f90` are byte-identical to their baseline hashes, so
  this is not a new error from increment 15. No source change is made here
  because both files are outside the allowed write list; the allocation source
  inside the test program is not investigated further in this increment.

Falsifier for the memory claim: any valgrind error summary above 0 on the
changed path (`get_process_environment`, `set_process_environment`,
`unset_process_environment`, or `write_json_export`), or a new definitely-lost
block attributed to `src/string_builder.f90` or `src/export.f90`. None was
observed.

## Code-quality findings

Module sizes after the change (lines and bytes from `wc -l -c`):

| file | lines | bytes |
|---|---:|---:|
| `src/export.f90` | 942 | 33332 |
| `src/string_builder.f90` | 83 | 2706 |
| `src/cli.f90` | 926 | 34244 |
| `src/main.f90` | 483 | 19745 |
| `src/parameters.f90` | 444 | 13638 |
| `src/posix.f90` | 373 | 11837 |

`src/export.f90` grew from 707 lines and 24155 bytes to 942 lines and 33332
bytes. The added code is the JSON fragment helpers, the streaming writer, and
builder calls in the escape and table functions. `src/string_builder.f90` is
new at 83 lines and 2706 bytes. `src/posix.f90` changed from 372 lines and
11844 bytes to 373 lines and 11837 bytes, in the `c_strlen` interface and
`get_process_environment`.

The string concatenation hot spot is fixed in `json_escape`, `csv_field`,
`markdown_command`, `format_markdown`, `format_csv`, and `format_json`. The
measured 20000-run JSON time fell from 43.74 s to 2.99 s, and the 1000-row JSON
time fell from 2.27 s to 0.24 s.

Repeated helpers remain in the tree and are deferred because they are outside
this increment's allowed files:

- `export_mod::int_to_str` (`src/export.f90:75-82`) and
  `parameters_mod::integer_to_text` (`src/parameters.f90:424-431`) both format
  an integer with `write(buffer, '(I0)')` and `trim`.
- `src/posix.f90:280-281,307-308,314-315` repeats the same `I0` plus `trim`
  pattern for diagnostics.
- `export_mod::normalize_fixed` (`src/export.f90:95-116`) and
  `report_mod::format_seconds`/`format_effect`
  (`src/report.f90:68-102`) repeat leading-zero insertion after `F` formatting.

Process-global environment limit: `--env` is implemented with `setenv` and
`unsetenv` in `src/posix.f90` and applied/restored in
`src/main.f90::apply_command_environment` and
`restore_command_environment`. The overrides apply process-wide for the
duration of each expanded benchmark and are restored before the next
benchmark. Code inside the same process, including lifecycle commands and
benchmark children, sees the current process environment; concurrent threads
or processes sharing that environment are not isolated from the overrides.
`README.md` now states the process-wide duration and restore point.

Unspecified metrics: the JSON, CSV, and Markdown exports record wall-clock
time only. CPU time, user and system time, peak resident memory, and hardware
counters are omitted, as the README compatibility list states. Child peak
memory is not measured, and the README now states that sentence. The report's
95% confidence interval and Cohen's d lines remain report-only and are absent
from all export schemas.

## Posix environment fix

`c_strlen` now takes `type(c_ptr), value :: text` as its `strlen` argument
(`src/posix.f90:92-96`). `get_process_environment` calls `c_strlen(ptr)` before
creating the Fortran pointer, computes `n = int(length)`, returns for `n = 0`
with `value = ''`, and associates `c_value` with shape `[n]` for the exact
copy (`src/posix.f90:140-166`). This removes the previous
`c_f_pointer(ptr, c_value, [huge(1)])` association. `test/test_posix.f90` adds
seven checks for a 4098-byte environment value: unset initial, set status,
presence, exact length, exact value, final unset status, and absence after
unset. The existing tests for absent, `one two`, and empty values still pass;
`test_posix` rose from 67 to 74 `ok:` lines. The valgrind probe above exercises
the same 4098-byte path and the empty-value path without errors.

## Sleep 0.05 repeat

`bench/sleep005-check.sh` follows `bench/sleep010-check.sh` with `sleep 0.05`,
`TRIALS` default 5, 20 runs, 2 warmup runs, alternating hyperfart/hyperfine
order per trial, and hyperfine CSV output. The disruption rule from earlier
scoreboard sessions is applied: a session is disrupted when the one-minute
load average rises by more than 1 or trial-mean variation exceeds 20%. It ran
once to `bench/raw-sleep005-check.txt` (190 lines) on the final binary
`0fc4e4e0...` (397024 bytes) from 2026-12-17T00:29:13Z to
2026-12-17T00:29:24Z. One-minute load readings were 1.75, 1.75, 1.75, 1.69,
1.69, 1.69, 1.69, 1.69, 1.69, and 1.63; the start-to-end change was -0.12,
below the +1 disruption threshold. Maximum trial-mean variation was 0.206%
(hyperfart) and 0.204% (hyperfine), below the 20% disruption threshold. The
check was not disrupted and was not rerun. Hyperfart reported `Outliers: 2` in
trial 3 and `Outliers: 1` in trial 5, and 0 in trials 1, 2, and 4. No warnings
appear in the raw capture.

Means are reported means in seconds, 20 runs after 2 warmup. Hyperfine values
use the full CSV means; hyperfart values have six decimals.

| tool | trial 1 | trial 2 | trial 3 | trial 4 | trial 5 | median | spread | range |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| hyperfart | 0.050477 | 0.050431 | 0.050462 | 0.050535 | 0.050457 | 0.050462 | 0.000104 | 0.050431-0.050535 |
| hyperfine | 0.05048039855 | 0.05050643995 | 0.05054377070 | 0.05058340210 | 0.05055992470 | 0.05054377070 | 0.00010300355 | 0.05048039855-0.05058340210 |

Derived: the ranges overlap from 0.05048039855 to 0.050535 (54.60145 µs).
The hyperfine minus hyperfart median difference is +81.7707 µs (hyperfine
higher). It is smaller than the hyperfart spread 104 µs and smaller than the
hyperfine spread 103.00355 µs, and the ranges overlap. Under the amended rule
(no range overlap, median difference exceeding both spreads, and margin above
each spread of at least 1 µs) no difference is declared. Falsifier for a
declaration: non-overlapping ranges with a median difference exceeding both
spreads by at least 1 µs; the observed values satisfy neither condition.

Comparison with scoreboard 9 and earlier sleep 0.05 values:

- Scoreboard 9 (`130a9c41...`) declared hyperfart lower by 48.9821 µs, with
  hyperfart range 0.050448-0.050485 and hyperfine range
  0.0505010079-0.05053321915. This five-trial alternating check does not
  reproduce that non-overlapping range separation; the ranges overlap by
  54.60145 µs and the median difference is +81.7707 µs in the same direction.
  The conclusion is: the scoreboard 9 48.9821 µs declaration did not
  reproduce in this check. Falsifier for persistence: a repeat session with
  non-overlapping ranges and a median difference exceeding both spreads by at
  least 1 µs around the scoreboard 9 magnitude; none was observed.
- Scoreboard 8 (`3782e88b...`) had non-overlapping ranges but no declaration
  because the 89.19905 µs difference was smaller than the 130.13235 µs
  hyperfine spread.
- Scoreboard 6 (`81e8204a...`) had overlapping ranges (0.05050945825 to
  0.050512) and no declaration.
- The scoreboard 9 declaration remains attached to binary `130a9c41...` and
  its session. The current check ran binary `0fc4e4e0...`; the timing path in
  `src/main.f90` and `src/posix.f90` spawn/wait code is unchanged, while the
  binary differs. The hypothesis that the scoreboard 9 difference came from
  session load or trial variance remains standing and is not refuted by this
  check.

## Low-severity item status

- `get_process_environment` oversized `c_f_pointer` association: fixed to
  exact `[n]` with `c_strlen` on `c_ptr`; covered by seven new posix checks
  and the valgrind probe. Closed.
- Sleep 0.05 declaration repeat: run once with five alternating trials; no
  disruption; result above. Closed for this increment, with the cross-session
  hypothesis left standing.
- README process-wide `--env` note and child-memory note: added. Closed.
- Repeated integer-formatting and fixed-leading-zero helpers, and the
  pre-existing `test_environment` valgrind test-local loss: recorded, not
  changed because they are outside the allowed write list. Open, deferred.

## Build and test gates

`make clean && make build && make test` on the final tree exited 0 with 0
compiler warnings, 1013 `ok:` lines, and 0 failures. Per-binary counts:
`test_statistics` 83, `test_tokenizer` 22, `test_parameters` 91,
`test_environment` 37, `test_shell_syntax` 67, `test_cli` 445,
`test_export` 79 (baseline 62, +17), `test_posix` 74 (baseline 67, +7), and
`cli_tests.sh` 115. No root `.mod` file exists; module files are written to
`build/mod` and `build-test/mod` by `-J`. Falsifier: a failing check, a
compiler warning, a changed baseline check count, or a root `.mod`.

New export checks in `test/test_export.f90` (`test_long_exports`) cover the
long three-command fixture with escaping, parameter value escaping, exit codes
5 and null, 1000-measurement JSON count and first/last measurement blocks,
JSON length 165244, exact CSV and Markdown fixture bytes, and the streaming
`write_json_export` file against `format_json` for the results section across
three 65536-byte chunks. New posix checks cover the 4098-byte environment
value exact length and restore.

## Limits

- Single machine and kernel: Linux 7.3.8-378.current x86_64, AMD Ryzen 9
  9950X3D, 32 logical CPUs, GNU Fortran (Solus) 15.2.1 20260604, hyperfine
  2.0.0, GNU time 1.10, valgrind 3.25.0. Background desktop processes were
  present; load readings are recorded above.
- Performance timings are one session and one run per case. They do not
  include trial variance or repeated-run confidence intervals; the wall-time
  resolution of GNU time is 0.01 s. The 0.01 s differences in the parameter
  rows are at that resolution.
- The sleep 0.05 check used five trials, 20 runs, and 2 warmup, with reported
  trial means only. Hyperfine means are exact CSV values; hyperfart means have
  six decimals. The amended rule uses non-overlapping ranges, median
  difference above both spreads, and a 1 µs minimum margin.
- Valgrind adds instrumentation overhead and changes process behavior; its
  `test_posix` result is bounded by the two spawn-failure assertions noted
  above, and one `test_environment` loss is in unchanged test/module code.
- Child peak memory is not measured by hyperfart, and no export metric reports
  it. GNU time maximum resident set size measures the hyperfart process, not
  each benchmark child.
- Scoreboard 9, scoreboard 8, and scoreboard 6 claims belong to their own
  binaries and sessions; comparisons in this document are cross-session unless
  marked otherwise.

## Conclusions

- Measured (build and tests): final `make clean && make build && make test`
  exits 0 with 0 warnings, 1013 `ok:` lines, 0 failures, binary sha256
  `0fc4e4e02b9e546ae75cd2b1e74d59ae1f1d088d89a586de1071c404e750e28b` of
  397024 bytes, and no root `.mod`. Falsifier: a warning, a failed or missing
  check, a different hash or size, or a root `.mod`.
- Derived and measured (performance): replacing whole-string concatenation
  with the geometric builder and 65536-byte JSON streaming yields 20000-run
  JSON wall 2.99 s against 2.99 s no-export baseline (ratio 1.00) and 1000-row
  JSON overhead 0.01 s over no-export, meeting the 2.0 times and 0.3 s
  targets. Falsifier: a final JSON/no-export ratio above 2.0 or a 1000-row
  overhead above 0.3 s.
- Measured (memory): 20000-run JSON max RSS falls from 14796 kB to 4272 kB,
  and the change adds at most 116 kB over the same-session baseline no-export
  RSS, below the 4 MB target. Falsifier: an increase above 4096 kB.
- Derived and measured (correctness): the baseline and new deterministic
  probes produce byte-identical JSON, CSV, and Markdown files, and all 989
  baseline checks remain green with 17 new export checks and 7 new posix
  checks. Falsifier: any differing probe byte or failing fixture check.
- Measured (valgrind): the final binary with `--env` and JSON export, the
  exact-length environment probe, and the memcheck summaries under
  `test_posix` report 0 errors from 0 contexts; no new valgrind error is
  attributed to the changed code. Falsifier: a nonzero valgrind error summary
  on the changed path.
- Measured (sleep 0.05): five alternating trials on `0fc4e4e0...` overlap
  (54.60145 µs) with median difference +81.7707 µs, below both spreads; the
  amended rule declares no difference, and the scoreboard 9 48.9821 µs
  declaration did not reproduce. Falsifier: a repeat with non-overlapping
  ranges and a median difference exceeding both spreads by at least 1 µs.
