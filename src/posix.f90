module posix_mod
  use, intrinsic :: iso_c_binding
  use, intrinsic :: iso_fortran_env, only: real64, int64, output_unit, error_unit
  use tokenizer_mod, only: string_t
  use os_bindings, only: timespec_t, timeval_t, rusage_t, clock_monotonic, errno_eintr, rss_scale, &
                         c_errno_location, environment_address, platform_kind
  implicit none
  private
  public :: timespec_t, monotonic_seconds, prepared_command_t, prepare_command, &
            run_prepared_command, release_command, spawn_command, &
            decode_wait_status, terminate_process, get_process_environment, &
            set_process_environment, unset_process_environment, platform_kind, &
            stdout_is_tty, stdout_width, stderr_is_tty, stderr_width, &
            write_stderr, progress_timer_install, progress_timer_uninstall, &
            set_progress_tick_hook, clear_progress_tick_hook, &
            progress_tick_callback, to_c_string, errno_text, current_errno, &
            path_exists, c_time, c_fopen, c_fclose, c_fwrite, c_fflush

  integer(c_int), parameter :: wait_options = 0_c_int
  integer(c_int), parameter :: progress_tick_interval_us = 80000_c_int

  abstract interface
    subroutine progress_tick_callback()
    end subroutine progress_tick_callback
  end interface

  procedure(progress_tick_callback), pointer, save :: progress_tick_hook => null()

  type :: prepared_command_t
    character(kind=c_char), pointer :: buffer(:) => null()
    type(c_ptr), allocatable :: cargv(:)
    type(c_ptr) :: program = c_null_ptr
    type(c_ptr) :: environ_address = c_null_ptr
    integer :: input_kind = 0
    integer :: output_kind = 0
    character(len=:), allocatable :: input_path
    character(len=:), allocatable :: output_path
  end type prepared_command_t

  interface
    function c_child_io_create(handle, input_kind, input_path, output_kind, output_path) &
         bind(c, name="hyperfart_child_io_create") result(rc)
      import :: c_ptr, c_int, c_char
      type(c_ptr), intent(out) :: handle
      integer(c_int), value :: input_kind, output_kind
      character(kind=c_char), intent(in) :: input_path(*), output_path(*)
      integer(c_int) :: rc
    end function c_child_io_create

    function c_child_io_actions(handle) bind(c, name="hyperfart_child_io_actions") result(ptr)
      import :: c_ptr
      type(c_ptr), value :: handle
      type(c_ptr) :: ptr
    end function c_child_io_actions

    function c_child_io_read_fd(handle) bind(c, name="hyperfart_child_io_read_fd") result(fd)
      import :: c_ptr, c_int
      type(c_ptr), value :: handle
      integer(c_int) :: fd
    end function c_child_io_read_fd

    subroutine c_child_io_after_spawn(handle, spawn_rc) &
         bind(c, name="hyperfart_child_io_after_spawn")
      import :: c_ptr, c_int
      type(c_ptr), value :: handle
      integer(c_int), value :: spawn_rc
    end subroutine c_child_io_after_spawn

    function c_child_io_drain(handle) bind(c, name="hyperfart_child_io_drain") result(rc)
      import :: c_ptr, c_int
      type(c_ptr), value :: handle
      integer(c_int) :: rc
    end function c_child_io_drain

    subroutine c_child_io_destroy(handle) bind(c, name="hyperfart_child_io_destroy")
      import :: c_ptr
      type(c_ptr), value :: handle
    end subroutine c_child_io_destroy

    function c_stdout_is_tty() bind(c, name="hyperfart_stdout_is_tty") result(rc)
      import :: c_int
      integer(c_int) :: rc
    end function c_stdout_is_tty

    function c_stdout_width(width) bind(c, name="hyperfart_stdout_width") result(rc)
      import :: c_int
      integer(c_int), intent(out) :: width
      integer(c_int) :: rc
    end function c_stdout_width

    function c_stderr_is_tty() bind(c, name="hyperfart_stderr_is_tty") result(rc)
      import :: c_int
      integer(c_int) :: rc
    end function c_stderr_is_tty

    function c_stderr_width(width) bind(c, name="hyperfart_stderr_width") result(rc)
      import :: c_int
      integer(c_int), intent(out) :: width
      integer(c_int) :: rc
    end function c_stderr_width

    function c_stderr_write(buffer, length) bind(c, name="hyperfart_stderr_write") result(rc)
      import :: c_char, c_size_t, c_int
      character(kind=c_char), intent(in) :: buffer(*)
      integer(c_size_t), value :: length
      integer(c_int) :: rc
    end function c_stderr_write

    function c_progress_timer_install() bind(c, name="hyperfart_progress_timer_install") result(rc)
      import :: c_int
      integer(c_int) :: rc
    end function c_progress_timer_install

    subroutine c_progress_timer_uninstall() bind(c, name="hyperfart_progress_timer_uninstall")
    end subroutine c_progress_timer_uninstall

    function c_progress_timer_arm(interval_us) bind(c, name="hyperfart_progress_timer_arm") result(rc)
      import :: c_int
      integer(c_int), value :: interval_us
      integer(c_int) :: rc
    end function c_progress_timer_arm

    subroutine c_progress_timer_disarm() bind(c, name="hyperfart_progress_timer_disarm")
    end subroutine c_progress_timer_disarm

    function c_progress_timer_take_alarm() bind(c, name="hyperfart_progress_timer_take_alarm") result(rc)
      import :: c_int
      integer(c_int) :: rc
    end function c_progress_timer_take_alarm

    function c_random_offset_length(length) bind(c, name="hyperfart_random_offset_length") result(rc)
      import :: c_int
      integer(c_int), intent(out) :: length
      integer(c_int) :: rc
    end function c_random_offset_length

    function c_clock_gettime(clk_id, tp) bind(c, name="clock_gettime") result(rc)
      import :: c_int, timespec_t
      integer(c_int), value :: clk_id
      type(timespec_t), intent(out) :: tp
      integer(c_int) :: rc
    end function c_clock_gettime

    function c_posix_spawnp(pid, file, file_actions, attrp, argv, envp) bind(c, name="posix_spawnp") result(rc)
      import :: c_int, c_ptr
      integer(c_int), intent(out) :: pid
      type(c_ptr), value :: file
      type(c_ptr), value :: file_actions
      type(c_ptr), value :: attrp
      type(c_ptr), intent(in) :: argv(*)
      type(c_ptr), value :: envp
      integer(c_int) :: rc
    end function c_posix_spawnp

    function c_wait4(pid, status, options, usage) bind(c, name="wait4") result(rc)
      import :: c_int, rusage_t
      integer(c_int), value :: pid
      integer(c_int), intent(out) :: status
      integer(c_int), value :: options
      type(rusage_t), intent(out) :: usage
      integer(c_int) :: rc
    end function c_wait4

    subroutine c_exit_process(code) bind(c, name="exit")
      import :: c_int
      integer(c_int), value :: code
    end subroutine c_exit_process

    function c_getenv(name) bind(c, name="getenv") result(value)
      import :: c_char, c_ptr
      character(kind=c_char), intent(in) :: name(*)
      type(c_ptr) :: value
    end function c_getenv

    function c_setenv(name, value, overwrite) bind(c, name="setenv") result(rc)
      import :: c_char, c_int
      character(kind=c_char), intent(in) :: name(*)
      character(kind=c_char), intent(in) :: value(*)
      integer(c_int), value :: overwrite
      integer(c_int) :: rc
    end function c_setenv

    function c_unsetenv(name) bind(c, name="unsetenv") result(rc)
      import :: c_char, c_int
      character(kind=c_char), intent(in) :: name(*)
      integer(c_int) :: rc
    end function c_unsetenv

    function c_access(path, mode) bind(c, name="access") result(rc)
      import :: c_char, c_int
      character(kind=c_char), intent(in) :: path(*)
      integer(c_int), value :: mode
      integer(c_int) :: rc
    end function c_access

    function c_memcpy(dest, src, count) bind(c, name="memcpy") result(res)
      import :: c_ptr, c_size_t
      type(c_ptr), value :: dest, src
      integer(c_size_t), value :: count
      type(c_ptr) :: res
    end function c_memcpy

    function c_time(tloc) bind(c, name="time") result(t)
      import :: c_ptr, c_long
      type(c_ptr), value :: tloc
      integer(c_long) :: t
    end function c_time

    function c_fopen(path, mode) bind(c, name="fopen") result(stream)
      import :: c_char, c_ptr
      character(kind=c_char), intent(in) :: path(*)
      character(kind=c_char), intent(in) :: mode(*)
      type(c_ptr) :: stream
    end function c_fopen

    function c_fclose(stream) bind(c, name="fclose") result(rc)
      import :: c_int, c_ptr
      type(c_ptr), value :: stream
      integer(c_int) :: rc
    end function c_fclose

    function c_fwrite(ptr, size, nmemb, stream) bind(c, name="fwrite") result(written)
      import :: c_char, c_ptr, c_size_t
      character(kind=c_char), intent(in) :: ptr(*)
      integer(c_size_t), value :: size, nmemb
      type(c_ptr), value :: stream
      integer(c_size_t) :: written
    end function c_fwrite

    function c_fflush(stream) bind(c, name="fflush") result(rc)
      import :: c_int, c_ptr
      type(c_ptr), value :: stream
      integer(c_int) :: rc
    end function c_fflush

    function c_strlen(text) bind(c, name="strlen") result(length)
      import :: c_ptr, c_size_t
      type(c_ptr), value :: text
      integer(c_size_t) :: length
    end function c_strlen

    function c_strerror(errnum) bind(c, name="strerror") result(text)
      import :: c_int, c_ptr
      integer(c_int), value :: errnum
      type(c_ptr) :: text
    end function c_strerror

    function c_counters_begin() bind(c, name="hyperfart_counters_begin") result(handle)
      import :: c_ptr
      type(c_ptr) :: handle
    end function c_counters_begin

    subroutine c_counters_before_reap(pid, values, present) &
         bind(c, name="hyperfart_counters_before_reap")
      import :: c_int, c_int64_t
      integer(c_int), value :: pid
      integer(c_int64_t), intent(out) :: values(5)
      integer(c_int), intent(out) :: present(5)
    end subroutine c_counters_before_reap

    subroutine c_counters_finish(handle, values, present) &
         bind(c, name="hyperfart_counters_finish")
      import :: c_ptr, c_int, c_int64_t
      type(c_ptr), value :: handle
      integer(c_int64_t), intent(out) :: values(5)
      integer(c_int), intent(out) :: present(5)
    end subroutine c_counters_finish

    subroutine c_counters_abort(handle) bind(c, name="hyperfart_counters_abort")
      import :: c_ptr
      type(c_ptr), value :: handle
    end subroutine c_counters_abort
  end interface

