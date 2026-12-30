# hyperfart environment fix and corrected scoreboard 3

> Historical measurement record (archived). Retained for original measurements, commands, and artifact hashes; not current project state. Current-state measurements are in docs/measurement.md and the current bench artifacts.

This increment fixes the empty child environment introduced in increment 3,
marks the affected conclusions in `bench/scoreboard-2.md` as errata, re-runs
the flag decision and sleep control on the fixed binary, and records a new
final scoreboard session.

Recorded on 2026-12-16. Final binary: `bin/hyperfart`, size 86312 bytes, sha256
`5ab7e7c6c4da6b7b62c8d945ef32b7738cfb4f725e7489b006b2f8ff30afe3e8`. Final
`FFLAGS` is `-std=f2023 -Wall -Wextra`. The tool build remains gfortran-only
with no C source file.

Raw evidence:

- final scoreboard session: `bench/raw-scoreboard-3.txt` (278 lines, sha256
  `d2ae86da297f6b236e7e42142d7f7dde1e350e3bb3fb46d1f1044f8b25b50994`)
- control rerun: `bench/raw-control-sleep-2.txt` (282 lines, sha256
  `92bc225fa807a7db1c48e370b62a8eb7f1e4323d6df02eeec91ee93cbd9346cf`);
  timestamped copy `/tmp/opencode/control-sleep-2-20261216T210108Z.txt`
- prior control capture (unchanged): `bench/raw-control-sleep.txt`
- prior scoreboard captures (unchanged): `bench/raw-scoreboard-1.txt`,
  `bench/raw-scoreboard-2.txt`

## Environment and provenance

Final session environment block from trial 1:

```
utc_timestamp: 2026-12-16T21:01:28Z
uname_srmo: Linux 7.3.8-378.current x86_64 GNU/Linux
cpu_model: AMD Ryzen 9 9950X3D 16-Core Processor
nproc: 32
gfortran_version: GNU Fortran (Solus) 15.2.1 20260604
hyperfine_version: hyperfine 2.0.0
hyperfart_version: hyperfart 0.1.0
uptime_before:  22:01:28 up 2 days,  4:35,  1 user,  load average: 1,09, 0,93, 0,64
hyperfart_binary: ./bin/hyperfart
hyperfart_sha256: 5ab7e7c6c4da6b7b62c8d945ef32b7738cfb4f725e7489b006b2f8ff30afe3e8
hyperfart_size_bytes: 86312
hyperfart_library_count: 6
hyperfart_ldd:
	linux-vdso.so.1 (0x00007f68b0483000)
	libgfortran.so.5 => /usr/lib/libgfortran.so.5 (0x00007f68afc00000)
	libm.so.6 => /usr/lib/glibc-hwcaps/x86-64-v3/libm.so.6 (0x00007f68afb0b000)
	libgcc_s.so.1 => /usr/lib/libgcc_s.so.1 (0x00007f68b0415000)
	libc.so.6 => /usr/lib/glibc-hwcaps/x86-64-v3/libc.so.6 (0x00007f68af800000)
	/usr/lib64/ld-linux-x86-64.so.2 (0x00007f68b0485000)
hyperfine_binary: /usr/bin/hyperfine
hyperfine_sha256: 196976251aba6ab6b82fbc25f58b53f7bb21c9802af0d31151f2ca2abc25373d
hyperfine_size_bytes: 1440664
hyperfine_library_count: 4
```

Final session end:

```
utc_timestamp_end: 2026-12-16T21:01:50Z
uptime_after:  22:01:50 up 2 days,  4:35,  1 user,  load average: 1,03, 0,93, 0,65
```

Final session load 1-minute values ranged from 1.03 to 1.23; the start to end
change was 1.09 to 1.03. Tool versions: `gfortran` 15.2.1, `gcc` 15.2.1 (used
only by `bench/control-sleep.sh` to compile the harness), `hyperfine` 2.0.0.
Reference timer source `bench/ref_timer.c` sha256
`85076f7a477bb929eef8750dbd9e7e457aaa3ac33af6dc1610f5b6a258da50a7`; its
compiled binary in the control session had sha256
`9584f05112bcf72423294000f0d5b2b7a5fcaef2b9a4a795bf27c2b0c5f51b71`.
Control session timestamps were `21:00:21Z` to `21:01:08Z`; load average was
0.87 before and 0.91 after; maximum block trial-mean variation was 0.47%.

Flag retest sessions used the fixed tree and `FFLAGS` values below, each for
three trials with the unchanged `bench/scoreboard.sh` protocol:

