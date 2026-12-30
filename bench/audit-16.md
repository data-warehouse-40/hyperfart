# hyperfart increment 16 audit closeout

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

Recorded on 2026-12-17. Final binary: `bin/hyperfart`, size 397024 bytes,
sha256 `0fc4e4e02b9e546ae75cd2b1e74d59ae1f1d088d89a586de1071c404e750e28b`,
unchanged from increment 15. `FFLAGS` is `-std=f2023 -Wall -Wextra`.

## Scope and method

This increment closes the remaining low-severity audit item: the
main-program allocatables in `test/test_environment.f90` are deallocated
before the program exits. No production code changed, and no test assertion
changed. Helper consolidation was considered and declined (decision below).
`bench/audit-16.md` is the new closing record; earlier raw captures, scripts,
and documents are unchanged.

Changed file:

| file | sha256 |
|---|---|
| `test/test_environment.f90` | `a68fdd1a5c2fdd3415e3c908c03ced93f7a0feebb8dcfdb8cbc75519cc2f1def` |

Created file: `bench/audit-16.md`. The final binary record and test counts
below cover the tree after `make clean && make build && make test`.

## Test cleanup and valgrind result

The main program in `test/test_environment.f90` now executes these
deallocations after the last substitution check and before the failure test:

```
if (allocated(assignments)) deallocate(assignments)
if (allocated(substituted)) deallocate(substituted)
if (allocated(params)) deallocate(params)
if (allocated(message)) deallocate(message)
```

The four allocatable main-program variables are `assignments`, `substituted`,
`params`, and `message` (`test/test_environment.f90:8-10`). The deallocations
free the arrays and their allocatable character components, plus the returned
diagnostic string. No assertion or expected output changed.

Normal run command and summary:

```
./bin/test_environment
```

Exit 0, 37 `ok:` lines, 0 `FAIL` lines, final line
`passed: environment assignments`.

Valgrind command and before/after summary:

```
valgrind --leak-check=full --error-exitcode=1 ./bin/test_environment
```

| state | exit | errors | definitely lost | indirectly lost | possibly lost | in use at exit |
|---|---:|---:|---:|---:|---:|---:|
| baseline (audit 15) | 1 | 4 | 130 bytes in 4 blocks | 23 bytes in 8 blocks | 0 bytes | 153 bytes in 12 blocks |
| after deallocation | 0 | 0 | 0 bytes in 0 blocks | 0 bytes in 0 blocks | 0 bytes in 0 blocks | 0 bytes in 0 blocks |

The after run reports `ERROR SUMMARY: 0 errors from 0 contexts (suppressed: 0
from 0)` and `in use at exit: 0 bytes in 0 blocks`. Falsifier: any nonzero
valgrind error summary or nonzero lost bytes after the explicit
deallocation. None was observed.

Production binary valgrind was re-run to confirm the changed test file did not
affect the production path:

```
valgrind --leak-check=full --error-exitcode=1 ./bin/hyperfart --runs 1 \
  --env 'VG_ENV=value' --export-json /tmp/opencode/inc16-vg-export.json true
```

Exit 0, `ERROR SUMMARY: 0 errors from 0 contexts`, definitely lost 0 bytes,
indirectly lost 0 bytes, possibly lost 0 bytes, still reachable 1063 bytes in
36 blocks. This matches the increment 15 result of 0 errors and 0 lost bytes.

## Helper consolidation decision

Consolidation is declined for this increment. The remaining duplication is
small: `export_mod::int_to_str` and `parameters_mod::integer_to_text` both
format an integer with `write(buffer, '(I0)')` plus `trim`;
`src/posix.f90` repeats integer formatting in three diagnostic messages; and
`export_mod::normalize_fixed` overlaps the leading-zero insertion in
`report_mod::format_seconds` and `format_effect`. The measured hot path was
already fixed in increment 15 (20000-run JSON wall time 43.74 s to 2.99 s, max
RSS 14796 kB to 4272 kB), so a shared helper module would add module,
Makefile, and test-link churn without a measured performance gain. Leaving
the helpers as they are also keeps production behavior and the binary hash
unchanged in this increment. Falsifier for this decision: a measured cost or
correctness defect attributable to the duplication; none was observed.

## Remaining documented limits

- `test_posix` under valgrind fails two nonexistent-command assertions because
  valgrind's spawn/exec intercept changes that failure path. Every memcheck
  summary reports 0 errors and 0 definitely lost bytes; production behavior is
  unchanged. This is recorded as a valgrind instrument limitation.
- Repeated integer-formatting and leading-zero helpers remain as described
  above; consolidation is deferred, not forgotten.
- `--env` overrides use process-wide `setenv`/`unsetenv` for the duration of
  each expanded benchmark and are restored before the next benchmark. Code in
  the same process sees the overrides; concurrent threads or processes sharing
  that environment are not isolated. The README states the process-wide
  duration and restore point.
- Child peak memory is not measured. GNU time maximum resident set size
  measures the hyperfart process, not each benchmark child; the README states
  that child peak memory is not measured.
- Increment 15 performance and memory timings come from one session and one
  run per case, with load readings recorded in `bench/audit-15.md`. They are
  not repeated-run confidence intervals and were not edited in this increment.

## Gates and file checks

`make clean && make build && make test` exited 0 with 0 compiler warnings,
1013 `ok:` lines, and 0 failures. Per-binary counts: `test_statistics` 83,
`test_tokenizer` 22, `test_parameters` 91, `test_environment` 37,
`test_shell_syntax` 67, `test_cli` 445, `test_export` 79, `test_posix` 74,
and `cli_tests.sh` 115. No root `.mod` file exists; modules are in
`build/mod` and `build-test/mod`. Final binary sha256 is
`0fc4e4e02b9e546ae75cd2b1e74d59ae1f1d088d89a586de1071c404e750e28b`, size
397024 bytes.

Pre/post sha256 comparison of all non-build files shows only
`test/test_environment.f90` changed and `bench/audit-16.md` added; earlier
raw captures, scripts, and documents are byte-identical. Falsifier: any
additional changed file, a changed final binary hash, a warning, or a failing
check.

## Conclusions

- Measured (test cleanup): `bin/test_environment` exits 0 with 37 `ok:` lines
  normally and under valgrind, with 0 errors and 0 bytes lost in all
  categories, down from 4 errors and 130 bytes definitely lost plus 23 bytes
  indirectly lost. Falsifier: a nonzero valgrind summary or lost bytes after
  explicit deallocation.
- Derived (no production change): only `test/test_environment.f90` changed and
  the final binary hash and size match increment 15. Falsifier: a different
  binary hash, a changed production source hash, or a changed export byte.
- Derived (consolidation): the helper duplication is small, the measured hot
  path is already fixed, and consolidation was declined to avoid cross-module
  churn. Falsifier: a measured cost or defect from the duplication.
- Measured (gates): final clean build and test exited 0 with 0 warnings,
  1013 `ok:` lines, 0 failures, and no root `.mod`. Falsifier: a warning, a
  failure, or a root `.mod`.
