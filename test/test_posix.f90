module test_posix_alarm_mod
  use, intrinsic :: iso_c_binding, only: c_int
  implicit none
  integer(c_int), save :: alarm_count = 0_c_int
  integer(c_int), save :: last_signal = 0_c_int
contains
  subroutine alarm_handler(sig) bind(c)
    integer(c_int), value :: sig
    alarm_count = alarm_count + 1_c_int
    last_signal = sig
  end subroutine alarm_handler
end module test_posix_alarm_mod

program test_posix
  use, intrinsic :: iso_c_binding, only: c_int, c_char, c_funptr, c_funloc, &
                                       c_null_funptr, c_null_char
  use, intrinsic :: iso_fortran_env, only: real64, int64, output_unit, error_unit
  use tokenizer_mod, only: string_t, tokenize
  use posix_mod, only: monotonic_seconds, spawn_command, decode_wait_status, &
                       prepared_command_t, prepare_command, run_prepared_command, &
                       release_command, get_process_environment, &
                       set_process_environment, unset_process_environment, &
                       path_exists, current_errno, errno_text, to_c_string
  use test_posix_alarm_mod, only: alarm_count, alarm_handler
  implicit none

  integer(c_int), parameter :: sigalrm = 14_c_int
  integer, parameter :: child_input_null = 0, child_input_file = 1
  integer, parameter :: child_output_pipe = 1, child_output_file = 3
  integer :: failures
  real(real64) :: t1, t2, elapsed
  real(real64) :: user_time, system_time, max_rss, ein_user, ein_system, ein_rss
  integer(int64) :: collected_counters(5)
  logical :: collected_present(5), any_counter
  logical :: ok, exited, signaled, child_valid, env_present, env_updates_ok
  integer :: exit_code, term_signal, spawn_status
  integer :: child_exit_code, env_status, env_index, missing_errno
  integer :: fd_index, repeat_index
  logical :: fd_before(0:1023), fds_unchanged, restore_present
  integer(c_int) :: rc_sigint
  type(c_funptr) :: previous_handler
  character(len=:), allocatable :: message, env_value, long_value, c_text
  character(len=:), allocatable :: input_path, output_path, file_text, restore_value
  character(kind=c_char), allocatable :: c_buffer(:)
  character(len=64) :: env_name
  type(string_t), allocatable :: tokens(:)
  type(prepared_command_t) :: prepared, prepared_second

  interface
    function c_fcntl_getfd(fd, command) bind(c, name="fcntl") result(rc)
      import :: c_int
      integer(c_int), value :: fd, command
      integer(c_int) :: rc
    end function c_fcntl_getfd

    function c_signal(sig, handler) bind(c, name="signal") result(old)
      import :: c_int, c_funptr
      integer(c_int), value :: sig
      type(c_funptr), value :: handler
      type(c_funptr) :: old
    end function c_signal

    function c_siginterrupt(sig, flag) bind(c, name="siginterrupt") result(rc)
      import :: c_int
      integer(c_int), value :: sig, flag
      integer(c_int) :: rc
    end function c_siginterrupt

    function c_ualarm(usec, interval) bind(c, name="ualarm") result(left)
      import :: c_int
      integer(c_int), value :: usec, interval
      integer(c_int) :: left
    end function c_ualarm
  end interface

  failures = 0

  do fd_index = 0, 1023
     fd_before(fd_index) = c_fcntl_getfd(int(fd_index, c_int), 1_c_int) /= -1_c_int
  end do
  call tokenize('/nonexistent-hyperfart-stream-test', tokens, spawn_status, message)
  do repeat_index = 1, 20
     call prepare_command(tokens, prepared, spawn_status, message)
     call check_int(spawn_status, 0, 'stream actions: prepare missing command')
     call run_prepared_command(prepared, spawn_status, message)
     call check_int(spawn_status, 1, 'stream actions: missing command fails')
     call release_command(prepared)
  end do
  fds_unchanged = .true.
  do fd_index = 0, 1023
     if ((c_fcntl_getfd(int(fd_index, c_int), 1_c_int) /= -1_c_int) .neqv. &
         fd_before(fd_index)) fds_unchanged = .false.
  end do
  call check_true(fds_unchanged, 'stream actions: descriptors unchanged after spawn errors')

  call tokenize('true', tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'stream cycle: tokenize true')
  do repeat_index = 1, 25
     call prepare_command(tokens, prepared, spawn_status, message)
     if (spawn_status /= 0) exit
     call run_prepared_command(prepared, spawn_status, message)
     if (spawn_status /= 0) exit
     call release_command(prepared)
  end do
  call check_int(spawn_status, 0, 'stream cycle: 25 prepare/run/release cycles succeed')
  fds_unchanged = .true.
  do fd_index = 0, 1023
     if ((c_fcntl_getfd(int(fd_index, c_int), 1_c_int) /= -1_c_int) .neqv. &
         fd_before(fd_index)) fds_unchanged = .false.
  end do
  call check_true(fds_unchanged, 'stream cycle: descriptors unchanged after successful launches')

  call check_true(path_exists('/dev/null'), 'path_exists sees /dev/null')
  call check_true(.not. path_exists('/nonexistent-hyperfart-posix-path'), &
                  'path_exists rejects missing path')
  missing_errno = current_errno()
  call check_int(missing_errno, 2, 'current_errno reports ENOENT after missing path')
  call check_true(errno_text(2) == 'No such file or directory', &
                  'errno_text ENOENT text')
  call check_true(.not. path_exists(''), 'path_exists rejects empty path')

  call check_c_string('', 'c-string: empty')
  call check_c_string('plain', 'c-string: plain')
  call check_c_string('one two', 'c-string: internal spaces')
  call check_c_string('tab' // achar(9) // 'punct ,;=+-_/!?', 'c-string: tab and punctuation')
  call check_c_string(char(128) // char(200) // char(255), 'c-string: high bytes')
  call check_c_string('trail   ', 'c-string: trailing spaces preserved')
  c_text = repeat('long value 0123456789 ', 200)
  call check_true(len(c_text) > 4096, 'c-string: long input length at least 4096')
  call check_c_string(c_text, 'c-string: long string exact bytes')

  t1 = monotonic_seconds(ok)
  call check_true(ok, 'monotonic_seconds reports success')
  call check_true(t1 >= 0.0_real64, 'monotonic_seconds is non-negative')
  t2 = monotonic_seconds(ok)
  call check_true(ok, 'second monotonic_seconds reports success')
  call check_true(t2 >= t1, 'monotonic_seconds is non-decreasing')

  call decode_wait_status(0_c_int, exited, exit_code, signaled, term_signal)
  call check_true(exited, 'wait status 0: exited')
  call check_true(.not. signaled, 'wait status 0: not signaled')
  call check_int(exit_code, 0, 'wait status 0: exit code 0')

  call decode_wait_status(int(5 * 256, c_int), exited, exit_code, signaled, term_signal)
  call check_true(exited, 'wait status for exit 5: exited')
  call check_int(exit_code, 5, 'wait status for exit 5: exit code 5')

  call decode_wait_status(9_c_int, exited, exit_code, signaled, term_signal)
  call check_true(.not. exited, 'wait status for signal 9: not exited')
  call check_true(signaled, 'wait status for signal 9: signaled')
  call check_int(term_signal, 9, 'wait status for signal 9: signal 9')
  call check_int(exit_code, 137, 'wait status for signal 9: exit code 128 + 9')

  call decode_wait_status(int(9 + 128, c_int), exited, exit_code, signaled, term_signal)
  call check_true(signaled, 'wait status with core dump bit: signaled')
  call check_int(term_signal, 9, 'wait status with core dump bit: signal 9')
  call check_int(exit_code, 137, 'wait status with core dump bit: exit code 128 + 9')

  call decode_wait_status(127_c_int, exited, exit_code, signaled, term_signal)
  call check_true(.not. exited .and. .not. signaled, &
                  'wait status 127: neither exited nor signaled')

  call tokenize('true', tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'tokenize true for spawn')
  call spawn_command(tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'spawn true exits 0')

  call tokenize('false', tokens, spawn_status, message)
  call spawn_command(tokens, spawn_status, message)
  call check_int(spawn_status, 1, 'spawn false reports failure')
  call check_true(len(message) > 0, 'spawn false has diagnostic message')

  call tokenize('/nonexistent-hyperfart-command', tokens, spawn_status, message)
  call spawn_command(tokens, spawn_status, message)
  call check_int(spawn_status, 1, 'spawn nonexistent command reports failure')
  call check_true(len(message) > 0, 'spawn nonexistent command has diagnostic message')

  call tokenize('true', tokens, spawn_status, message)
  call prepare_command(tokens, prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'prepare true: prepare status 0')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'prepared true run 1 exits 0')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'prepared true run 2 exits 0')
  call release_command(prepared)

  call tokenize('false', tokens, spawn_status, message)
  call prepare_command(tokens, prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'prepare false: prepare status 0')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 1, 'prepared false run 1 reports failure')
  call check_true(len(message) > 0, 'prepared false run 1 has diagnostic message')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 1, 'prepared false run 2 reports failure')
  call check_true(len(message) > 0, 'prepared false run 2 has diagnostic message')
  call release_command(prepared)

  call tokenize('/nonexistent-hyperfart-command', tokens, spawn_status, message)
  call prepare_command(tokens, prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'prepare nonexistent: prepare status 0')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 1, 'prepared nonexistent command reports failure')
  call check_true(len(message) > 0, 'prepared nonexistent command has diagnostic message')
  call check_true(index(message, 'No such file or directory (os error 2)') > 0, &
                  'prepared nonexistent command message includes os error')
  call release_command(prepared)

  call tokenize('true', tokens, spawn_status, message)
  call prepare_command(tokens, prepared, spawn_status, message)
  call run_prepared_command(prepared, spawn_status, message, child_exit_code, child_valid)
  call check_int(spawn_status, 0, 'child status true: status 0')
  call check_true(child_valid, 'child status true: valid')
  call check_int(child_exit_code, 0, 'child status true: exit code 0')
  call release_command(prepared)

  call tokenize('sleep 0.05', tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'tokenize sleep 0.05 for rusage')
  call prepare_command(tokens, prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'prepare sleep 0.05 for rusage')
  call run_prepared_command(prepared, spawn_status, message, &
                            user_seconds=user_time, system_seconds=system_time, &
                            max_rss_bytes=max_rss)
  call check_int(spawn_status, 0, 'wait4 sleep 0.05 exits 0')
  call check_true(user_time >= 0.0_real64, 'wait4 sleep 0.05 user time non-negative')
  call check_true(system_time >= 0.0_real64, 'wait4 sleep 0.05 system time non-negative')
  call check_true(max_rss > 0.0_real64, 'wait4 sleep 0.05 max rss positive')
  call check_true(max_rss >= 1024.0_real64 .and. max_rss < 1.0e12_real64, &
                  'wait4 sleep 0.05 max rss plausible bytes')
  call release_command(prepared)

  call tokenize('true', tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'tokenize true for counter collection')
  call prepare_command(tokens, prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'prepare true for counter collection')
  call run_prepared_command(prepared, spawn_status, message, &
                            collect_counters=.true., &
                            counter_values=collected_counters, &
                            counter_present=collected_present)
  call check_int(spawn_status, 0, 'counter collection run exits 0')
  call check_true(all(collected_counters >= 0_int64), &
                  'counter values nonnegative')
  any_counter = any(collected_present)
  if (any_counter) then
     write(output_unit, '(A)') 'ok: hardware counter collection present on host'
  else
     write(output_unit, '(A)') &
          'skip: hardware counter collection unavailable (permission or platform)'
  end if
  call run_prepared_command(prepared, spawn_status, message, &
                            collect_counters=.false., &
                            counter_values=collected_counters, &
                            counter_present=collected_present)
  call check_int(spawn_status, 0, 'counter collection disabled run exits 0')
  call check_true(.not. any(collected_present), &
                  'counter collection disabled leaves counters absent')
  call release_command(prepared)

  call tokenize('false', tokens, spawn_status, message)
  call prepare_command(tokens, prepared, spawn_status, message)
  call run_prepared_command(prepared, spawn_status, message, child_exit_code, child_valid)
  call check_int(spawn_status, 1, 'child status false: status 1')
  call check_true(child_valid, 'child status false: valid')
  call check_int(child_exit_code, 1, 'child status false: exit code 1')
  call release_command(prepared)

  call tokenize('sh -c "exit 7"', tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'tokenize sh exit 7')
  call prepare_command(tokens, prepared, spawn_status, message)
  call run_prepared_command(prepared, spawn_status, message, child_exit_code, child_valid)
  call check_int(spawn_status, 1, 'child status exit 7: status 1')
  call check_true(child_valid, 'child status exit 7: valid')
  call check_int(child_exit_code, 7, 'child status exit 7: exit code 7')
  call release_command(prepared)

  call tokenize("sh -c 'kill -TERM $$'", tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'tokenize sh signal termination')
  call prepare_command(tokens, prepared, spawn_status, message)
  call run_prepared_command(prepared, spawn_status, message, child_exit_code, child_valid)
  call check_int(spawn_status, 1, 'child status signal: status 1')
  call check_true(child_valid, 'child status signal: valid')
  call check_int(child_exit_code, 143, 'child status signal: exit code 143')
  call release_command(prepared)

  call tokenize('/nonexistent-hyperfart-command', tokens, spawn_status, message)
  call prepare_command(tokens, prepared, spawn_status, message)
  call run_prepared_command(prepared, spawn_status, message, child_exit_code, child_valid)
  call check_int(spawn_status, 1, 'child status spawn failure: status 1')
  call check_true(.not. child_valid, 'child status spawn failure: invalid')
  call release_command(prepared)

  call unset_process_environment('HYPERFART_POSIX_ENV_TEST_12', env_status)
  call check_int(env_status, 0, 'environment unset initial status 0')
  call get_process_environment('HYPERFART_POSIX_ENV_TEST_12', env_value, env_present)
  call check_true(.not. env_present, 'environment absent after unset')
  call set_process_environment('HYPERFART_POSIX_ENV_TEST_12', 'one two', env_status)
  call check_int(env_status, 0, 'environment set status 0')
  call get_process_environment('HYPERFART_POSIX_ENV_TEST_12', env_value, env_present)
  call check_true(env_present, 'environment present after set')
  call check_true(env_value == 'one two', 'environment value after set')
  call set_process_environment('HYPERFART_POSIX_ENV_TEST_12', '', env_status)
  call get_process_environment('HYPERFART_POSIX_ENV_TEST_12', env_value, env_present)
  call check_true(env_present, 'environment present after overwrite empty')
  call check_true(len(env_value) == 0, 'environment empty value after overwrite')
  call unset_process_environment('HYPERFART_POSIX_ENV_TEST_12', env_status)
  call check_int(env_status, 0, 'environment unset final status 0')
  call get_process_environment('HYPERFART_POSIX_ENV_TEST_12', env_value, env_present)
  call check_true(.not. env_present, 'environment absent after final unset')

  long_value = repeat('v', 4095) // 'END'
  call unset_process_environment('HYPERFART_POSIX_ENV_TEST_13', env_status)
  call check_int(env_status, 0, 'environment long unset initial status 0')
  call set_process_environment('HYPERFART_POSIX_ENV_TEST_13', long_value, env_status)
  call check_int(env_status, 0, 'environment long set status 0')
  call get_process_environment('HYPERFART_POSIX_ENV_TEST_13', env_value, env_present)
  call check_true(env_present, 'environment long present after set')
  call check_int(len(env_value), len(long_value), 'environment long exact length')
  call check_true(env_value == long_value, 'environment long exact value')
  call set_process_environment('HYPERFART_POSIX_ENV_TEST_14', long_value, env_status)
  call check_int(env_status, 0, 'environment long expected set status 0')
  call tokenize('sh -c ''test "$HYPERFART_POSIX_ENV_TEST_13" = "$HYPERFART_POSIX_ENV_TEST_14"''', &
                tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'environment long spawn: tokenize')
  call prepare_command(tokens, prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'environment long spawn: prepare')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'environment long spawn: child sees exact value')
  call release_command(prepared)
  call unset_process_environment('HYPERFART_POSIX_ENV_TEST_14', env_status)
  call check_int(env_status, 0, 'environment long expected unset status 0')
  call unset_process_environment('HYPERFART_POSIX_ENV_TEST_13', env_status)
  call check_int(env_status, 0, 'environment long unset final status 0')
  call get_process_environment('HYPERFART_POSIX_ENV_TEST_13', env_value, env_present)
  call check_true(.not. env_present, 'environment long absent after unset')

  ! Both commands are prepared before the environment vector is grown.
  call tokenize('sh -c ''test "$HYPERFART_POSIX_DYNAMIC" = "$HYPERFART_POSIX_EXPECT"''', &
                tokens, spawn_status, message)
  call prepare_command(tokens, prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'dynamic environment: prepare first command')
  call tokenize('sh -c ''test "${HYPERFART_POSIX_DYNAMIC+set}" = set''', &
                tokens, spawn_status, message)
  call prepare_command(tokens, prepared_second, spawn_status, message)
  call check_int(spawn_status, 0, 'dynamic environment: prepare second command')
  env_updates_ok = .true.
  do env_index = 1, 128
     write(env_name, '(A,I0)') 'HYPERFART_POSIX_GROW_', env_index
     call set_process_environment(trim(env_name), repeat('v', 64), env_status)
     if (env_status /= 0) env_updates_ok = .false.
  end do
  call check_true(env_updates_ok, 'dynamic environment: add 128 values')
  call set_process_environment('HYPERFART_POSIX_DYNAMIC', long_value, env_status)
  call check_int(env_status, 0, 'dynamic environment: set long value')
  call set_process_environment('HYPERFART_POSIX_EXPECT', long_value, env_status)
  call check_int(env_status, 0, 'dynamic environment: set expected long value')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'dynamic environment: first command sees long value')
  call run_prepared_command(prepared_second, spawn_status, message)
  call check_int(spawn_status, 0, 'dynamic environment: second command sees added value')
  call set_process_environment('HYPERFART_POSIX_DYNAMIC', 'short', env_status)
  call check_int(env_status, 0, 'dynamic environment: replace with short value')
  call set_process_environment('HYPERFART_POSIX_EXPECT', 'short', env_status)
  call check_int(env_status, 0, 'dynamic environment: set expected short value')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'dynamic environment: first command sees short value')
  call unset_process_environment('HYPERFART_POSIX_DYNAMIC', env_status)
  call check_int(env_status, 0, 'dynamic environment: unset value')
  call run_prepared_command(prepared_second, spawn_status, message)
  call check_int(spawn_status, 1, 'dynamic environment: second command sees unset value')
  call release_command(prepared)
  call release_command(prepared_second)

  ! Randomized offset is present on each launch and restored in the parent.
  call set_process_environment('HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET', &
                               'parent-sentinel', env_status)
  call check_int(env_status, 0, 'offset: set parent sentinel')
  call tokenize("sh -c 'v=$HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET; " // &
                "case ""$v"" in *[!X]*) exit 9;; esac; test ${#v} -lt 4096'", &
                tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'offset: tokenize offset check')
  call prepare_command(tokens, prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'offset: prepare offset check')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'offset: child sees X-only offset under 4096')
  call get_process_environment('HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET', &
                               restore_value, restore_present)
  call check_true(restore_present, 'offset: parent sentinel still present')
  call check_true(restore_value == 'parent-sentinel', &
                  'offset: parent sentinel value restored')
  call unset_process_environment('HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET', env_status)
  call check_int(env_status, 0, 'offset: unset parent value')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'offset: child sees offset with parent unset')
  call get_process_environment('HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET', &
                               restore_value, restore_present)
  call check_true(.not. restore_present, 'offset: parent stays unset after launch')
  call release_command(prepared)

  ! Per-launch input reopen and output file truncation.
  input_path = temp_path('posix-input.txt')
  output_path = temp_path('posix-output.txt')
  open(newunit=env_index, file=input_path, status='replace', action='write', &
       iostat=env_status)
  call check_int(env_status, 0, 'policy: create input file')
  write(env_index, '(A)') 'POSIX-INPUT'
  close(env_index)
  call tokenize('cat', tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'policy: tokenize cat')
  call prepare_command(tokens, prepared, spawn_status, message, &
                       child_input_file, input_path, child_output_file, output_path)
  call check_int(spawn_status, 0, 'policy: prepare cat with file policies')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'policy: file run 1 exits 0')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'policy: file run 2 exits 0')
  call read_text_file(output_path, file_text, env_updates_ok)
  call check_true(env_updates_ok, 'policy: output file readable')
  call check_true(file_text == 'POSIX-INPUT' // achar(10), &
                  'policy: each launch reopened input and truncated output')
  call release_command(prepared)

  ! Pipe output is drained before wait4 even for a large payload.
  call tokenize("sh -c 'yes x | head -c 200000'", tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'policy: tokenize large pipe writer')
  call prepare_command(tokens, prepared, spawn_status, message, &
                       child_input_null, '', child_output_pipe, '')
  call check_int(spawn_status, 0, 'policy: prepare large pipe writer')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'policy: pipe drains large payload')
  call release_command(prepared)

  ! File-open failure is reported as an I/O launch failure (status 2).
  call tokenize('true', tokens, spawn_status, message)
  call prepare_command(tokens, prepared, spawn_status, message, &
                       child_input_null, '', child_output_file, &
                       '/nonexistent-hyperfart-dir/out.txt')
  call check_int(spawn_status, 0, 'policy: prepare output-open failure command')
  call run_prepared_command(prepared, spawn_status, message)
  call check_int(spawn_status, 2, 'policy: output open failure status 2')
  call check_true(index(message, 'No such file or directory (os error 2)') > 0, &
                  'policy: output open failure os error message')
  call release_command(prepared)

  call remove_path(input_path)
  call remove_path(output_path)

  call tokenize('sleep 0.2', tokens, spawn_status, message)
  call check_int(spawn_status, 0, 'EINTR: tokenize sleep 0.2')
  call prepare_command(tokens, prepared, spawn_status, message)
  call check_int(spawn_status, 0, 'EINTR: prepare sleep 0.2')
  alarm_count = 0_c_int
  previous_handler = c_signal(sigalrm, c_funloc(alarm_handler))
  rc_sigint = c_siginterrupt(sigalrm, 1_c_int)
  call check_int(int(rc_sigint), 0, 'EINTR: siginterrupt clears SA_RESTART')
  t1 = monotonic_seconds(ok)
  call check_true(ok, 'EINTR: monotonic_seconds before wait succeeds')
  rc_sigint = c_ualarm(20000_c_int, 20000_c_int)
  call run_prepared_command(prepared, spawn_status, message, &
                            user_seconds=ein_user, system_seconds=ein_system, &
                            max_rss_bytes=ein_rss)
  rc_sigint = c_ualarm(0_c_int, 0_c_int)
  t2 = monotonic_seconds(ok)
  call check_true(ok, 'EINTR: monotonic_seconds after wait succeeds')
  elapsed = t2 - t1
  previous_handler = c_signal(sigalrm, c_null_funptr)
  call release_command(prepared)
  call check_int(spawn_status, 0, 'EINTR: prepared sleep 0.2 exits 0')
  call check_true(len(message) == 0, 'EINTR: prepared sleep 0.2 message empty')
  call check_true(alarm_count >= 1_c_int, 'EINTR: alarm handler invoked at least once')
  call check_true(elapsed >= 0.15_real64, 'EINTR: elapsed at least 0.15 s')
  call check_true(ein_user >= 0.0_real64, 'EINTR: wait4 user time non-negative')
  call check_true(ein_system >= 0.0_real64, 'EINTR: wait4 system time non-negative')
  call check_true(ein_rss > 0.0_real64, 'EINTR: wait4 max rss positive')

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, ' posix assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') 'passed: posix layer'