| stage | FFLAGS | hyperfart sha256 | size [bytes] | warnings | `make test` | session UTC | load 1-min range |
|---|---|---|---:|---:|---|---|---|
| current | `-std=f2023 -Wall -Wextra` | `5ab7e7c6c4da6b7b62c8d945ef32b7738cfb4f725e7489b006b2f8ff30afe3e8` | 86312 | 0 | exit 0, 164 `ok:` | 20:57:23–20:57:45 | 0.99–1.49 |
| `-O2` | `-std=f2023 -Wall -Wextra -O2` | `723ada8c7dabf1c035318ab95af72abedd9612e3b645e3c13130f7089e34d68d` | 57288 | 0 | exit 0, 164 `ok:` | 20:57:53–20:58:14 | 1.53–2.04 |
| `-O3` | `-std=f2023 -Wall -Wextra -O3` | `05b9b0f229d6044a33507c2026e6befaecc6af3676e3c533c8f57b32e107877d` | 65504 | 0 | exit 0, 164 `ok:` | 20:58:22–20:58:43 | 1.96–2.13 |
| `-O3 -flto` | `-std=f2023 -Wall -Wextra -O3 -flto` | `d4c8aa5f0e11c9eac63426226e60ef8db492a7947584c038339bae6b7dd19e76` | 49624 | 0 | exit 0, 164 `ok:` | 20:58:56–20:59:18 | 1.54–1.97 |
| `-O3 -flto -march=native` | `-std=f2023 -Wall -Wextra -O3 -flto -march=native` | `fb6fc2a696c67d3ebb77d9cd94202d4dbb0a2897a41220a82183a6359c0371a3` | 53720 | 0 | exit 0, 164 `ok:` | 20:59:27–20:59:48 | 1.39–1.54 |

Raw flag sessions are at `bench/raw-scoreboard-inc5d-current.txt`,
`bench/raw-scoreboard-inc5d-O2.txt`, `bench/raw-scoreboard-inc5d-O3.txt`,
`bench/raw-scoreboard-inc5d-O3flto.txt`, and
`bench/raw-scoreboard-inc5d-O3fltonative.txt`. All sessions
exited 0; no load rise exceeded 1 and no trial-level mean varied by more than
20%. Hyperfine printed a first-run warning in the current-flags session; the
warning did not remove any expected field and the session was recorded as
printed.

## Environment fix

### Symptom and symbol evidence before the fix

Baseline binary `bin/hyperfart` sha256
`c94ba3dd8a872c56c176fb8bb4e45751731a4a6a0189a07739ebc964fb61c7eb` (86304
bytes) had `src/posix.f90` line 26:

```
type(c_ptr), bind(c, name="environ") :: c_environ
```

Measured before the fix:

```
$ nm build/posix.o | grep environ
0000000000000008 C environ
$ readelf -sW bin/hyperfart | grep ' environ'
   111: 0000000000013478     8 OBJECT  GLOBAL HIDDEN    27 environ
$ ./bin/hyperfart -r 1 -w 0 '/usr/bin/printenv PATH'
exit 1; stderr: hyperfart: command "/usr/bin/printenv PATH" failed: exited with status 1
$ FOO=bar ./bin/hyperfart -r 1 -w 0 '/usr/bin/printenv FOO'
exit 1; stderr: hyperfart: command "/usr/bin/printenv FOO" failed: exited with status 1
$ ./bin/hyperfart -r 1 -w 0 '/usr/bin/env'
exit 0; total lines 7, child environment lines 0 (7 report lines)
$ ./bin/hyperfart -r 1 -w 0 'sh -c "echo HOME=[$HOME]"'
HOME=[]   (shell HOME is [/home/hakim])
```

The Fortran declaration defined a zero-initialized `environ` symbol in the
executable, so `posix_spawnp` received an empty environment.

### Probe result

A temporary probe `/tmp/opencode/probe_dlsym.f90` used the `bind(c)` interface
below, compiled with `gfortran -std=f2023 -Wall -Wextra` with 0 warnings, and
spawned `/usr/bin/printenv PATH` through `posix_spawnp`:

```
function c_dlsym(handle, symbol) bind(c, name="dlsym") result(p)
  import :: c_char, c_ptr
  type(c_ptr), value :: handle
  character(kind=c_char), intent(in) :: symbol(*)
  type(c_ptr) :: p
end function c_dlsym
```

The probe printed the child PATH equal to the calling shell PATH
(`PATH_MATCH`), `dlsym_associated= T  envp_associated= T`, `spawn_rc= 0`, and
`wait_rc=<pid> status= 0`.

