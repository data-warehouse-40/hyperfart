module mcp_bench_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  use, intrinsic :: iso_c_binding, only: c_int, c_long, c_double, c_ptr, &
       c_char, c_size_t, c_loc, c_f_pointer, c_associated, c_null_char, &
       c_null_ptr
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use mcp_json_mod, only: json_document, json_number, json_string, &
       json_object, json_array, json_parse, json_object_index, &
       json_child_count, json_quote, json_compact
  implicit none
  private

  character(len=*), parameter, public :: mcp_benchmark_result_uri = &
       'hyperfart://result/benchmark/v1'
  character(len=*), parameter, public :: mcp_benchmark_embedded_only_message = &
       'benchmark result artifacts are embedded in tool results only and ' // &
       'cannot be recomputed statelessly'
  integer, parameter :: max_command_bytes = 4096
  integer, parameter :: max_lifecycle_bytes = 2048
  integer, parameter :: max_shell_bytes = 2048
  integer, parameter :: max_env_bytes = 4096
  integer, parameter :: max_metrics_bytes = 1024
  integer, parameter :: max_ignore_failure_bytes = 256
  integer, parameter :: max_command_name_bytes = 1024
  integer, parameter :: default_timeout_seconds = 30
  integer(c_int), parameter :: mcp_bench_stdout_limit = 4194304_c_int
  integer(c_int), parameter :: mcp_bench_stderr_limit = 65536_c_int
  integer, parameter :: max_parameters = 4
  integer, parameter :: max_parameter_values = 100
  integer, parameter :: max_parameter_name = 64
  integer, parameter :: max_parameter_value = 256
  integer, parameter :: max_parameter_bound = 64

  type :: bench_string_t
     character(len=:), allocatable :: text
  end type bench_string_t

  type :: benchmark_parameter_t
     logical :: present = .false.
     logical :: is_range = .false.
     logical :: has_step = .false.
     character(len=:), allocatable :: name
     type(bench_string_t), allocatable :: values(:)
     character(len=:), allocatable :: encoded_values
     character(len=:), allocatable :: min_text
     character(len=:), allocatable :: max_text
     character(len=:), allocatable :: step_text
  end type benchmark_parameter_t

  type :: load_sample_t
     logical :: valid = .false.
     real(real64) :: load1 = 0.0_real64
     real(real64) :: load5 = 0.0_real64
     real(real64) :: load15 = 0.0_real64
     integer(int64) :: running = 0_int64
     integer(int64) :: total = 0_int64
     integer(int64) :: last_pid = 0_int64
  end type load_sample_t

  interface
     function c_bench_lock_acquire(path_out, path_out_size, err_no) &
          bind(c, name='hyperfart_mcp_bench_lock_acquire') result(fd)
       import :: c_char, c_size_t, c_int
       character(kind=c_char), intent(out) :: path_out(*)
       integer(c_size_t), value :: path_out_size
       integer(c_int), intent(out) :: err_no
       integer(c_int) :: fd
     end function c_bench_lock_acquire

     subroutine c_bench_lock_release(fd) &
          bind(c, name='hyperfart_mcp_bench_lock_release')
       import :: c_int
       integer(c_int), value :: fd
     end subroutine c_bench_lock_release

     function c_read_loadavg(load1, load5, load15, running, total, last_pid) &
          bind(c, name='hyperfart_mcp_read_loadavg') result(rc)
       import :: c_double, c_long, c_int
       real(c_double), intent(out) :: load1, load5, load15
       integer(c_long), intent(out) :: running, total, last_pid
       integer(c_int) :: rc
     end function c_read_loadavg

     function c_bench_run(exe, use_path, runs, warmup, has_shell, shell, &
          has_env, env, has_metrics, metrics, list_count, &
          list_name1, list_values1, list_name2, list_values2, &
          list_name3, list_values3, list_name4, list_values4, &
          has_range, range_name, range_min, range_max, has_range_step, &
          range_step, has_ignore_failure, ignore_failure, &
          has_command_name, command_name, has_prepare, prepare, &
          has_setup, setup, has_conclude, conclude, has_cleanup, cleanup, &
          command, timeout_seconds, stdout_ptr, stdout_len, stderr_ptr, &
          stderr_len, elapsed_seconds, child_exit_code, term_signal, err_no) &
          bind(c, name='hyperfart_mcp_bench_run') result(status)
       import :: c_ptr, c_int, c_double, c_size_t
       type(c_ptr), value :: exe
       integer(c_int), value :: use_path
       type(c_ptr), value :: runs, warmup
       integer(c_int), value :: has_shell
       type(c_ptr), value :: shell
       integer(c_int), value :: has_env
       type(c_ptr), value :: env
       integer(c_int), value :: has_metrics
       type(c_ptr), value :: metrics
       integer(c_int), value :: list_count
       type(c_ptr), value :: list_name1, list_values1
       type(c_ptr), value :: list_name2, list_values2
       type(c_ptr), value :: list_name3, list_values3
       type(c_ptr), value :: list_name4, list_values4
       integer(c_int), value :: has_range
       type(c_ptr), value :: range_name, range_min, range_max
       integer(c_int), value :: has_range_step
       type(c_ptr), value :: range_step
       integer(c_int), value :: has_ignore_failure
       type(c_ptr), value :: ignore_failure
       integer(c_int), value :: has_command_name
       type(c_ptr), value :: command_name
       integer(c_int), value :: has_prepare
       type(c_ptr), value :: prepare
       integer(c_int), value :: has_setup
       type(c_ptr), value :: setup
       integer(c_int), value :: has_conclude
       type(c_ptr), value :: conclude
       integer(c_int), value :: has_cleanup
       type(c_ptr), value :: cleanup
       type(c_ptr), value :: command
       real(c_double), value :: timeout_seconds
       type(c_ptr), intent(out) :: stdout_ptr, stderr_ptr
       integer(c_size_t), intent(out) :: stdout_len, stderr_len
       real(c_double), intent(out) :: elapsed_seconds
       integer(c_int), intent(out) :: child_exit_code, term_signal, err_no
       integer(c_int) :: status
     end function c_bench_run

     subroutine c_free(pointer) bind(c, name='free')
       import :: c_ptr
       type(c_ptr), value :: pointer
     end subroutine c_free

     function c_strerror(errnum) bind(c, name='strerror') result(text)
       import :: c_int, c_ptr
       integer(c_int), value :: errnum
       type(c_ptr) :: text
     end function c_strerror

     function c_strlen(text) bind(c, name='strlen') result(length)
       import :: c_ptr, c_size_t
       type(c_ptr), value :: text
       integer(c_size_t) :: length
     end function c_strlen
  end interface

  public :: benchmark_result_schema_text, benchmark_tool_json, &
            benchmark_tool_result