contains

  function temp_path(name) result(path)
    character(len=*), intent(in) :: name
    character(len=:), allocatable :: path
    character(len=256) :: tmpdir
    integer :: length, status

    call get_environment_variable('TMPDIR', tmpdir, length=length, status=status)
    if (status == 0 .and. length > 0) then
       path = tmpdir(1:length) // '/hyperfart-' // name
    else
       path = '/tmp/hyperfart-' // name
    end if
  end function temp_path

  subroutine read_text_file(path, text, ok)
    character(len=*), intent(in) :: path
    character(len=:), allocatable, intent(out) :: text
    logical, intent(out) :: ok
    integer :: unit_number, ios
    integer(int64) :: file_size

    text = ''
    ok = .false.
    open(newunit=unit_number, file=path, status='old', action='read', &
         access='stream', form='unformatted', iostat=ios)
    if (ios /= 0) return
    inquire(unit=unit_number, size=file_size)
    if (file_size < 0_int64) then
       close(unit_number)
       return
    end if
    if (allocated(text)) deallocate(text)
    allocate(character(len=int(file_size)) :: text)
    if (file_size > 0_int64) then
       read(unit_number, iostat=ios) text
       if (ios /= 0) then
          close(unit_number)
          text = ''
          return
       end if
    end if
    close(unit_number, iostat=ios)
    if (ios /= 0) then
       text = ''
       return
    end if
    ok = .true.
  end subroutine read_text_file

  subroutine remove_path(path)
    character(len=*), intent(in) :: path
    integer :: unit_number, ios

    open(newunit=unit_number, file=path, status='old', iostat=ios)
    if (ios == 0) close(unit_number, status='delete', iostat=ios)
  end subroutine remove_path

  subroutine check_c_string(text, label)
    character(len=*), intent(in) :: text, label
    integer :: i, n
    logical :: bytes_match, null_only_at_end

    call to_c_string(text, c_buffer)
    n = len(text)
    bytes_match = allocated(c_buffer)
    if (bytes_match) bytes_match = size(c_buffer) == n + 1
    null_only_at_end = .false.
    if (bytes_match) then
       null_only_at_end = c_buffer(n + 1) == c_null_char
       do i = 1, n
          if (c_buffer(i) /= text(i:i)) bytes_match = .false.
          if (c_buffer(i) == c_null_char) null_only_at_end = .false.
       end do
    end if
    call check_true(bytes_match, label // ': exact length and bytes')
    call check_true(null_only_at_end, label // ': null only at final element')
  end subroutine check_c_string

  subroutine check_int(actual, expected, label)
    integer, intent(in) :: actual, expected
    character(len=*), intent(in) :: label
    if (actual == expected) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,I0,A,I0)') 'FAIL: ', label, &
             ' actual=', actual, ' expected=', expected
       failures = failures + 1
    end if
  end subroutine check_int

  subroutine check_true(condition, label)
    logical, intent(in) :: condition
    character(len=*), intent(in) :: label
    if (condition) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A)') 'FAIL: ', label
       failures = failures + 1
    end if
  end subroutine check_true

end program test_posix