### Fix description

`src/posix.f90` (final sha256
`9d9a4c0351910f1dd2c2399c08cf06acfd1d3a680c6594698fe2c3f574214e17`) no longer
declares `c_environ`. It adds the `c_dlsym` interface, adds a `c_ptr` field
`envp` with default `c_null_ptr` to `prepared_command_t`, and in
`prepare_command` resolves the symbol once after building argv:

```
environ_address = c_dlsym(c_null_ptr, "environ" // c_null_char)
if (.not. c_associated(environ_address)) then
   status_code = 1
   message = 'cannot resolve environ symbol'
   return
end if
call c_f_pointer(environ_address, envp_ptr)
prepared%envp = envp_ptr
```

`release_command` resets `envp` to `c_null_ptr`, and `run_prepared_command`
passes `prepared%envp` to `c_posix_spawnp`. `dlsym` is called only in
`prepare_command`, outside the timed run loop.

### Symbol and environment evidence after the fix

```
$ nm build/posix.o | grep environ
(no output)
$ nm build/posix.o | grep dlsym
                 U dlsym
$ readelf -sW bin/hyperfart | grep ' environ'
(no output)
$ readelf --dyn-syms -W bin/hyperfart | grep dlsym
    30: 0000000000000000     0 FUNC    GLOBAL DEFAULT  UND dlsym@GLIBC_2.34 (8)
$ ./bin/hyperfart -r 1 -w 0 '/usr/bin/printenv PATH'
exit 0; first line equals shell PATH; PATH_MATCH
$ HYPERFART_TEST_ENV=hyperfart-env-value ./bin/hyperfart -r 1 -w 0 '/usr/bin/printenv HYPERFART_TEST_ENV'
exit 0; output contains hyperfart-env-value
$ ./bin/hyperfart -r 1 -w 0 '/usr/bin/env'
exit 0; child environment lines 101; shell `/usr/bin/env` lines 101
HOME=/home/hakim
PATH=/home/hakim/.nvm/versions/node/v24.20.0/bin:...
$ ./bin/hyperfart -r 1 -w 0 'sh -c "echo HOME=[$HOME]"'
HOME=[/home/hakim]
```

`nm build/posix.o` shows no `environ` definition or reference; `readelf -sW
bin/hyperfart | grep ' environ'` prints nothing; `dlsym` is an undefined dynamic
symbol in the executable. The exact child environment count in this run was 101
lines, equal to the calling shell's `/usr/bin/env` line count; the audit
baseline recorded 102 variables under its shell state.

New checks in `test/cli_tests.sh`, all passing (existing checks unchanged):

- `environment passes HYPERFART_TEST_ENV to child`
- `environment passes PATH to child`
- `environment passes HOME to child`
- `missing environment variable stays absent in child`

`make clean && make build` and `make test` on the final tree exited 0 with 0
warnings, 164 `ok:` lines, and 0 failures. The `HOME` check ran because `HOME`
was set in the test environment; no check was skipped.

## Flag retest

Overhead values are hyperfine `Wall Time` means for section 3, milliseconds,
three trials. Current flags are the comparison reference. Hyperfine overhead
trial values for the same sessions were: current 10.3, 10.4, 10.6; `-O2` 10.1,
10.0, 10.6; `-O3` 10.2, 10.1, 10.4; `-O3 -flto` 10.4, 11.2, 11.3; `-O3 -flto
-march=native` 10.1, 10.3, 11.2 ms.

| flag set | trials 1–3 [ms] | median | spread | range | overlap vs current | diff vs current | warnings | test | size [bytes] | sha256 | decision |
|---|---|---:|---:|---|---:|---:|---|---:|---|---|---|
| current | 8.1, 8.3, 8.3 | 8.3 | 0.2 | 8.1–8.3 | reference | 0 | 0 | 164 ok | 86312 | `5ab7e7c6…` | keep |
| `-O2` | 8.3, 8.0, 8.1 | 8.1 | 0.3 | 8.0–8.3 | yes | −0.2 ms | 0 | 164 ok | 57288 | `723ada8c7dabf1c035318ab95af72abedd9612e3b645e3c13130f7089e34d68d` | rejected: overlap, diff < spreads (0.3, 0.2) |
| `-O3` | 8.2, 8.2, 8.2 | 8.2 | 0.0 | 8.2–8.2 | yes | −0.1 ms | 0 | 164 ok | 65504 | `05b9b0f229d6044a33507c2026e6befaecc6af3676e3c533c8f57b32e107877d` | rejected: overlap, diff < current spread 0.2 |
| `-O3 -flto` | 8.1, 8.6, 8.8 | 8.6 | 0.7 | 8.1–8.8 | yes | +0.3 ms | 0 | 164 ok | 49624 | `d4c8aa5f0e11c9eac63426226e60ef8db492a7947584c038339bae6b7dd19e76` | rejected: overlap, higher |
| `-O3 -flto -march=native` | 8.0, 8.3, 8.6 | 8.3 | 0.6 | 8.0–8.6 | yes | 0.0 ms | 0 | 164 ok | 53720 | `fb6fc2a696c67d3ebb77d9cd94202d4dbb0a2897a41220a82183a6359c0371a3` | rejected: overlap, diff 0.0 |