contains

  function benchmark_tool_json() result(text)
    character(len=:), allocatable :: text
    character(len=:), allocatable :: output_schema, description

    output_schema = benchmark_result_schema_compact()
    description = 'Run one command through the sibling bin/hyperfart in ' // &
         'direct mode by default, with explicit runs and warmup, a host ' // &
         'benchmark mutex, a bounded wall timeout, host-load capture, and a ' // &
         'schema-2 export artifact. Optional shell, env, and metrics ' // &
         'strings pass through verbatim as hyperfart --shell, --env, and ' // &
         '--metrics options; shell selects a hyperfart shell mode, env ' // &
         'supplies space-separated shell-style-quoted NAME=VALUE overrides ' // &
         'without shell expansion, and metrics selects the metric preset ' // &
         'or list and sets the export primary metric. Optional parameters ' // &
         'defines up to four list parameters or one range parameter passed ' // &
         'to hyperfart as -L, -P, and -D options in the same single ' // &
         'invocation, yielding one export result per parameter combination ' // &
         'and a metadata echo. Optional ignoreFailure and commandName ' // &
         'strings pass through verbatim as hyperfart --ignore-failure and ' // &
         '--command-name options; ignoreFailure accepts "all-non-zero" or a ' // &
         'comma-separated decimal exit-code list, and commandName sets the ' // &
         'base display name with optional {name} parameter placeholders. ' // &
         'Lifecycle options are ' // &
         'passed to hyperfart, whose CLI runs them through sh; commands with ' // &
         'unquoted shell syntax are rejected by hyperfart''s direct-mode ' // &
         'guard when no shell is selected. The exported JSON includes all ' // &
         'collected metrics and uses time_wall_clock as primary metric ' // &
         'unless metrics selects another; use summarize or compare with ' // &
         'metric to analyze another metric.'
    text = '{"name":"benchmark","title":"Benchmark command",' // &
         '"description":' // json_quote(description) // ',' // &
         '"inputSchema":{"type":"object","additionalProperties":false,' // &
         '"required":["command","runs"],"properties":{' // &
         '"command":{"type":"string","minLength":1,"maxLength":4096},' // &
         '"runs":{"type":"integer","minimum":1,"maximum":1000},' // &
         '"warmup":{"type":"integer","minimum":0,"maximum":1000},' // &
         '"timeoutSeconds":{"type":"integer","minimum":1,"maximum":60},' // &
         '"shell":{"type":"string","minLength":1,"maxLength":2048},' // &
         '"env":{"type":"string","minLength":1,"maxLength":4096},' // &
         '"metrics":{"type":"string","minLength":1,"maxLength":1024},' // &
         '"parameters":{"type":"array","minItems":1,"maxItems":4,' // &
         '"items":{"type":"object","additionalProperties":false,' // &
         '"required":["name"],"properties":{' // &
         '"name":{"type":"string","minLength":1,"maxLength":64},' // &
         '"values":{"type":"array","minItems":1,"maxItems":100,' // &
         '"items":{"type":"string","minLength":1,"maxLength":256}},' // &
         '"min":{"type":"string","minLength":1,"maxLength":64},' // &
         '"max":{"type":"string","minLength":1,"maxLength":64},' // &
         '"step":{"type":"string","minLength":1,"maxLength":64}}}},' // &
         '"ignoreFailure":{"type":"string","minLength":1,' // &
         '"maxLength":256},' // &
         '"commandName":{"type":"string","minLength":1,' // &
         '"maxLength":1024},' // &
         '"prepare":{"type":"string","minLength":1,"maxLength":2048},' // &
         '"setup":{"type":"string","minLength":1,"maxLength":2048},' // &
         '"conclude":{"type":"string","minLength":1,"maxLength":2048},' // &
         '"cleanup":{"type":"string","minLength":1,"maxLength":2048}}},' // &
         '"outputSchema":' // output_schema // ',' // &
         '"annotations":{"title":"Benchmark command",' // &
         '"readOnlyHint":false,"destructiveHint":true,' // &
         '"idempotentHint":false,"openWorldHint":true}}'
  end function benchmark_tool_json

  function benchmark_result_schema_compact() result(text)
    character(len=:), allocatable :: text, schema_text, message
    type(json_document) :: doc
    logical :: ok

    schema_text = benchmark_result_schema_text()
    call json_parse(schema_text, doc, ok, message)
    if (.not. ok) error stop 'benchmark result schema parse failed'
    text = json_compact(doc, doc%root)
  end function benchmark_result_schema_compact

  subroutine benchmark_tool_result(doc, args_idx, result_json)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: args_idx
    character(len=:), allocatable, intent(out) :: result_json
    character(len=:), allocatable :: command, prepare, setup, conclude, cleanup
    character(len=:), allocatable :: shell, env, metrics
    character(len=:), allocatable :: ignore_failure, command_name
    character(len=:), allocatable :: message, exe, arg0, directory
    character(len=:), allocatable :: runs_text, warmup_text
    character(len=:), allocatable :: stdout_text, stderr_text, artifact
    character(len=:), allocatable :: export_compact, metadata, structured
    character(len=:), allocatable :: excerpt, sample_text
    character(kind=c_char) :: path_buf(4096)
    character(kind=c_char), allocatable, target :: exe_buf(:), runs_buf(:)
    character(kind=c_char), allocatable, target :: warmup_buf(:)
    character(kind=c_char), allocatable, target :: prepare_buf(:), setup_buf(:)
    character(kind=c_char), allocatable, target :: shell_buf(:), env_buf(:)
    character(kind=c_char), allocatable, target :: metrics_buf(:)
    character(kind=c_char), allocatable, target :: ignore_failure_buf(:)
    character(kind=c_char), allocatable, target :: command_name_buf(:)
    character(kind=c_char), allocatable, target :: conclude_buf(:)
    character(kind=c_char), allocatable, target :: cleanup_buf(:)
    character(kind=c_char), allocatable, target :: command_buf(:)
    character(kind=c_char), allocatable, target :: list_name1_buf(:)
    character(kind=c_char), allocatable, target :: list_values1_buf(:)
    character(kind=c_char), allocatable, target :: list_name2_buf(:)
    character(kind=c_char), allocatable, target :: list_values2_buf(:)
    character(kind=c_char), allocatable, target :: list_name3_buf(:)
    character(kind=c_char), allocatable, target :: list_values3_buf(:)
    character(kind=c_char), allocatable, target :: list_name4_buf(:)
    character(kind=c_char), allocatable, target :: list_values4_buf(:)
    character(kind=c_char), allocatable, target :: range_name_buf(:)
    character(kind=c_char), allocatable, target :: range_min_buf(:)
    character(kind=c_char), allocatable, target :: range_max_buf(:)
    character(kind=c_char), allocatable, target :: range_step_buf(:)
    type(load_sample_t) :: before_load, after_load
    type(json_document) :: export_doc
    type(benchmark_parameter_t) :: parameters(max_parameters)
    type(c_ptr) :: stdout_ptr, stderr_ptr
    type(c_ptr) :: list_name1_ptr, list_values1_ptr
    type(c_ptr) :: list_name2_ptr, list_values2_ptr
    type(c_ptr) :: list_name3_ptr, list_values3_ptr
    type(c_ptr) :: list_name4_ptr, list_values4_ptr
    type(c_ptr) :: range_name_ptr, range_min_ptr, range_max_ptr
    type(c_ptr) :: range_step_ptr
    integer(c_size_t) :: stdout_len, stderr_len
    integer(c_int) :: lock_fd, lock_errno, run_errno
    integer(c_int) :: child_code, term_signal, use_path_flag
    integer(c_int) :: list_count_flag, has_range_flag, has_range_step_flag
    real(c_double) :: elapsed_c
    integer :: runs, warmup, timeout_seconds
    integer :: status, slash, version_idx, arg0_len, parameter_count, i
    logical :: has_shell, has_env, has_metrics
    logical :: has_ignore_failure, has_command_name
    logical :: has_prepare, has_setup, has_conclude, has_cleanup
    logical :: has_parameters
    logical :: ok, parse_ok
    character(len=:), allocatable :: parse_message
    character(len=:), allocatable :: path_text

    shell = ''
    env = ''
    metrics = ''
    ignore_failure = ''
    command_name = ''
    prepare = ''
    setup = ''
    conclude = ''
    cleanup = ''
    has_shell = .false.
    has_env = .false.
    has_metrics = .false.
    has_ignore_failure = .false.
    has_command_name = .false.
    has_prepare = .false.
    has_setup = .false.
    has_conclude = .false.
    has_cleanup = .false.
    has_parameters = .false.
    parameter_count = 0

    call validate_benchmark_arguments(doc, args_idx, command, runs, warmup, &
         timeout_seconds, shell, has_shell, env, has_env, metrics, &
         has_metrics, parameters, parameter_count, has_parameters, &
         ignore_failure, has_ignore_failure, command_name, has_command_name, &
         prepare, has_prepare, setup, has_setup, conclude, &
         has_conclude, cleanup, has_cleanup, ok, message)
    if (.not. ok) then
       result_json = tool_error_json('invalid_arguments', message)
       return
    end if

    lock_errno = 0_c_int
    lock_fd = c_bench_lock_acquire(path_buf, &
         int(size(path_buf), c_size_t), lock_errno)
    path_text = c_buffer_to_string(path_buf)
    if (lock_fd < 0_c_int) then
       if (lock_fd == -1_c_int) then
          message = "benchmark lock is held by another process: '" // &
               path_text // "'"
          result_json = tool_error_json('benchmark_busy', message)
       else
          message = "could not acquire benchmark lock '" // path_text // &
               "': " // errno_text(int(lock_errno))
          result_json = tool_error_json('benchmark_failed', message)
       end if
       return
    end if

    call read_load_sample(before_load)

    call get_command_argument(0, length=arg0_len)
    allocate(character(len=arg0_len) :: arg0)
    if (arg0_len > 0) call get_command_argument(0, value=arg0)
    slash = index(arg0, '/', back=.true.)
    if (slash == 0) then
       exe = 'hyperfart'
       use_path_flag = 1_c_int
    else
       directory = arg0(1:slash - 1)
       if (len(directory) == 0) then
          exe = '/hyperfart'
       else if (directory(len(directory):len(directory)) == '/') then
          exe = directory // 'hyperfart'
       else
          exe = directory // '/hyperfart'
       end if
       use_path_flag = 0_c_int
    end if

    runs_text = int_to_text(runs)
    warmup_text = int_to_text(warmup)
    call to_c_string(exe, exe_buf)
    call to_c_string(runs_text, runs_buf)
    call to_c_string(warmup_text, warmup_buf)
    call to_c_string(shell, shell_buf)
    call to_c_string(env, env_buf)
    call to_c_string(metrics, metrics_buf)
    call to_c_string(ignore_failure, ignore_failure_buf)
    call to_c_string(command_name, command_name_buf)
    call to_c_string(prepare, prepare_buf)
    call to_c_string(setup, setup_buf)
    call to_c_string(conclude, conclude_buf)
    call to_c_string(cleanup, cleanup_buf)
    call to_c_string(command, command_buf)

    list_name1_ptr = c_null_ptr
    list_values1_ptr = c_null_ptr
    list_name2_ptr = c_null_ptr
    list_values2_ptr = c_null_ptr
    list_name3_ptr = c_null_ptr
    list_values3_ptr = c_null_ptr
    list_name4_ptr = c_null_ptr
    list_values4_ptr = c_null_ptr
    range_name_ptr = c_null_ptr
    range_min_ptr = c_null_ptr
    range_max_ptr = c_null_ptr
    range_step_ptr = c_null_ptr
    list_count_flag = 0_c_int
    has_range_flag = 0_c_int
    has_range_step_flag = 0_c_int
    if (has_parameters) then
       if (parameters(1)%is_range) then
          has_range_flag = 1_c_int
          call to_c_string(parameters(1)%name, range_name_buf)
          call to_c_string(parameters(1)%min_text, range_min_buf)
          call to_c_string(parameters(1)%max_text, range_max_buf)
          range_name_ptr = c_loc(range_name_buf(1))
          range_min_ptr = c_loc(range_min_buf(1))
          range_max_ptr = c_loc(range_max_buf(1))
          if (parameters(1)%has_step) then
             has_range_step_flag = 1_c_int
             call to_c_string(parameters(1)%step_text, range_step_buf)
             range_step_ptr = c_loc(range_step_buf(1))
          end if
       else
          list_count_flag = int(parameter_count, c_int)
          do i = 1, parameter_count
             select case (i)
             case (1)
                call to_c_string(parameters(1)%name, list_name1_buf)
                call to_c_string(parameters(1)%encoded_values, &
                     list_values1_buf)
                list_name1_ptr = c_loc(list_name1_buf(1))
                list_values1_ptr = c_loc(list_values1_buf(1))
             case (2)
                call to_c_string(parameters(2)%name, list_name2_buf)
                call to_c_string(parameters(2)%encoded_values, &
                     list_values2_buf)
                list_name2_ptr = c_loc(list_name2_buf(1))
                list_values2_ptr = c_loc(list_values2_buf(1))
             case (3)
                call to_c_string(parameters(3)%name, list_name3_buf)
                call to_c_string(parameters(3)%encoded_values, &
                     list_values3_buf)
                list_name3_ptr = c_loc(list_name3_buf(1))
                list_values3_ptr = c_loc(list_values3_buf(1))
             case (4)
                call to_c_string(parameters(4)%name, list_name4_buf)
                call to_c_string(parameters(4)%encoded_values, &
                     list_values4_buf)
                list_name4_ptr = c_loc(list_name4_buf(1))
                list_values4_ptr = c_loc(list_values4_buf(1))
             end select
          end do
       end if
    end if

    stdout_ptr = c_null_ptr
    stderr_ptr = c_null_ptr
    stdout_len = 0_c_size_t
    stderr_len = 0_c_size_t
    elapsed_c = 0.0_c_double
    child_code = 0_c_int
    term_signal = 0_c_int
    run_errno = 0_c_int
    status = c_bench_run(c_loc(exe_buf(1)), use_path_flag, &
         c_loc(runs_buf(1)), c_loc(warmup_buf(1)), &
         merge(1_c_int, 0_c_int, has_shell), c_loc(shell_buf(1)), &
         merge(1_c_int, 0_c_int, has_env), c_loc(env_buf(1)), &
         merge(1_c_int, 0_c_int, has_metrics), c_loc(metrics_buf(1)), &
         list_count_flag, &
         list_name1_ptr, list_values1_ptr, &
         list_name2_ptr, list_values2_ptr, &
         list_name3_ptr, list_values3_ptr, &
         list_name4_ptr, list_values4_ptr, &
         has_range_flag, range_name_ptr, range_min_ptr, range_max_ptr, &
         has_range_step_flag, range_step_ptr, &
         merge(1_c_int, 0_c_int, has_ignore_failure), &
         c_loc(ignore_failure_buf(1)), &
         merge(1_c_int, 0_c_int, has_command_name), &
         c_loc(command_name_buf(1)), &
         merge(1_c_int, 0_c_int, has_prepare), c_loc(prepare_buf(1)), &
         merge(1_c_int, 0_c_int, has_setup), c_loc(setup_buf(1)), &
         merge(1_c_int, 0_c_int, has_conclude), c_loc(conclude_buf(1)), &
         merge(1_c_int, 0_c_int, has_cleanup), c_loc(cleanup_buf(1)), &
         c_loc(command_buf(1)), &
         real(timeout_seconds, c_double), stdout_ptr, stdout_len, &
         stderr_ptr, stderr_len, elapsed_c, child_code, term_signal, run_errno)
    call c_ptr_to_string(stdout_ptr, stdout_len, stdout_text)
    call c_ptr_to_string(stderr_ptr, stderr_len, stderr_text)
    if (c_associated(stdout_ptr)) call c_free(stdout_ptr)
    if (c_associated(stderr_ptr)) call c_free(stderr_ptr)

    call read_load_sample(after_load)
    call c_bench_lock_release(lock_fd)

    select case (status)
    case (0)
       continue
    case (1)
       message = 'benchmark timed out after ' // &
            int_to_text(timeout_seconds) // ' seconds'
       result_json = tool_error_json('benchmark_timeout', message)
       return
    case (2)
       message = "could not run hyperfart executable '" // exe // "': " // &
            errno_text(int(run_errno))
       result_json = tool_error_json('benchmark_failed', message)
       return
    case (3)
       if (run_errno == 0_c_int) then
          message = 'hyperfart process operation failed'
       else
          message = 'hyperfart process operation failed: ' // &
               errno_text(int(run_errno))
       end if
       result_json = tool_error_json('benchmark_failed', message)
       return
    case (4)
       message = 'hyperfart stdout exceeded the ' // &
            int_to_text(int(mcp_bench_stdout_limit)) // '-byte capture limit'
       result_json = tool_error_json('benchmark_failed', message)
       return
    case (5)
       message = 'hyperfart stderr exceeded the ' // &
            int_to_text(int(mcp_bench_stderr_limit)) // '-byte capture limit'
       result_json = tool_error_json('benchmark_failed', message)
       return
    case (6)
       excerpt = stderr_excerpt(stderr_text)
       message = 'hyperfart exited with status ' // &
            int_to_text(int(child_code))
       if (len(excerpt) > 0) then
          message = message // ': ' // excerpt
       end if
       result_json = tool_error_json('benchmark_failed', message)
       return
    case (7)
       excerpt = stderr_excerpt(stderr_text)
       message = 'hyperfart was terminated by signal ' // &
            int_to_text(int(term_signal))
       if (len(excerpt) > 0) then
          message = message // ': ' // excerpt
       end if
       result_json = tool_error_json('benchmark_failed', message)
       return
    case default
       message = 'hyperfart benchmark failed with status ' // &
            int_to_text(status)
       result_json = tool_error_json('benchmark_failed', message)
       return
    end select

    if (len(stdout_text) < 3) then
       result_json = tool_error_json('benchmark_failed', &
            'hyperfart produced no schema-2 export document on stdout')
       return
    end if
    if (stdout_text(1:1) /= achar(10) .or. &
        stdout_text(len(stdout_text):len(stdout_text)) /= achar(10)) then
       result_json = tool_error_json('benchmark_failed', &
            'hyperfart produced no schema-2 export document on stdout')
       return
    end if
    artifact = stdout_text(2:len(stdout_text) - 1)
    call json_parse(artifact, export_doc, parse_ok, parse_message)
    if (.not. parse_ok) then
       result_json = tool_error_json('benchmark_failed', &
            'hyperfart wrote an invalid schema-2 export document: ' // &
            parse_message)
       return
    end if
    if (export_doc%root <= 0) then
       result_json = tool_error_json('benchmark_failed', &
            'hyperfart wrote an invalid schema-2 export document')
       return
    end if
    if (export_doc%nodes(export_doc%root)%kind /= json_object) then
       result_json = tool_error_json('benchmark_failed', &
            'hyperfart wrote an invalid schema-2 export document: root must be an object')
       return
    end if
    version_idx = json_object_index(export_doc, export_doc%root, &
         'schema_version')
    if (version_idx == 0) then
       result_json = tool_error_json('benchmark_failed', &
            'hyperfart wrote an invalid schema-2 export document: missing schema_version')
       return
    end if
    if (export_doc%nodes(version_idx)%kind /= json_number .or. &
        .not. json_number_equals_two(export_doc%nodes(version_idx)%text)) then
       result_json = tool_error_json('benchmark_failed', &
            'hyperfart wrote an invalid schema-2 export document: schema_version must be 2')
       return
    end if
    export_compact = json_compact(export_doc, export_doc%root)

    metadata = '{"command":' // json_quote(command) // &
         ',"runs":' // int_to_text(runs) // &
         ',"warmup":' // int_to_text(warmup) // &
         ',"timeoutSeconds":' // int_to_text(timeout_seconds)
    if (has_shell) metadata = metadata // ',"shell":' // json_quote(shell)
    if (has_env) metadata = metadata // ',"env":' // json_quote(env)
    if (has_metrics) metadata = metadata // ',"metrics":' // json_quote(metrics)
    if (has_parameters) then
       metadata = metadata // ',"parameters":' // &
            parameters_metadata_json(parameters, parameter_count)
    end if
    if (has_ignore_failure) then
       metadata = metadata // ',"ignoreFailure":' // &
            json_quote(ignore_failure)
    end if
    if (has_command_name) then
       metadata = metadata // ',"commandName":' // json_quote(command_name)
    end if
    if (has_prepare) metadata = metadata // ',"prepare":' // json_quote(prepare)
    if (has_setup) metadata = metadata // ',"setup":' // json_quote(setup)
    if (has_conclude) metadata = metadata // ',"conclude":' // json_quote(conclude)
    if (has_cleanup) metadata = metadata // ',"cleanup":' // json_quote(cleanup)
    metadata = metadata // ',"elapsedSeconds":' // &
         json_double_text(real(elapsed_c, real64))
    if (before_load%valid .or. after_load%valid) then
       sample_text = json_quote('/proc/loadavg')
    else
       sample_text = 'null'
    end if
    metadata = metadata // ',"hostLoad":{"source":' // sample_text // &
         ',"before":' // load_sample_json(before_load) // &
         ',"after":' // load_sample_json(after_load) // '}}'

    structured = '{"metadata":' // metadata // ',"export":' // &
         export_compact // '}'
    result_json = '{"content":[{"type":"text","text":' // &
         json_quote(metadata) // &
         '},{"type":"resource","resource":{"uri":' // &
         json_quote(mcp_benchmark_result_uri) // &
         ',"mimeType":"application/json","text":' // &
         json_quote(artifact) // '}}],"structuredContent":' // structured // &
         ',"isError":false,"resultType":"complete"}'
  end subroutine benchmark_tool_result

  subroutine validate_benchmark_arguments(doc, args_idx, command, runs, &
       warmup, timeout_seconds, shell, has_shell, env, has_env, metrics, &
       has_metrics, parameters, parameter_count, has_parameters, &
       ignore_failure, has_ignore_failure, command_name, has_command_name, &
       prepare, has_prepare, setup, has_setup, &
       conclude, has_conclude, cleanup, has_cleanup, ok, message)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: args_idx
    character(len=:), allocatable, intent(out) :: command, shell, env, &
         metrics, ignore_failure, command_name, prepare, setup, conclude, &
         cleanup
    integer, intent(out) :: runs, warmup, timeout_seconds
    logical, intent(out) :: has_shell, has_env, has_metrics
    type(benchmark_parameter_t), intent(out) :: parameters(max_parameters)
    integer, intent(out) :: parameter_count
    logical, intent(out) :: has_parameters
    logical, intent(out) :: has_ignore_failure, has_command_name
    logical, intent(out) :: has_prepare, has_setup, has_conclude, has_cleanup
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(out) :: message
    character(len=:), allocatable :: key
    integer :: child, idx

    command = ''
    shell = ''
    env = ''
    metrics = ''
    ignore_failure = ''
    command_name = ''
    prepare = ''
    setup = ''
    conclude = ''
    cleanup = ''
    runs = 1
    warmup = 0
    timeout_seconds = default_timeout_seconds
    has_shell = .false.
    has_env = .false.
    has_metrics = .false.
    parameter_count = 0
    has_parameters = .false.
    has_ignore_failure = .false.
    has_command_name = .false.
    has_prepare = .false.
    has_setup = .false.
    has_conclude = .false.
    has_cleanup = .false.
    ok = .false.
    message = ''

    if (args_idx == 0) then
       message = "missing required argument 'command'"
       return
    end if
    if (doc%nodes(args_idx)%kind /= json_object) then
       message = 'arguments must be an object'
       return
    end if
    child = doc%nodes(args_idx)%first_child
    do while (child /= 0)
       key = doc%nodes(child)%key
       select case (key)
       case ('command', 'runs', 'warmup', 'timeoutSeconds', 'shell', &
            'env', 'metrics', 'parameters', 'ignoreFailure', &
            'commandName', 'prepare', 'setup', 'conclude', 'cleanup')
          continue
       case default
          message = "unknown argument '" // trim(key) // "'"
          return
       end select
       child = doc%nodes(child)%next_sibling
    end do

    idx = json_object_index(doc, args_idx, 'command')
    if (idx == 0) then
       message = "missing required argument 'command'"
       return
    end if
    call validate_string_node(doc, idx, 'command', max_command_bytes, command, &
         ok, message)
    if (.not. ok) return

    idx = json_object_index(doc, args_idx, 'runs')
    if (idx == 0) then
       ok = .false.
       message = "missing required argument 'runs'"
       return
    end if
    call validate_integer_node(doc, idx, 'runs', 1, 1000, runs, ok, message)
    if (.not. ok) return

    idx = json_object_index(doc, args_idx, 'warmup')
    if (idx > 0) then
       call validate_integer_node(doc, idx, 'warmup', 0, 1000, warmup, ok, &
            message)
       if (.not. ok) return
    end if

    idx = json_object_index(doc, args_idx, 'timeoutSeconds')
    if (idx > 0) then
       call validate_integer_node(doc, idx, 'timeoutSeconds', 1, 60, &
            timeout_seconds, ok, message)
       if (.not. ok) return
    end if

    call validate_optional_string(doc, args_idx, 'shell', &
         max_shell_bytes, shell, has_shell, ok, message)
    if (.not. ok) return
    call validate_optional_string(doc, args_idx, 'env', &
         max_env_bytes, env, has_env, ok, message)
    if (.not. ok) return
    call validate_optional_string(doc, args_idx, 'metrics', &
         max_metrics_bytes, metrics, has_metrics, ok, message)
    if (.not. ok) return
    call validate_parameters(doc, args_idx, parameters, parameter_count, &
         has_parameters, ok, message)
    if (.not. ok) return
    call validate_optional_string(doc, args_idx, 'ignoreFailure', &
         max_ignore_failure_bytes, ignore_failure, has_ignore_failure, ok, &
         message)
    if (.not. ok) return
    call validate_optional_string(doc, args_idx, 'commandName', &
         max_command_name_bytes, command_name, has_command_name, ok, message)
    if (.not. ok) return
    call validate_optional_string(doc, args_idx, 'prepare', &
         max_lifecycle_bytes, prepare, has_prepare, ok, message)
    if (.not. ok) return
    call validate_optional_string(doc, args_idx, 'setup', &
         max_lifecycle_bytes, setup, has_setup, ok, message)
    if (.not. ok) return
    call validate_optional_string(doc, args_idx, 'conclude', &
         max_lifecycle_bytes, conclude, has_conclude, ok, message)
    if (.not. ok) return
    call validate_optional_string(doc, args_idx, 'cleanup', &
         max_lifecycle_bytes, cleanup, has_cleanup, ok, message)
    if (.not. ok) return

    ok = .true.
  end subroutine validate_benchmark_arguments

  subroutine validate_parameters(doc, args_idx, parameters, parameter_count, &
       has_parameters, ok, message)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: args_idx
    type(benchmark_parameter_t), intent(inout) :: parameters(max_parameters)
    integer, intent(out) :: parameter_count
    logical, intent(out) :: has_parameters, ok
    character(len=:), allocatable, intent(out) :: message
    character(len=:), allocatable :: field, value_text
    integer :: idx, child, key_child, item, item_count, value_child
    integer :: value_count, j, prior
    integer :: values_idx, min_idx, max_idx, step_idx
    integer :: list_count, range_count
    logical :: values_present, min_present, max_present, step_present
    logical :: vok
    character(len=:), allocatable :: vmessage

    parameter_count = 0
    has_parameters = .false.
    ok = .false.
    message = ''
    do item = 1, max_parameters
       parameters(item)%present = .false.
       parameters(item)%is_range = .false.
       parameters(item)%has_step = .false.
    end do

    idx = json_object_index(doc, args_idx, 'parameters')
    if (idx == 0) then
       ok = .true.
       return
    end if
    has_parameters = .true.
    if (doc%nodes(idx)%kind /= json_array) then
       message = "argument 'parameters' must be an array"
       return
    end if
    item_count = json_child_count(doc, idx)
    if (item_count < 1 .or. item_count > max_parameters) then
       message = "argument 'parameters' must contain between 1 and " // &
            int_to_text(max_parameters) // " items"
       return
    end if

    list_count = 0
    range_count = 0
    child = doc%nodes(idx)%first_child
    item = 0
    do while (child /= 0)
       item = item + 1
       if (doc%nodes(child)%kind /= json_object) then
          message = "argument 'parameters[" // int_to_text(item - 1) // &
               "]' must be an object"
          return
       end if
       key_child = doc%nodes(child)%first_child
       do while (key_child /= 0)
          select case (trim(doc%nodes(key_child)%key))
          case ('name', 'values', 'min', 'max', 'step')
             continue
          case default
             message = "argument 'parameters[" // int_to_text(item - 1) // &
                  "]' has unknown key '" // &
                  trim(doc%nodes(key_child)%key) // "'"
             return
          end select
          key_child = doc%nodes(key_child)%next_sibling
       end do

       parameters(item)%present = .true.
       field = 'parameters[' // int_to_text(item - 1) // '].name'
       key_child = json_object_index(doc, child, 'name')
       if (key_child == 0) then
          message = "argument '" // field // "' is required"
          return
       end if
       call validate_string_node(doc, key_child, field, max_parameter_name, &
            value_text, vok, vmessage)
       if (.not. vok) then
          message = vmessage
          return
       end if
       do prior = 1, item - 1
          if (parameters(prior)%name == value_text) then
             message = "argument '" // field // "' duplicates '" // &
                  value_text // "'"
             return
          end if
       end do
       parameters(item)%name = value_text

       values_idx = json_object_index(doc, child, 'values')
       min_idx = json_object_index(doc, child, 'min')
       max_idx = json_object_index(doc, child, 'max')
       step_idx = json_object_index(doc, child, 'step')
       values_present = values_idx > 0
       min_present = min_idx > 0
       max_present = max_idx > 0
       step_present = step_idx > 0

       if (values_present) then
          if (min_present .or. max_present .or. step_present) then
             message = "argument 'parameters[" // &
                  int_to_text(item - 1) // &
                  "].values' cannot be combined with 'min', 'max', or 'step'"
             return
          end if
          if (doc%nodes(values_idx)%kind /= json_array) then
             field = 'parameters[' // int_to_text(item - 1) // '].values'
             message = "argument '" // field // "' must be an array"
             return
          end if
          value_count = json_child_count(doc, values_idx)
          if (value_count < 1 .or. &
              value_count > max_parameter_values) then
             field = 'parameters[' // int_to_text(item - 1) // '].values'
             message = "argument '" // field // &
                  "' must contain between 1 and " // &
                  int_to_text(max_parameter_values) // " items"
             return
          end if
          allocate(parameters(item)%values(value_count))
          value_child = doc%nodes(values_idx)%first_child
          j = 0
          do while (value_child /= 0)
             j = j + 1
             field = 'parameters[' // int_to_text(item - 1) // &
                  '].values[' // int_to_text(j - 1) // ']'
             call validate_string_node(doc, value_child, field, &
                  max_parameter_value, value_text, vok, vmessage)
             if (.not. vok) then
                message = vmessage
                return
             end if
             parameters(item)%values(j)%text = value_text
             value_child = doc%nodes(value_child)%next_sibling
          end do
          parameters(item)%encoded_values = &
               encode_parameter_values(parameters(item)%values, value_count)
          parameters(item)%is_range = .false.
          list_count = list_count + 1
       else
          if (.not. min_present .and. .not. max_present .and. &
              .not. step_present) then
             message = "argument 'parameters[" // &
                  int_to_text(item - 1) // &
                  "]' requires 'values' or 'min' and 'max'"
             return
          end if
          if (min_present .and. .not. max_present) then
             message = "argument 'parameters[" // &
                  int_to_text(item - 1) // &
                  "].min' requires 'max'"
             return
          end if
          if (max_present .and. .not. min_present) then
             message = "argument 'parameters[" // &
                  int_to_text(item - 1) // &
                  "].max' requires 'min'"
             return
          end if
          if (step_present .and. &
              (.not. min_present .or. .not. max_present)) then
             message = "argument 'parameters[" // &
                  int_to_text(item - 1) // &
                  "].step' requires both 'min' and 'max'"
             return
          end if
          field = 'parameters[' // int_to_text(item - 1) // '].min'
          call validate_string_node(doc, min_idx, field, max_parameter_bound, &
               value_text, vok, vmessage)
          if (.not. vok) then
             message = vmessage
             return
          end if
          parameters(item)%min_text = value_text
          field = 'parameters[' // int_to_text(item - 1) // '].max'
          call validate_string_node(doc, max_idx, field, max_parameter_bound, &
               value_text, vok, vmessage)
          if (.not. vok) then
             message = vmessage
             return
          end if
          parameters(item)%max_text = value_text
          if (step_present) then
             field = 'parameters[' // int_to_text(item - 1) // '].step'
             call validate_string_node(doc, step_idx, field, &
                  max_parameter_bound, value_text, vok, vmessage)
             if (.not. vok) then
                message = vmessage
                return
             end if
             parameters(item)%step_text = value_text
             parameters(item)%has_step = .true.
          end if
          parameters(item)%is_range = .true.
          range_count = range_count + 1
       end if
       child = doc%nodes(child)%next_sibling
    end do

    if (list_count > 0 .and. range_count > 0) then
       message = "argument 'parameters' cannot mix list and range parameters"
       return
    end if
    if (range_count > 1) then
       message = "argument 'parameters' allows only one range parameter"
       return
    end if
    parameter_count = item_count
    ok = .true.
  end subroutine validate_parameters

  function encode_parameter_values(values, count) result(text)
    type(bench_string_t), intent(in) :: values(:)
    integer, intent(in) :: count
    character(len=:), allocatable :: text
    character(len=1) :: ch
    integer :: i, j

    text = ''
    do i = 1, count
       if (i > 1) text = text // ','
       do j = 1, len(values(i)%text)
          ch = values(i)%text(j:j)
          if (ch == '\' ) then
             text = text // '\\'
          else if (ch == ',') then
             text = text // '\,'
          else
             text = text // ch
          end if
       end do
    end do
  end function encode_parameter_values

  function parameters_metadata_json(parameters, count) result(text)
    type(benchmark_parameter_t), intent(in) :: parameters(max_parameters)
    integer, intent(in) :: count
    character(len=:), allocatable :: text, item_text
    integer :: i, j

    text = '['
    do i = 1, count
       if (i > 1) text = text // ','
       item_text = '{"name":' // json_quote(parameters(i)%name)
       if (parameters(i)%is_range) then
          item_text = item_text // ',"min":' // &
               json_quote(parameters(i)%min_text) // ',"max":' // &
               json_quote(parameters(i)%max_text)
          if (parameters(i)%has_step) then
             item_text = item_text // ',"step":' // &
                  json_quote(parameters(i)%step_text)
          end if
       else
          item_text = item_text // ',"values":['
          do j = 1, size(parameters(i)%values)
             if (j > 1) item_text = item_text // ','
             item_text = item_text // &
                  json_quote(parameters(i)%values(j)%text)
          end do
          item_text = item_text // ']'
       end if
       item_text = item_text // '}'
       text = text // item_text
    end do
    text = text // ']'
  end function parameters_metadata_json

  subroutine validate_optional_string(doc, args_idx, name, max_len, value, &
       has_value, ok, message)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: args_idx, max_len
    character(len=*), intent(in) :: name
    character(len=:), allocatable, intent(out) :: value
    logical, intent(out) :: has_value, ok
    character(len=:), allocatable, intent(out) :: message
    integer :: idx

    value = ''
    has_value = .false.
    ok = .false.
    message = ''
    idx = json_object_index(doc, args_idx, name)
    if (idx == 0) then
       ok = .true.
       return
    end if
    has_value = .true.
    call validate_string_node(doc, idx, name, max_len, value, ok, message)
  end subroutine validate_optional_string

  subroutine validate_string_node(doc, idx, name, max_len, value, ok, message)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: idx, max_len
    character(len=*), intent(in) :: name
    character(len=:), allocatable, intent(out) :: value
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(out) :: message

    value = ''
    ok = .false.
    message = ''
    if (doc%nodes(idx)%kind /= json_string) then
       message = "argument '" // name // "' must be a string"
       return
    end if
    if (has_nul_char(doc%nodes(idx)%text)) then
       message = "argument '" // name // "' must not contain NUL"
       return
    end if
    if (len(doc%nodes(idx)%text) == 0) then
       message = "argument '" // name // "' must be non-empty"
       return
    end if
    if (len(doc%nodes(idx)%text) > max_len) then
       message = "argument '" // name // "' must be at most " // &
            int_to_text(max_len) // " bytes"
       return
    end if
    value = doc%nodes(idx)%text
    ok = .true.
  end subroutine validate_string_node

  subroutine validate_integer_node(doc, idx, name, min_value, max_value, &
       value, ok, message)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: idx, min_value, max_value
    character(len=*), intent(in) :: name
    integer, intent(out) :: value
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(out) :: message
    character(len=:), allocatable :: token
    integer :: i, code, start_pos
    integer(int64) :: parsed
    logical :: negative, out_of_range

    value = 0
    ok = .false.
    message = ''
    if (doc%nodes(idx)%kind /= json_number) then
       message = "argument '" // name // "' must be an integer"
       return
    end if
    token = doc%nodes(idx)%text
    if (index(token, '.') > 0 .or. index(token, 'e') > 0 .or. &
        index(token, 'E') > 0) then
       message = "argument '" // name // "' must be an integer"
       return
    end if
    negative = .false.
    start_pos = 1
    if (len(token) > 0) then
       if (token(1:1) == '-') then
          negative = .true.
          start_pos = 2
       end if
    end if
    if (start_pos > len(token)) then
       message = "argument '" // name // "' must be an integer"
       return
    end if
    parsed = 0_int64
    out_of_range = .false.
    do i = start_pos, len(token)
       code = iachar(token(i:i))
       if (code < 48 .or. code > 57) then
          message = "argument '" // name // "' must be an integer"
          return
       end if
       if (parsed <= 1000000000_int64) then
          parsed = parsed * 10_int64 + int(code - 48, int64)
       else
          out_of_range = .true.
       end if
    end do
    if (negative) parsed = -parsed
    if (out_of_range .or. parsed < int(min_value, int64) .or. &
        parsed > int(max_value, int64)) then
       message = "argument '" // name // "' must be between " // &
            int_to_text(min_value) // " and " // int_to_text(max_value)
       return
    end if
    value = int(parsed)
    ok = .true.
  end subroutine validate_integer_node

  logical function has_nul_char(text) result(has_nul)
    character(len=*), intent(in) :: text
    integer :: i

    has_nul = .false.
    do i = 1, len(text)
       if (iachar(text(i:i)) == 0) then
          has_nul = .true.
          return
       end if
    end do
  end function has_nul_char

  logical function json_number_equals_two(token) result(equals_two)
    character(len=*), intent(in) :: token
    character(len=:), allocatable :: mantissa, exponent_text, digits
    integer :: e_pos, i, exponent, frac_digits, sign
    integer(int64) :: exponent_value
    logical :: has_dot

    equals_two = .false.
    if (len(token) == 0) return
    if (token(1:1) == '-') return
    e_pos = index(token, 'e')
    if (e_pos == 0) e_pos = index(token, 'E')
    if (e_pos > 0) then
       mantissa = token(1:e_pos - 1)
       exponent_text = token(e_pos + 1:)
       if (len(exponent_text) == 0) return
       sign = 1
       i = 1
       if (exponent_text(1:1) == '+' .or. exponent_text(1:1) == '-') then
          if (exponent_text(1:1) == '-') sign = -1
          i = 2
       end if
       if (i > len(exponent_text)) return
       exponent_value = 0_int64
       do i = i, len(exponent_text)
          if (exponent_text(i:i) < '0' .or. &
              exponent_text(i:i) > '9') return
          if (exponent_value <= 100000_int64) then
             exponent_value = exponent_value * 10_int64 + &
                  int(iachar(exponent_text(i:i)) - 48, int64)
          end if
       end do
       exponent = int(sign * exponent_value)
    else
       mantissa = token
       exponent = 0
    end if
    has_dot = .false.
    frac_digits = 0
    digits = ''
    do i = 1, len(mantissa)
       if (mantissa(i:i) == '.') then
          if (has_dot) return
          has_dot = .true.
       else if (mantissa(i:i) >= '0' .and. mantissa(i:i) <= '9') then
          digits = digits // mantissa(i:i)
          if (has_dot) frac_digits = frac_digits + 1
       else
          return
       end if
    end do
    exponent = exponent - frac_digits
    i = 1
    do while (i <= len(digits))
       if (digits(i:i) == '0') then
          i = i + 1
       else
          exit
       end if
    end do
    if (i > len(digits)) return
    digits = digits(i:)
    do while (len(digits) > 0)
       if (digits(len(digits):len(digits)) == '0') then
          digits = digits(1:len(digits) - 1)
          exponent = exponent + 1
       else
          exit
       end if
    end do
    equals_two = digits == '2' .and. exponent == 0
  end function json_number_equals_two

  subroutine read_load_sample(sample)
    type(load_sample_t), intent(out) :: sample
    real(c_double) :: load1, load5, load15
    integer(c_long) :: running, total, last_pid
    integer(c_int) :: rc

    sample = load_sample_t()
    rc = c_read_loadavg(load1, load5, load15, running, total, last_pid)
    if (rc /= 0_c_int) return
    if (.not. ieee_is_finite(real(load1, real64)) .or. &
        .not. ieee_is_finite(real(load5, real64)) .or. &
        .not. ieee_is_finite(real(load15, real64))) return
    sample%valid = .true.
    sample%load1 = real(load1, real64)
    sample%load5 = real(load5, real64)
    sample%load15 = real(load15, real64)
    sample%running = int(running, int64)
    sample%total = int(total, int64)
    sample%last_pid = int(last_pid, int64)
  end subroutine read_load_sample

  function load_sample_json(sample) result(text)
    type(load_sample_t), intent(in) :: sample
    character(len=:), allocatable :: text

    if (.not. sample%valid) then
       text = 'null'
       return
    end if
    text = '{"load1":' // json_double_text(sample%load1) // &
         ',"load5":' // json_double_text(sample%load5) // &
         ',"load15":' // json_double_text(sample%load15) // &
         ',"running":' // int64_to_text(sample%running) // &
         ',"total":' // int64_to_text(sample%total) // &
         ',"lastPid":' // int64_to_text(sample%last_pid) // '}'
  end function load_sample_json

  function tool_error_json(code, message_text) result(text)
    character(len=*), intent(in) :: code, message_text
    character(len=:), allocatable :: text
    character(len=:), allocatable :: structured

    structured = '{"error":{"code":' // json_quote(code) // &
         ',"message":' // json_quote(message_text) // '}}'
    text = '{"content":[{"type":"text","text":' // json_quote(structured) // &
         '}],"structuredContent":' // structured // &
         ',"isError":true,"resultType":"complete"}'
  end function tool_error_json

  function stderr_excerpt(text) result(excerpt)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: excerpt
    integer :: n, end_pos, code

    n = min(len(text), 2048)
    end_pos = n
    do while (end_pos > 0)
       code = iachar(text(end_pos:end_pos))
       if (code == 32 .or. code == 9 .or. code == 10 .or. code == 13 .or. &
           code == 11 .or. code == 12) then
          end_pos = end_pos - 1
       else
          exit
       end if
    end do
    if (end_pos == 0) then
       excerpt = ''
    else
       excerpt = text(1:end_pos)
    end if
  end function stderr_excerpt

  function errno_text(err) result(text)
    integer, intent(in) :: err
    character(len=:), allocatable :: text
    type(c_ptr) :: pointer
    character(kind=c_char), pointer :: chars(:)
    integer(c_size_t) :: length
    integer :: i, n

    pointer = c_strerror(int(err, c_int))
    if (.not. c_associated(pointer)) then
       text = 'Unknown error'
       return
    end if
    length = c_strlen(pointer)
    n = int(length)
    if (n == 0) then
       text = ''
       return
    end if
    call c_f_pointer(pointer, chars, [n])
    allocate(character(len=n) :: text)
    do i = 1, n
       text(i:i) = chars(i)
    end do
  end function errno_text

  subroutine to_c_string(text, buffer)
    character(len=*), intent(in) :: text
    character(kind=c_char), allocatable, intent(out), target :: buffer(:)
    integer :: n, i

    n = len(text)
    allocate(buffer(n + 1))
    do i = 1, n
       buffer(i) = text(i:i)
    end do
    buffer(n + 1) = c_null_char
  end subroutine to_c_string

  function c_buffer_to_string(buffer) result(text)
    character(kind=c_char), intent(in) :: buffer(:)
    character(len=:), allocatable :: text
    integer :: i, n

    n = 0
    do i = 1, size(buffer)
       if (buffer(i) == c_null_char) exit
       n = n + 1
    end do
    allocate(character(len=n) :: text)
    do i = 1, n
       text(i:i) = buffer(i)
    end do
  end function c_buffer_to_string

  subroutine c_ptr_to_string(pointer, length, text)
    type(c_ptr), intent(in) :: pointer
    integer(c_size_t), intent(in) :: length
    character(len=:), allocatable, intent(out) :: text
    character(kind=c_char), pointer :: chars(:)
    integer :: i, n

    n = int(length)
    if (.not. c_associated(pointer) .or. n <= 0) then
       text = ''
       return
    end if
    call c_f_pointer(pointer, chars, [n])
    allocate(character(len=n) :: text)
    do i = 1, n
       text(i:i) = chars(i)
    end do
  end subroutine c_ptr_to_string

  pure function json_double_text(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    if (.not. ieee_is_finite(value)) then
       text = 'null'
       return
    end if
    write(buffer, '(ES24.16E3)') value
    text = trim(adjustl(buffer))
  end function json_double_text

  pure function int64_to_text(value) result(text)
    integer(int64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int64_to_text

  pure function int_to_text(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int_to_text

  subroutine add_line(text, line)
    character(len=:), allocatable, intent(inout) :: text
    character(len=*), intent(in) :: line

    text = text // line // achar(10)
  end subroutine add_line

  function benchmark_result_schema_text() result(text)
    character(len=:), allocatable :: text

    text = ''
    call add_line(text, '{')
    call add_line(text, '  "$schema": "https://json-schema.org/draft/2020-12/schema",')
    call add_line(text, '  "$id": "hyperfart://schema/mcp-benchmark-result/v1",')
    call add_line(text, '  "title": "hyperfart-mcp benchmark result schema version 1",')
    call add_line(text, '  "type": "object",')
    call add_line(text, '  "required": ["metadata", "export"],')
    call add_line(text, '  "additionalProperties": false,')
    call add_line(text, '  "properties": {')
    call add_line(text, '    "metadata": {"$ref": "#/$defs/metadata"},')
    call add_line(text, '    "export": {"$ref": "#/$defs/export_document"}')
    call add_line(text, '  },')
    call add_line(text, '  "$defs": {')
    call add_line(text, '    "load_sample": {')
    call add_line(text, '      "type": "object",')
    call add_line(text, '      "required": ["load1", "load5", "load15", "running", "total", "lastPid"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {')
    call add_line(text, '        "load1": {"type": "number"},')
    call add_line(text, '        "load5": {"type": "number"},')
    call add_line(text, '        "load15": {"type": "number"},')
    call add_line(text, '        "running": {"type": "integer"},')
    call add_line(text, '        "total": {"type": "integer"},')
    call add_line(text, '        "lastPid": {"type": "integer"}')
    call add_line(text, '      }')
    call add_line(text, '    },')
    call add_line(text, '    "host_load": {')
    call add_line(text, '      "type": "object",')
    call add_line(text, '      "required": ["source", "before", "after"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {')
    call add_line(text, '        "source": {"oneOf": [{"const": "/proc/loadavg"}, {"type": "null"}]},')
    call add_line(text, '        "before": {"oneOf": [{"type": "null"}, {"$ref": "#/$defs/load_sample"}]},')
    call add_line(text, '        "after": {"oneOf": [{"type": "null"}, {"$ref": "#/$defs/load_sample"}]}')
    call add_line(text, '      }')
    call add_line(text, '    },')
    call add_line(text, '    "parameter": {')
    call add_line(text, '      "type": "object",')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "required": ["name"],')
    call add_line(text, '      "properties": {')
    call add_line(text, '        "name": {"type": "string", "minLength": 1, "maxLength": 64},')
    call add_line(text, '        "values": {')
    call add_line(text, '          "type": "array",')
    call add_line(text, '          "minItems": 1,')
    call add_line(text, '          "maxItems": 100,')
    call add_line(text, '          "items": {"type": "string", "minLength": 1, "maxLength": 256}')
    call add_line(text, '        },')
    call add_line(text, '        "min": {"type": "string", "minLength": 1, "maxLength": 64},')
    call add_line(text, '        "max": {"type": "string", "minLength": 1, "maxLength": 64},')
    call add_line(text, '        "step": {"type": "string", "minLength": 1, "maxLength": 64}')
    call add_line(text, '      }')
    call add_line(text, '    },')
    call add_line(text, '    "metadata": {')
    call add_line(text, '      "type": "object",')
    call add_line(text, '      "required": ["command", "runs", "warmup", "timeoutSeconds", "elapsedSeconds", "hostLoad"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {')
    call add_line(text, '        "command": {"type": "string", "minLength": 1, "maxLength": 4096},')
    call add_line(text, '        "runs": {"type": "integer", "minimum": 1, "maximum": 1000},')
    call add_line(text, '        "warmup": {"type": "integer", "minimum": 0, "maximum": 1000},')
    call add_line(text, '        "timeoutSeconds": {"type": "integer", "minimum": 1, "maximum": 60},')
    call add_line(text, '        "shell": {"type": "string", "minLength": 1, "maxLength": 2048},')
    call add_line(text, '        "env": {"type": "string", "minLength": 1, "maxLength": 4096},')
    call add_line(text, '        "metrics": {"type": "string", "minLength": 1, "maxLength": 1024},')
    call add_line(text, '        "parameters": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"$ref": "#/$defs/parameter"}},')
    call add_line(text, '        "ignoreFailure": {"type": "string", "minLength": 1, "maxLength": 256},')
    call add_line(text, '        "commandName": {"type": "string", "minLength": 1, "maxLength": 1024},')
    call add_line(text, '        "elapsedSeconds": {"type": "number", "minimum": 0},')
    call add_line(text, '        "prepare": {"type": "string", "minLength": 1, "maxLength": 2048},')
    call add_line(text, '        "setup": {"type": "string", "minLength": 1, "maxLength": 2048},')
    call add_line(text, '        "conclude": {"type": "string", "minLength": 1, "maxLength": 2048},')
    call add_line(text, '        "cleanup": {"type": "string", "minLength": 1, "maxLength": 2048},')
    call add_line(text, '        "hostLoad": {"$ref": "#/$defs/host_load"}')
    call add_line(text, '      }')
    call add_line(text, '    },')
    call add_line(text, '    "export_document": {')
    call add_line(text, '      "type": "object",')
    call add_line(text, '      "required": ["schema_version", "metadata", "primary_metric", "results"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {')
    call add_line(text, '        "schema_version": {"const": 2},')
    call add_line(text, '        "metadata": {')
    call add_line(text, '          "type": "object",')
    call add_line(text, '          "required": ["hyperfart_version", "start_time", "platform"],')
    call add_line(text, '          "additionalProperties": false,')
    call add_line(text, '          "properties": {')
    call add_line(text, '            "hyperfart_version": {"type": "string"},')
    call add_line(text, '            "start_time": {"type": "string"},')
    call add_line(text, '            "platform": {')
    call add_line(text, '              "type": "object",')
    call add_line(text, '              "required": ["os", "architecture"],')
    call add_line(text, '              "additionalProperties": false,')
    call add_line(text, '              "properties": {')
    call add_line(text, '                "os": {"type": "string"},')
    call add_line(text, '                "architecture": {"type": "string"}')
    call add_line(text, '              }')
    call add_line(text, '            }')
    call add_line(text, '          }')
    call add_line(text, '        },')
    call add_line(text, '        "primary_metric": {"type": "string"},')
    call add_line(text, '        "results": {')
    call add_line(text, '          "type": "array",')
    call add_line(text, '          "items": {')
    call add_line(text, '            "type": "object",')
    call add_line(text, '            "required": ["command", "measurements", "summary"],')
    call add_line(text, '            "additionalProperties": false,')
    call add_line(text, '            "properties": {')
    call add_line(text, '              "command": {"type": "string"},')
    call add_line(text, '              "name": {"type": "string"},')
    call add_line(text, '              "measurements": {')
    call add_line(text, '                "type": "array",')
    call add_line(text, '                "items": {')
    call add_line(text, '                  "type": "object",')
    call add_line(text, '                  "required": [')
    call add_line(text, '                    "time_wall_clock", "time_cpu", "time_user",')
    call add_line(text, '                    "time_system", "memory_peak_resident", "exit_code"')
    call add_line(text, '                  ],')
    call add_line(text, '                  "additionalProperties": false,')
    call add_line(text, '                  "properties": {')
    call add_line(text, '                    "time_wall_clock": {"$ref": "#/$defs/time_value"},')
    call add_line(text, '                    "time_cpu": {"$ref": "#/$defs/time_value"},')
    call add_line(text, '                    "time_user": {"$ref": "#/$defs/time_value"},')
    call add_line(text, '                    "time_system": {"$ref": "#/$defs/time_value"},')
    call add_line(text, '                    "memory_peak_resident": {"$ref": "#/$defs/memory_value"},')
    call add_line(text, '                    "cpu_cycles": {"$ref": "#/$defs/counter_value"},')
    call add_line(text, '                    "instructions": {"$ref": "#/$defs/counter_value"},')
    call add_line(text, '                    "cache_references": {"$ref": "#/$defs/counter_value"},')
    call add_line(text, '                    "cache_misses": {"$ref": "#/$defs/counter_value"},')
    call add_line(text, '                    "branch_misses": {"$ref": "#/$defs/counter_value"},')
    call add_line(text, '                    "exit_code": {"type": "integer", "minimum": 0}')
    call add_line(text, '                  }')
    call add_line(text, '                }')
    call add_line(text, '              },')
    call add_line(text, '              "parameters": {')
    call add_line(text, '                "type": "object",')
    call add_line(text, '                "additionalProperties": {')
    call add_line(text, '                  "type": "object",')
    call add_line(text, '                  "required": ["value"],')
    call add_line(text, '                  "additionalProperties": false,')
    call add_line(text, '                  "properties": {"value": {"type": "string"}}')
    call add_line(text, '                }')
    call add_line(text, '              },')
    call add_line(text, '              "environment": {')
    call add_line(text, '                "type": "object",')
    call add_line(text, '                "additionalProperties": {"type": "string"}')
    call add_line(text, '              },')
    call add_line(text, '              "summary": {')
    call add_line(text, '                "type": "object",')
    call add_line(text, '                "additionalProperties": false,')
    call add_line(text, '                "properties": {')
    call add_line(text, '                  "branch_misses": {"$ref": "#/$defs/counter_summary"},')
    call add_line(text, '                  "cache_misses": {"$ref": "#/$defs/counter_summary"},')
    call add_line(text, '                  "cache_references": {"$ref": "#/$defs/counter_summary"},')
    call add_line(text, '                  "cpu_cycles": {"$ref": "#/$defs/counter_summary"},')
    call add_line(text, '                  "instructions": {"$ref": "#/$defs/counter_summary"},')
    call add_line(text, '                  "memory_peak_resident": {"$ref": "#/$defs/memory_summary"},')
    call add_line(text, '                  "time_cpu": {"$ref": "#/$defs/time_summary"},')
    call add_line(text, '                  "time_system": {"$ref": "#/$defs/time_summary"},')
    call add_line(text, '                  "time_user": {"$ref": "#/$defs/time_summary"},')
    call add_line(text, '                  "time_wall_clock": {"$ref": "#/$defs/time_summary"}')
    call add_line(text, '                }')
    call add_line(text, '              }')
    call add_line(text, '            }')
    call add_line(text, '          }')
    call add_line(text, '        }')
    call add_line(text, '      }')
    call add_line(text, '    },')
    call add_line(text, '    "time_value": {"type": "object", "required": ["value", "unit"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"value": {"type": "number"}, "unit": {"const": "second"}}},')
    call add_line(text, '    "memory_value": {"type": "object", "required": ["value", "unit"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"value": {"type": "number"}, "unit": {"const": "byte"}}},')
    call add_line(text, '    "counter_value": {"type": "object", "required": ["value"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"value": {"type": "integer"}}},')
    call add_line(text, '    "time_summary": {"type": "object", "required":')
    call add_line(text, '      ["unit", "count", "mean", "stddev", "median", "min", "max"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"unit": {"const": "second"},')
    call add_line(text, '      "count": {"type": "integer", "minimum": 1},')
    call add_line(text, '      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},')
    call add_line(text, '      "median": {"type": "number"}, "min": {"type": "number"},')
    call add_line(text, '      "max": {"type": "number"}}},')
    call add_line(text, '    "memory_summary": {"type": "object", "required":')
    call add_line(text, '      ["unit", "count", "mean", "stddev", "median", "min", "max"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"unit": {"const": "byte"},')
    call add_line(text, '      "count": {"type": "integer", "minimum": 1},')
    call add_line(text, '      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},')
    call add_line(text, '      "median": {"type": "number"}, "min": {"type": "number"},')
    call add_line(text, '      "max": {"type": "number"}}},')
    call add_line(text, '    "counter_summary": {"type": "object", "required":')
    call add_line(text, '      ["count", "mean", "stddev", "median", "min", "max"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"count": {"type": "integer", "minimum": 1},')
    call add_line(text, '      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},')
    call add_line(text, '      "median": {"type": "number"}, "min": {"type": "number"},')
    call add_line(text, '      "max": {"type": "number"}}}')
    call add_line(text, '  }')
    call add_line(text, '}')
    text = text(1:len(text) - 1)
  end function benchmark_result_schema_text

end module mcp_bench_mod