contains

  function stdout_is_tty() result(tty)
    logical :: tty
    integer(c_int) :: rc

    rc = c_stdout_is_tty()
    tty = rc /= 0_c_int
  end function stdout_is_tty

  function stdout_width(ok) result(width)
    integer :: width
    logical, intent(out) :: ok
    integer(c_int) :: raw_width, rc

    raw_width = 0_c_int
    rc = c_stdout_width(raw_width)
    ok = rc /= 0_c_int
    width = int(raw_width)
  end function stdout_width

  function stderr_is_tty() result(tty)
    logical :: tty
    integer(c_int) :: rc

    rc = c_stderr_is_tty()
    tty = rc /= 0_c_int
  end function stderr_is_tty

  function stderr_width(ok) result(width)
    integer :: width
    logical, intent(out) :: ok
    integer(c_int) :: raw_width, rc

    raw_width = 0_c_int
    rc = c_stderr_width(raw_width)
    ok = rc /= 0_c_int
    width = int(raw_width)
  end function stderr_width

  subroutine write_stderr(text)
    character(len=*), intent(in) :: text
    integer(c_int) :: rc

    if (len(text) == 0) return
    rc = c_stderr_write(text, int(len(text), c_size_t))
  end subroutine write_stderr

  function progress_timer_install() result(status_code)
    integer :: status_code
    integer(c_int) :: rc

    rc = c_progress_timer_install()
    status_code = int(rc)
  end function progress_timer_install

  subroutine progress_timer_uninstall()
    call c_progress_timer_uninstall()
  end subroutine progress_timer_uninstall

  subroutine set_progress_tick_hook(handler)
    procedure(progress_tick_callback), pointer, intent(in) :: handler
    progress_tick_hook => handler
  end subroutine set_progress_tick_hook

  subroutine clear_progress_tick_hook()
    nullify(progress_tick_hook)
  end subroutine clear_progress_tick_hook

  function monotonic_seconds(ok) result(seconds)
    real(real64) :: seconds
    logical, intent(out) :: ok
    type(timespec_t) :: ts
    integer(c_int) :: rc

    rc = c_clock_gettime(clock_monotonic, ts)
    if (rc /= 0_c_int) then
       ok = .false.
       seconds = 0.0_real64
       return
    end if
    ok = .true.
    seconds = real(ts%tv_sec, real64) + real(ts%tv_nsec, real64) * 1.0e-9_real64
  end function monotonic_seconds

  function current_errno() result(err)
    integer :: err
    type(c_ptr) :: ptr
    integer(c_int), pointer :: err_value

    ptr = c_errno_location()
    call c_f_pointer(ptr, err_value)
    err = int(err_value)
  end function current_errno

  subroutine to_c_string(text, buffer)
    character(len=*), intent(in), target :: text
    character(kind=c_char), allocatable, intent(out), target :: buffer(:)
    type(c_ptr) :: copied
    integer :: n

    n = len(text)
    allocate(buffer(n + 1))
    if (n > 0) then
       copied = c_memcpy(c_loc(buffer(1)), c_loc(text), int(n, c_size_t))
    end if
    buffer(n + 1) = c_null_char
  end subroutine to_c_string

  function path_exists(path) result(exists)
    character(len=*), intent(in) :: path
    logical :: exists
    character(kind=c_char), allocatable :: c_path(:)
    integer(c_int) :: rc

    call to_c_string(path, c_path)
    rc = c_access(c_path, 0_c_int)
    exists = rc == 0_c_int
  end function path_exists

  function errno_text(err) result(text)
    integer, intent(in) :: err
    character(len=:), allocatable :: text
    type(c_ptr) :: ptr
    character(kind=c_char), pointer :: chars(:)
    integer(c_size_t) :: length
    integer :: i, n

    ptr = c_strerror(int(err, c_int))
    if (.not. c_associated(ptr)) then
       text = 'Unknown error'
       return
    end if
    length = c_strlen(ptr)
    n = int(length)
    if (n == 0) then
       text = ''
       return
    end if
    call c_f_pointer(ptr, chars, [n])
    allocate(character(len=n) :: text)
    do i = 1, n
       text(i:i) = chars(i)
    end do
  end function errno_text

  subroutine get_process_environment(name, value, present)
    character(len=*), intent(in) :: name
    character(len=:), allocatable, intent(out) :: value
    logical, intent(out) :: present

    character(kind=c_char), allocatable :: c_name(:)
    type(c_ptr) :: ptr
    character(kind=c_char), pointer :: c_value(:)
    integer(c_size_t) :: length
    integer :: i, n

    value = ''
    present = .false.
    call to_c_string(name, c_name)
    ptr = c_getenv(c_name)
    if (.not. c_associated(ptr)) return
    present = .true.
    length = c_strlen(ptr)
    n = int(length)
    if (n == 0) return
    call c_f_pointer(ptr, c_value, [n])
    deallocate(value)
    allocate(character(len=n) :: value)
    do i = 1, n
       value(i:i) = c_value(i)
    end do
  end subroutine get_process_environment

  subroutine set_process_environment(name, value, status_code)
    character(len=*), intent(in) :: name, value
    integer, intent(out) :: status_code

    character(kind=c_char), allocatable :: c_name(:), c_value(:)
    integer(c_int) :: rc

    call to_c_string(name, c_name)
    call to_c_string(value, c_value)
    rc = c_setenv(c_name, c_value, 1_c_int)
    if (rc == 0_c_int) then
       status_code = 0
    else
       status_code = 1
    end if
  end subroutine set_process_environment

  subroutine unset_process_environment(name, status_code)
    character(len=*), intent(in) :: name
    integer, intent(out) :: status_code

    character(kind=c_char), allocatable :: c_name(:)
    integer(c_int) :: rc

    call to_c_string(name, c_name)
    rc = c_unsetenv(c_name)
    if (rc == 0_c_int) then
       status_code = 0
    else
       status_code = 1
    end if
  end subroutine unset_process_environment

  subroutine prepare_command(argv, prepared, status_code, message, &
                             input_kind, input_path, output_kind, output_path)
    type(string_t), intent(in) :: argv(:)
    type(prepared_command_t), intent(inout) :: prepared
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    integer, intent(in), optional :: input_kind, output_kind
    character(len=*), intent(in), optional :: input_path, output_path

    type(c_ptr) :: environ_address
    integer :: n, i, j, total_length, offset

    call release_command(prepared)
    status_code = 1
    message = ''
    n = size(argv)
    if (n < 1) then
       message = 'empty command'
       return
    end if

    total_length = 0
    do i = 1, n
       total_length = total_length + len(argv(i)%s) + 1
    end do
    allocate(prepared%buffer(total_length))
    allocate(prepared%cargv(n + 1))

    offset = 0
    do i = 1, n
       prepared%cargv(i) = c_loc(prepared%buffer(offset + 1))
       do j = 1, len(argv(i)%s)
          prepared%buffer(offset + j) = argv(i)%s(j:j)
       end do
       offset = offset + len(argv(i)%s)
       prepared%buffer(offset + 1) = c_null_char
       offset = offset + 1
    end do
    prepared%cargv(n + 1) = c_null_ptr
    prepared%program = prepared%cargv(1)

    environ_address = environment_address()
    if (.not. c_associated(environ_address)) then
       status_code = 1
       message = 'cannot resolve environ symbol'
       call release_command(prepared)
       return
    end if
    ! The environment vector can move after setenv; retain its address, not its value.
    prepared%environ_address = environ_address

    prepared%input_kind = 0
    prepared%output_kind = 0
    if (present(input_kind)) prepared%input_kind = input_kind
    if (present(output_kind)) prepared%output_kind = output_kind
    if (present(input_path)) then
       allocate(character(len=len(input_path)) :: prepared%input_path)
       prepared%input_path = input_path
    end if
    if (present(output_path)) then
       allocate(character(len=len(output_path)) :: prepared%output_path)
       prepared%output_path = output_path
    end if
    status_code = 0
  end subroutine prepare_command

  subroutine run_prepared_command(prepared, status_code, message, child_exit_code, &
                                  child_status_valid, user_seconds, system_seconds, &
                                  max_rss_bytes, child_signaled, collect_counters, &
                                  counter_values, counter_present)
    type(prepared_command_t), intent(in) :: prepared
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    integer, intent(out), optional :: child_exit_code
    logical, intent(out), optional :: child_status_valid
    real(real64), intent(out), optional :: user_seconds, system_seconds, max_rss_bytes
    logical, intent(out), optional :: child_signaled
    logical, intent(in), optional :: collect_counters
    integer(int64), intent(out), optional :: counter_values(:)
    logical, intent(out), optional :: counter_present(:)

    character(len=32) :: number_buffer
    integer(c_int) :: pid, wait_status, rc, wait_errno, io_rc
    logical :: exited, signaled, collect_flag, timer_armed
    integer :: exit_code, term_signal, restore_status, offset_length
    integer :: counter_index, counter_limit
    integer(c_int64_t) :: raw_counter_values(5)
    integer(c_int) :: raw_counter_present(5)
    type(rusage_t) :: usage
    type(c_ptr), pointer :: envp_ptr
    type(c_ptr) :: handle, actions_ptr, counter_handle
    character(kind=c_char), allocatable :: c_input_path(:), c_output_path(:)
    character(len=:), allocatable :: old_offset, new_offset
    logical :: offset_present

    status_code = 1
    message = ''
    if (present(child_status_valid)) child_status_valid = .false.
    if (present(child_exit_code)) child_exit_code = 0
    if (present(child_signaled)) child_signaled = .false.
    if (present(user_seconds)) user_seconds = 0.0_real64
    if (present(system_seconds)) system_seconds = 0.0_real64
    if (present(max_rss_bytes)) max_rss_bytes = 0.0_real64
    if (present(counter_values)) then
       if (size(counter_values) > 0) counter_values = 0_int64
    end if
    if (present(counter_present)) then
       if (size(counter_present) > 0) counter_present = .false.
    end if
    collect_flag = .false.
    if (present(collect_counters)) collect_flag = collect_counters
    raw_counter_values = 0_c_int64_t
    raw_counter_present = 0_c_int
    if (.not. associated(prepared%buffer) .or. .not. allocated(prepared%cargv)) then
       message = 'command not prepared'
       return
    end if

    if (allocated(prepared%input_path)) then
       call to_c_string(prepared%input_path, c_input_path)
    else
       allocate(c_input_path(1))
       c_input_path(1) = c_null_char
    end if
    if (allocated(prepared%output_path)) then
       call to_c_string(prepared%output_path, c_output_path)
    else
       allocate(c_output_path(1))
       c_output_path(1) = c_null_char
    end if

    handle = c_null_ptr
    rc = c_child_io_create(handle, int(prepared%input_kind, c_int), c_input_path, &
                           int(prepared%output_kind, c_int), c_output_path)
    if (rc /= 0_c_int) then
       write(number_buffer, '(I0)') int(rc)
       message = errno_text(int(rc)) // ' (os error ' // trim(number_buffer) // ')'
       status_code = 2
       return
    end if
    actions_ptr = c_child_io_actions(handle)

    call get_process_environment('HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET', &
                                 old_offset, offset_present)
    offset_length = 0
    io_rc = c_random_offset_length(offset_length)
    if (io_rc /= 0_c_int) offset_length = 0
    new_offset = repeat('X', int(offset_length))
    call set_process_environment('HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET', &
                                 new_offset, restore_status)
    if (restore_status /= 0) then
       call c_child_io_after_spawn(handle, 1_c_int)
       call c_child_io_destroy(handle)
       message = "cannot set environment variable 'HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET'"
       status_code = 1
       return
    end if

    counter_handle = c_null_ptr
    if (collect_flag) counter_handle = c_counters_begin()

    flush(output_unit)
    flush(error_unit)

    call c_f_pointer(prepared%environ_address, envp_ptr)
    pid = 0_c_int
    rc = c_posix_spawnp(pid, prepared%program, actions_ptr, c_null_ptr, &
                        prepared%cargv, envp_ptr)

    if (offset_present) then
       call set_process_environment('HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET', &
                                    old_offset, restore_status)
    else
       call unset_process_environment('HYPERFINE_RANDOMIZED_ENVIRONMENT_OFFSET', &
                                      restore_status)
    end if

    if (rc /= 0_c_int) then
       if (collect_flag) call c_counters_abort(counter_handle)
       call c_child_io_after_spawn(handle, 1_c_int)
       call c_child_io_destroy(handle)
       write(number_buffer, '(I0)') int(rc)
       message = errno_text(int(rc)) // ' (os error ' // trim(number_buffer) // ')'
       status_code = 1
       return
    end if

    call c_child_io_after_spawn(handle, 0_c_int)
    if (c_child_io_read_fd(handle) >= 0_c_int) then
       io_rc = c_child_io_drain(handle)
    end if
    call c_child_io_destroy(handle)

    if (collect_flag) call c_counters_before_reap(pid, raw_counter_values, &
                                                   raw_counter_present)

    timer_armed = .false.
    if (associated(progress_tick_hook)) then
       if (c_progress_timer_arm(progress_tick_interval_us) == 0_c_int) timer_armed = .true.
    end if
    wait_status = 0_c_int
    do
       rc = c_wait4(pid, wait_status, wait_options, usage)
       if (rc /= -1_c_int) exit
       wait_errno = current_errno()
       if (wait_errno == errno_eintr) then
          if (timer_armed) then
             if (c_progress_timer_take_alarm() /= 0_c_int) then
                if (associated(progress_tick_hook)) call progress_tick_hook()
             end if
          end if
          cycle
       end if
       exit
    end do
    if (timer_armed) call c_progress_timer_disarm()
    if (rc /= pid) then
       if (collect_flag) call c_counters_abort(counter_handle)
       message = 'wait4 failed'
       return
    end if

    if (collect_flag) then
       call c_counters_finish(counter_handle, raw_counter_values, &
                              raw_counter_present)
       if (present(counter_values)) then
          counter_limit = min(5, size(counter_values))
          do counter_index = 1, counter_limit
             counter_values(counter_index) = int(raw_counter_values(counter_index), int64)
          end do
       end if
       if (present(counter_present)) then
          counter_limit = min(5, size(counter_present))
          do counter_index = 1, counter_limit
             counter_present(counter_index) = raw_counter_present(counter_index) /= 0_c_int
          end do
       end if
    end if

    if (present(user_seconds)) user_seconds = timeval_seconds(usage%ru_utime)
    if (present(system_seconds)) system_seconds = timeval_seconds(usage%ru_stime)
    if (present(max_rss_bytes)) max_rss_bytes = real(usage%ru_maxrss, real64) * real(rss_scale, real64)

    call decode_wait_status(wait_status, exited, exit_code, signaled, term_signal)
    if (exited) then
       if (present(child_status_valid)) child_status_valid = .true.
       if (present(child_exit_code)) child_exit_code = exit_code
       if (exit_code == 0) then
          status_code = 0
          message = ''
       else
          status_code = 1
          write(number_buffer, '(I0)') exit_code
          message = 'exited with status ' // trim(number_buffer)
       end if
    else if (signaled) then
       if (present(child_status_valid)) child_status_valid = .true.
       if (present(child_exit_code)) child_exit_code = exit_code
       if (present(child_signaled)) child_signaled = .true.
       status_code = 1
       write(number_buffer, '(I0)') term_signal
       message = 'was terminated by a signal'
    else
       status_code = 1
       message = 'ended with unrecognized wait status'
    end if
  end subroutine run_prepared_command

  pure function timeval_seconds(tv) result(seconds)
    type(timeval_t), intent(in) :: tv
    real(real64) :: seconds

    seconds = real(tv%tv_sec, real64) + real(tv%tv_usec, real64) * 1.0e-6_real64
  end function timeval_seconds

  subroutine release_command(prepared)
    type(prepared_command_t), intent(inout) :: prepared

    if (associated(prepared%buffer)) deallocate(prepared%buffer)
    if (allocated(prepared%cargv)) deallocate(prepared%cargv)
    if (allocated(prepared%input_path)) deallocate(prepared%input_path)
    if (allocated(prepared%output_path)) deallocate(prepared%output_path)
    prepared%program = c_null_ptr
    prepared%environ_address = c_null_ptr
    prepared%input_kind = 0
    prepared%output_kind = 0
  end subroutine release_command

  subroutine spawn_command(argv, status_code, message)
    type(string_t), intent(in) :: argv(:)
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    type(prepared_command_t) :: prepared

    call prepare_command(argv, prepared, status_code, message)
    if (status_code /= 0) return
    call run_prepared_command(prepared, status_code, message)
    call release_command(prepared)
  end subroutine spawn_command

  subroutine decode_wait_status(wait_status, exited, exit_code, signaled, term_signal)
    integer(c_int), intent(in) :: wait_status
    logical, intent(out) :: exited, signaled
    integer, intent(out) :: exit_code, term_signal
    integer(c_int) :: sig

    sig = iand(wait_status, 127_c_int)
    if (sig == 0_c_int) then
       exited = .true.
       signaled = .false.
       exit_code = int(iand(ishft(wait_status, -8), 255_c_int))
       term_signal = 0
    else if (sig /= 127_c_int) then
       exited = .false.
       signaled = .true.
       exit_code = 128 + int(sig)
       term_signal = int(sig)
    else
       exited = .false.
       signaled = .false.
       exit_code = -1
       term_signal = 0
    end if
  end subroutine decode_wait_status

  subroutine terminate_process(code)
    integer, intent(in) :: code
    call c_exit_process(int(code, c_int))
  end subroutine terminate_process

end module posix_mod