No flag set clears the adoption rule: each has overlapping ranges against the
current-flags build and a median difference not exceeding both spreads (the
`-O2` range does not overlap current, but its median is 0.8 ms higher, not
lower). Current flags are kept. `Makefile` is unchanged at `FFLAGS =
-std=f2023 -Wall -Wextra`; `README.md` compile-flags text remains accurate.

## Sleep control rerun

Raw file: `bench/raw-control-sleep-2.txt` (282 lines). The session ran once from
`21:00:21Z` to `21:01:08Z`; load average was 0.87 before and 0.91 after; the
maximum trial-mean variation for any block configuration was 0.47%. No
disruption occurred. The reference harness `bench/ref_timer.c` uses the full
inherited `environ`; hyperfine uses the full environment; hyperfart now passes
the resolved `environ` pointer.

### ABBA block values

Values are reported means in seconds. Hyperfine values are rounded to 6 decimal
places here; exact values are in the CSV rows in the raw capture. Reference
timer values are shown to 9 decimals.

| workload | trial | A hyperfart | B hyperfine | C hyperfine | D hyperfart | R1 ref waitpid | R2 ref wait4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| sleep 0.05 | 1 | 0.050666 | 0.050737 | 0.050701 | 0.050580 | 0.050529397 | 0.050505776 |
| sleep 0.05 | 2 | 0.050670 | 0.050599 | 0.050485 | 0.050451 | 0.050439695 | 0.050455515 |
| sleep 0.05 | 3 | 0.050431 | 0.050509 | 0.050530 | 0.050474 | 0.050475018 | 0.050428408 |
| sleep 0.10 | 1 | 0.100727 | 0.100757 | 0.100564 | 0.100495 | - | - |
| sleep 0.10 | 2 | 0.100432 | 0.100558 | 0.100524 | 0.100486 | - | - |
| sleep 0.10 | 3 | 0.100442 | 0.100480 | 0.100495 | 0.100476 | - | - |

### Tool comparison under the overlap rule

Tool value is the mean of A and D for hyperfart and the mean of B and C for
hyperfine.

| workload | tool | trial values [s] | median [s] | spread [s] | range [s] | overlap with other tool |
|---|---|---|---:|---:|---|---|
| sleep 0.05 | hyperfart | 0.0506230, 0.0505605, 0.0504525 | 0.0505605 | 0.0001705 | 0.0504525–0.0506230 | yes |
| sleep 0.05 | hyperfine | 0.050719275, 0.050541947, 0.050519557 | 0.050541947 | 0.000199718 | 0.050519557–0.050719275 | yes |
| sleep 0.10 | hyperfart | 0.1006110, 0.1004590, 0.1004590 | 0.1004590 | 0.0001520 | 0.1004590–0.1006110 | yes |
| sleep 0.10 | hyperfine | 0.100660231, 0.100541183, 0.100487640 | 0.100541183 | 0.000172590 | 0.100487640–0.100660231 | yes |

Derived: hyperfine minus hyperfart median difference is −18.553 µs for sleep
0.05 and +82.183 µs for sleep 0.10. Both ranges overlap and both differences
are smaller than the corresponding spreads (170.5/199.7 µs and 152.0/172.6 µs).
Conclusion: no measurable difference in reported mean between the tools under
these matched-environment conditions. Falsifier: non-overlapping trial ranges
with a median difference exceeding both spreads would indicate a remaining
difference; the observed overlaps refute that.

### Order comparison within each tool

| workload | tool | positions compared | medians [s] | spreads [s] | ranges [s] | overlap | median difference |
|---|---|---|---|---|---|---|---|
| sleep 0.05 | hyperfart | A vs D | 0.050666 vs 0.050474 | 0.000239 / 0.000129 | 0.050431–0.050670 / 0.050451–0.050580 | yes | D−A = −192 µs |
| sleep 0.05 | hyperfine | B vs C | 0.050598835 vs 0.050530098 | 0.000228 / 0.000216 | 0.050509016–0.050737121 / 0.050485058–0.050701428 | yes | C−B = −68.7 µs |
| sleep 0.10 | hyperfart | A vs D | 0.100442 vs 0.100486 | 0.000295 / 0.000019 | 0.100432–0.100727 / 0.100476–0.100495 | yes | D−A = +44 µs |
| sleep 0.10 | hyperfine | B vs C | 0.100558310 vs 0.100524056 | 0.000276 / 0.000069 | 0.100480302–0.100756576 / 0.100494979–0.100563885 | yes | C−B = −34.3 µs |

Derived: no position pair has non-overlapping ranges with a median difference
exceeding both spreads. Conclusion: no order effect is detected under the
overlap rule. Falsifier: a non-overlapping A–D or B–C comparison with median
difference exceeding both spreads would show an order effect.

### Reference timer

| mode | trials [s] | median [s] | spread [s] | range [s] |
|---|---|---|---|---|
| waitpid | 0.050529397, 0.050439695, 0.050475018 | 0.050475018 | 0.000089702 | 0.050439695–0.050529397 |
| wait4 | 0.050505776, 0.050455515, 0.050428408 | 0.050455515 | 0.000077368 | 0.050428408–0.050505776 |

Derived comparisons against the sleep 0.05 tool means:

- waitpid versus hyperfart: ranges overlap; median difference is −85.482 µs
  (waitpid lower), smaller than spreads (89.7 µs and 170.5 µs); no measurable
  difference.
- waitpid versus hyperfine: ranges overlap; hyperfine minus waitpid median
  difference is +66.929 µs, smaller than spreads (199.7 µs and 89.7 µs); no
  measurable difference.
- wait4 versus hyperfart: ranges overlap; median difference is −104.985 µs,
  smaller than spreads (77.4 µs and 170.5 µs); no measurable difference.
- wait4 versus hyperfine: ranges do not overlap (wait4 maximum 0.050505776 s,
  hyperfine minimum 0.050519557 s), and the median difference is +86.432 µs;
  this is smaller than the hyperfine spread 199.718 µs, so the both-spread
  requirement fails; no measurable difference under the rule.
- wait4 minus waitpid per trial: −23.621 µs, +15.820 µs, −46.610 µs; median
  −23.621 µs; ranges overlap. The derived rusage collection cost in this
  harness is not positive under the rule; no measurable difference between
  modes.

Conclusion: once environments match, hyperfart, hyperfine, and both reference
timer modes agree under the overlap rule for sleep 0.05; the tool values also
agree for sleep 0.10. The earlier sleep gap disappeared: the scoreboard 2 and
increment 4 gap was 197 µs (sleep 0.05) and 175 µs (sleep 0.10) with
non-overlapping ranges, while the matched-environment control shows overlapping
ranges and differences of −18.6 µs and +82.2 µs inside the spreads. The
reference timer shares `posix_spawnp` and `CLOCK_MONOTONIC` with hyperfart and
`wait4`/`waitpid` semantics with both tools; it does not flush Fortran units or
decode status, and it is an external comparator, not an ultimate ground-truth
clock. Falsifier: non-overlapping ranges with a median difference exceeding both
spreads would refute agreement; none of the matched-environment comparisons
clears that rule (wait4 versus hyperfine fails the spread test).

## Final scoreboard session

Raw file: `bench/raw-scoreboard-3.txt`, trials 1 to 3, `21:01:28Z` to
`21:01:50Z`; load average 1.09 before, 1.03 after, 1-minute range 1.03–1.23.
Final binary hash and size: `5ab7e7c6c4da6b7b62c8d945ef32b7738cfb4f725e7489b006b2f8ff30afe3e8`,
86312 bytes. Hyperfine printed a first-run warning in trial 1; no field was
missing and the session was not disrupted (trial means varied below 20%).

### Overhead

| tool | trial 1 [ms] | trial 2 [ms] | trial 3 [ms] | median [ms] | spread [ms] | range [ms] | overlap with other tool |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 8.0 | 8.7 | 8.7 | 8.7 | 0.7 | 8.0–8.7 | no |
| hyperfine | 10.2 | 11.1 | 11.3 | 11.1 | 1.1 | 10.2–11.3 | no |

Derived: ranges do not overlap; median difference is 2.4 ms (hyperfart lower),
exceeding both spreads (0.7 ms and 1.1 ms). Under the rule this is a measurable
difference in section 3 total tool wall time, with hyperfart lower. Falsifier:
overlapping ranges or a median difference not exceeding both spreads would
refute the difference; this measurement is total wall time as implemented,
including hyperfine's `wait4` collection and the differences in what each timer
brackets, and does not isolate spawn cost.

### Startup

| tool | trial 1 [µs] | trial 2 [µs] | trial 3 [µs] | median [µs] | spread [µs] | range [µs] | overlap with other tool |
|---|---:|---:|---:|---:|---:|---|---|
| hyperfart | 308.9 | 309.3 | 300.6 | 308.9 | 8.7 | 300.6–309.3 | no |
| hyperfine | 316.2 | 311.7 | 315.5 | 315.5 | 4.5 | 311.7–316.2 | no |

Derived: ranges do not overlap; median difference is 6.6 µs (hyperfart lower),
but 6.6 µs is smaller than the hyperfart spread 8.7 µs, so it does not exceed
both spreads. Conclusion: no measurable difference in startup under the rule.
Falsifier: non-overlapping ranges with median difference exceeding both spreads
would establish a difference; the spread test fails.

### Known-duration statistics

| workload | tool | trials 1–3 mean [s] | median [s] | spread [s] | range [s] | overlap with other tool |
|---|---|---|---:|---:|---|---|
| sleep 0.05 | hyperfart | 0.050437, 0.050629, 0.050466 | 0.050466 | 0.000192 | 0.050437–0.050629 | yes |
| sleep 0.05 | hyperfine | 0.050501, 0.050534, 0.050687 | 0.050534 | 0.000185 | 0.050501–0.050687 | yes |
| sleep 0.10 | hyperfart | 0.100464, 0.100547, 0.100706 | 0.100547 | 0.000242 | 0.100464–0.100706 | yes |
| sleep 0.10 | hyperfine | 0.100646, 0.100662, 0.100609 | 0.100646 | 0.000053 | 0.100609–0.100662 | yes |

Derived: hyperfine minus hyperfart median difference is +67.741 µs for sleep
0.05 and +99.419 µs for sleep 0.10. Ranges overlap and differences are smaller
than the corresponding spreads (192/185 µs and 242/53 µs). Conclusion: no
measurable difference in reported mean between the tools in the final session.
Falsifier: non-overlapping ranges with median difference exceeding both spreads
would refute agreement; the observed overlaps refute a difference.

Full reported statistics by trial (hyperfart 6 decimals; hyperfine CSV rounded
to 6 decimals; exact CSV rows are in the raw capture; hyperfine reports no
outlier count):

| workload | tool | trial | mean [s] | stddev [s] | median [s] | min [s] | max [s] | outliers |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| sleep 0.05 | hyperfart | 1 | 0.050437 | 0.000070 | 0.050419 | 0.050408 | 0.050729 | 1 |
| sleep 0.05 | hyperfart | 2 | 0.050629 | 0.000091 | 0.050638 | 0.050448 | 0.050777 | 0 |
| sleep 0.05 | hyperfart | 3 | 0.050466 | 0.000067 | 0.050451 | 0.050423 | 0.050738 | 1 |
| sleep 0.05 | hyperfine | 1 | 0.050501 | 0.000105 | 0.050468 | 0.050450 | 0.050928 | - |
| sleep 0.05 | hyperfine | 2 | 0.050534 | 0.000104 | 0.050512 | 0.050426 | 0.050920 | - |
| sleep 0.05 | hyperfine | 3 | 0.050687 | 0.000121 | 0.050710 | 0.050486 | 0.050873 | - |
| sleep 0.10 | hyperfart | 1 | 0.100464 | 0.000098 | 0.100437 | 0.100395 | 0.100785 | 0 |
| sleep 0.10 | hyperfart | 2 | 0.100547 | 0.000113 | 0.100499 | 0.100428 | 0.100759 | 0 |
| sleep 0.10 | hyperfart | 3 | 0.100706 | 0.000109 | 0.100720 | 0.100467 | 0.100939 | 0 |
| sleep 0.10 | hyperfine | 1 | 0.100646 | 0.000135 | 0.100566 | 0.100491 | 0.100923 | - |
| sleep 0.10 | hyperfine | 2 | 0.100662 | 0.000138 | 0.100602 | 0.100507 | 0.100891 | - |
| sleep 0.10 | hyperfine | 3 | 0.100609 | 0.000131 | 0.100561 | 0.100490 | 0.101000 | - |

Measured lower bounds: the lowest final sleep 0.05 minimum is 0.050408 s
(hyperfart trial 1), exceeding 0.05 s by 0.000408 s; the lowest final sleep
0.10 minimum is 0.100395 s (hyperfart trial 1), exceeding 0.10 s by 0.000395 s.
Derived: the reported values are consistent with the bound that the sleep
command cannot finish in less than the requested duration plus spawn time.
Agreement with the bound is evidence on this machine for these conditions and
does not prove timer accuracy. A reported minimum below the requested duration
would refute consistency with the bound; timer accuracy would require an
independent reference clock.

Measured: hyperfart reports `Outliers: 1` for sleep 0.05 trials 1 and 3 and
`Outliers: 0` for all other final blocks. Recorded as measured without source
tuning.

### Against scoreboard 2 (marked errata)

Scoreboard 2 was recorded with the empty-environment binary, so its sleep and
overhead conclusions carry the errata in `bench/scoreboard-2.md` and are
superseded for the affected comparisons.

| comparison | scoreboard 2 median [range] | final median [range] | overlap | median difference | rule result |
|---|---|---|---:|---:|---|
| overhead hyperfart [ms] | 8.1 [8.1–8.2] | 8.7 [8.0–8.7] | yes | +0.6 | no measurable difference (diff < final spread 0.7) |
| overhead hyperfine [ms] | 11.1 [11.1–11.2] | 11.1 [10.2–11.3] | yes | 0.0 | no measurable difference |
| startup hyperfart [µs] | 298.9 [296.9–305.5] | 308.9 [300.6–309.3] | yes | +10.0 | no measurable difference (overlap) |
| startup hyperfine [µs] | 311.6 [310.4–314.3] | 315.5 [311.7–316.2] | yes | +3.9 | no measurable difference (overlap) |
| sleep 0.05 mean hyperfart [s] | 0.050336 [0.050326–0.050340] | 0.050466 [0.050437–0.050629] | no | +130 µs | no measurable difference (diff < final spread 192 µs) |
| sleep 0.05 mean hyperfine [s] | 0.050533 [0.050532–0.050560] | 0.050534 [0.050501–0.050687] | yes | +0.8 µs | no measurable difference |
| sleep 0.10 mean hyperfart [s] | 0.100421 [0.100327–0.100486] | 0.100547 [0.100464–0.100706] | yes | +126 µs | no measurable difference |
| sleep 0.10 mean hyperfine [s] | 0.100596 [0.100537–0.100625] | 0.100646 [0.100609–0.100662] | yes | +50.6 µs | no measurable difference |

After the environment fix, the measured means for hyperfart sleep 0.05 and
0.10 are higher than in scoreboard 2 by 130 µs and 126 µs at the median, and
they overlap the hyperfine ranges in the final session. The scoreboard 2 gap
(the 197 µs and 175 µs non-overlapping differences) does not remain; final
hyperfart and hyperfine ranges overlap for both workloads and the both-spread
rule finds no difference. Hyperfine's own final values do not differ measurably
from scoreboard 2. The scoreboard 2 overhead difference of 3.0 ms (hyperfart
lower) was remeasured as 2.4 ms in the final session; both are measurable under
the rule, but final versus scoreboard 2 shows no measurable difference because
the ranges overlap and the final spread 0.7 ms exceeds the 0.6 ms median
difference. Final default-flag session overhead (8.0, 8.7, 8.7 ms) overlaps the
current-flags flag-retest session (8.1, 8.3, 8.3 ms) with median difference
0.4 ms below the final spread 0.7 ms, so those two sessions of the same binary
also show no measurable difference.

## Conclusions

- **Measured:** before the fix, `nm build/posix.o` showed `C environ`, `readelf
  -sW bin/hyperfart` showed a defined `GLOBAL HIDDEN OBJECT environ`, and child
  `printenv PATH` exited 1 with `HOME=[]` under `sh -c`. After the fix, no
  `environ` symbol is present in `build/posix.o` or the executable, `nm` shows
  `U dlsym`, the dlsym probe compiled with 0 warnings and matched the shell
  PATH, `printenv PATH` and `HYPERFART_TEST_ENV` exit 0 with expected values,
  `/usr/bin/env` shows 101 child environment lines matching the shell's 101,
  and `HOME=[/home/hakim]`. The four new CLI checks pass. Falsifier: a defined
  `environ` symbol, a failing environment check, or a child with fewer
  variables than the caller would refute the fix.
- **Measured + derived (flag retest):** all five flag sets built with 0 warnings
  and passed 164 `ok:` tests; all four optimizing sets overlap the current-flags
  overhead range and have median differences not exceeding the spreads (or are
  higher in the `-O2` case). No flag is adopted; current flags remain. Sizes are
  86312, 57288, 65504, 49624, and 53720 bytes for current, `-O2`, `-O3`,
  `-O3 -flto`, and `-O3 -flto -march=native`. Falsifier: a set with 0 warnings,
  passing tests, non-overlapping lower ranges, and median difference exceeding
  both spreads would be adopted; none was observed.
- **Measured + derived (control rerun):** with matched environments, the
  sleep 0.05 and 0.10 tool means overlap between hyperfart and hyperfine
  (median differences −18.6 µs and +82.2 µs, inside spreads 170.5/199.7 µs and
  152.0/172.6 µs); no order effect is detected; the waitpid/wait4 reference
  means overlap the tool ranges except wait4 versus hyperfine, where the range
  gap is not accompanied by a median difference exceeding the hyperfine spread.
  The sleep gap disappeared. Falsifier: non-overlapping ranges with a median
  difference exceeding both spreads would show a remaining gap or order effect;
  the observed comparisons do not clear that rule.
- **Measured + derived (final scoreboard):** final overhead is 8.7 ms
  hyperfart versus 11.1 ms hyperfine, non-overlapping, difference 2.4 ms
  exceeding spreads 0.7 and 1.1 ms; this is total wall time as implemented and
  does not isolate spawn cost. Final startup has non-overlapping ranges but a
  6.6 µs median difference below the 8.7 µs hyperfart spread, so no measurable
  difference. Final sleep means overlap and show no measurable difference.
  Against scoreboard 2, the affected sleep medians moved up (130 µs and 126 µs)
  and now overlap hyperfine, while no final-versus-scoreboard-2 comparison
  clears the overlap rule because the relevant ranges overlap or the difference
  is below the spread. Falsifier for the remaining overhead difference:
  overlapping ranges or a median difference not exceeding both spreads;
  falsifier for the sleep agreement: non-overlapping ranges with difference
  exceeding both spreads.
- **Hypothesis (supported by audit measurement, not re-paired here):** the
  earlier sleep gap and the increment 4 stop came from the empty-environment
  child startup rather than from timer under-measurement. The audit baseline
  measured full environment versus `env -i` on `/bin/sleep 0.05` as roughly
  60–200 µs across six alternating pairs and about 10 µs on `/bin/true`. This
  increment did not repeat those environment pairs; the dlsym fix is the
  counterfactual, and the matched-environment control removed the gap. Test
  that would settle it directly: run the full and `env -i` child pairs again
  in one session; if the gap persists with matched environments, this
  explanation is refuted.

## Limits

- The fix relies on Linux/glibc `dlsym(RTLD_DEFAULT, "environ")` and glibc
  `__errno_location` for the EINTR retry. It makes no macOS or BSD claim, and
  the EINTR retry branch was not exercised at runtime (no signal during
  `waitpid` in any test or session).
- Measurements use one machine and kernel (`Linux 7.3.8-378.current x86_64`,
  AMD Ryzen 9 9950X3D, 32 logical CPUs) with warm caches and the fixed protocol:
  3 trials, 20 runs, 2 warmup, unchanged `bench/scoreboard.sh` and
  `bench/control-sleep.sh` commands.
- Six scoreboard sessions of 21 to 22 seconds (five flag sets plus final) and
  one control session of about 47 seconds were recorded; no session was
  disrupted. Trial values from hyperfine tables are read at displayed precision
  (0.1 µs startup, 0.1 ms overhead); hyperfine's first-run warning appeared in
  some sessions and was not filtered.
- Hyperfine's `wait4` CPU-time and peak-RSS collection is part of its
  implementation and cannot be switched off; the overhead comparison is
  as-implemented and does not isolate spawn cost.
- The reference timer shares `posix_spawnp` and `CLOCK_MONOTONIC` with
  hyperfart, shares `waitpid`/`wait4` semantics with both tools, and excludes
  Fortran unit flush and status decode. It is a third implementation used as an
  external comparator, not ultimate ground truth; it cannot see scheduler,
  kernel, or CPU-frequency effects.
- Environment startup cost is workload-dependent: the audit baseline measured
  about 60–200 µs on `/bin/sleep 0.05` versus about 10 µs on `/bin/true`. The
  environment line count in this session was 101 for both child and calling
  shell; counts depend on the invoking shell environment.
- The tool build remains gfortran-only with no C source in the build; `gcc` is
  used only to compile `bench/ref_timer.c` in `bench/control-sleep.sh`.
