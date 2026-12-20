module export_mod
  use, intrinsic :: iso_c_binding
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use, intrinsic :: iso_fortran_env, only: real64, int64, output_unit
  use report_mod, only: command_result_t, env_pair_t, result_metric_present, &
                        result_metric_complete, result_metric_run_count, &
                        result_counter_value
  use metrics_mod, only: metric_count, metric_wall_clock, metric_cpu, metric_user, &
                         metric_system, metric_memory_peak_resident, metric_cpu_cycles, &
                         metric_instructions, metric_cache_references, metric_cache_misses, &
                         metric_branch_misses, metric_selection_t, metric_name, &
                         metric_label, metric_export_label, metric_json_unit, metric_direction, &
                         metric_is_counter, metric_selection_symbol, metric_scaled_value, &
                         select_metric_unit, format_metric_markdown_value, normalize_fixed
  use parameters_mod, only: parameter_value_t, sorted_parameter_order
  use string_builder_mod, only: string_builder_t, sb_init, sb_reset, &
                                sb_append, sb_append_char, sb_to_string
  use os_bindings, only: get_platform, c_errno_location
  implicit none
  private
  public :: json_escape, csv_field, format_number, format_display_number, format_utc, &
            markdown_command, format_json, format_csv, format_markdown, &
            format_asciidoc, format_orgmode, current_epoch, create_export_file, &
            write_json_export, write_csv_export, write_markdown_export, &
            write_asciidoc_export, write_orgmode_export

  integer, parameter :: json_chunk_size = 65536
  integer, parameter :: json_metric_order(metric_count) = [ &
       metric_wall_clock, metric_cpu, metric_user, metric_system, &
       metric_memory_peak_resident, metric_cpu_cycles, metric_instructions, &
       metric_cache_references, metric_cache_misses, metric_branch_misses]
  ! Summary keys are emitted in alphabetical metric-name order, matching the
  ! reference BTreeMap iteration.
  integer, parameter :: json_summary_order(metric_count) = [ &
       metric_branch_misses, metric_cache_misses, metric_cache_references, &
       metric_cpu_cycles, metric_instructions, metric_memory_peak_resident, &
       metric_cpu, metric_system, metric_user, metric_wall_clock]

  interface
    function c_time(tloc) bind(c, name="time") result(t)
      import :: c_ptr, c_long
      type(c_ptr), value :: tloc
      integer(c_long) :: t
    end function c_time

    function c_strerror(errnum) bind(c, name="strerror") result(text)
      import :: c_int, c_ptr
      integer(c_int), value :: errnum
      type(c_ptr) :: text
    end function c_strerror

    function c_strlen(text) bind(c, name="strlen") result(length)
      import :: c_ptr, c_size_t
      type(c_ptr), value :: text
      integer(c_size_t) :: length
    end function c_strlen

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
  end interface

contains

  pure function result_has_parameters(result) result(has)
    type(command_result_t), intent(in) :: result
    logical :: has

    has = .false.
    if (allocated(result%parameters)) has = size(result%parameters) > 0
  end function result_has_parameters

  pure function result_has_environment(result) result(has)
    type(command_result_t), intent(in) :: result
    logical :: has

    has = .false.
    if (allocated(result%environment)) has = size(result%environment) > 0
  end function result_has_environment

  pure function sorted_env_order(env) result(order)
    type(env_pair_t), intent(in) :: env(:)
    integer, allocatable :: order(:)
    integer :: i, j, key

    allocate(order(size(env)))
    do i = 1, size(env)
       order(i) = i
    end do
    do i = 2, size(order)
       key = order(i)
       j = i - 1
       do while (j >= 1)
          if (env(order(j))%name <= env(key)%name) exit
          order(j + 1) = order(j)
          j = j - 1
       end do
       order(j + 1) = key
    end do
  end function sorted_env_order

  pure subroutine find_parameter(params, name, value, found)
    type(parameter_value_t), intent(in) :: params(:)
    character(len=*), intent(in) :: name
    character(len=:), allocatable, intent(out) :: value
    logical, intent(out) :: found
    integer :: i

    value = ''
    found = .false.
    do i = 1, size(params)
       if (params(i)%name == name) then
          value = params(i)%value
          found = .true.
          return
       end if
    end do
  end subroutine find_parameter

  function current_epoch() result(epoch)
    integer(int64) :: epoch

    epoch = int(c_time(c_null_ptr), int64)
  end function current_epoch

  pure function int_to_str(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int_to_str

  pure function int64_to_str(value) result(text)
    integer(int64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int64_to_str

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

  function current_errno() result(err)
    integer :: err
    type(c_ptr) :: err_ptr
    integer(c_int), pointer :: err_value

    err_ptr = c_errno_location()
    call c_f_pointer(err_ptr, err_value)
    err = int(err_value)
  end function current_errno

  subroutine open_export_stream(path, stream, status_code, message)
    character(len=*), intent(in) :: path
    type(c_ptr), intent(out) :: stream
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    character(kind=c_char), allocatable :: c_path(:), c_mode(:)
    integer :: i, n

    status_code = 0
    message = ''
    n = len(path)
    allocate(c_path(n + 1))
    do i = 1, n
       c_path(i) = path(i:i)
    end do
    c_path(n + 1) = c_null_char
    allocate(c_mode(2))
    c_mode(1) = 'w'
    c_mode(2) = c_null_char
    stream = c_fopen(c_path, c_mode)
    if (.not. c_associated(stream)) then
       status_code = 1
       message = create_error_message(path, current_errno())
    end if
  end subroutine open_export_stream

  subroutine close_export_stream(stream)
    type(c_ptr), intent(in) :: stream
    integer(c_int) :: rc

    rc = c_fclose(stream)
  end subroutine close_export_stream

  subroutine write_stream_text(stream, path, text, status_code, message)
    type(c_ptr), intent(in) :: stream
    character(len=*), intent(in) :: path, text
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    integer(c_size_t) :: count, written

    status_code = 0
    message = ''
    count = int(len(text), c_size_t)
    if (count == 0_c_size_t) return
    written = c_fwrite(text, 1_c_size_t, count, stream)
    if (written /= count) then
       status_code = 1
       message = write_error_message(path, current_errno())
    end if
  end subroutine write_stream_text

  subroutine finish_export_stream(stream, path, status_code, message)
    type(c_ptr), intent(in) :: stream
    character(len=*), intent(in) :: path
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    integer(c_int) :: rc

    status_code = 0
    message = ''
    rc = c_fflush(stream)
    if (rc /= 0) then
       status_code = 1
       message = write_error_message(path, current_errno())
       call close_export_stream(stream)
       return
    end if
    rc = c_fclose(stream)
    if (rc /= 0) then
       status_code = 1
       message = write_error_message(path, current_errno())
    end if
  end subroutine finish_export_stream

  function create_error_message(path, err) result(text)
    character(len=*), intent(in) :: path
    integer, intent(in) :: err
    character(len=:), allocatable :: text

    text = "Could not create export file '" // path // "': " // errno_text(err) // &
           ' (os error ' // int_to_str(err) // ')'
  end function create_error_message

  function write_error_message(path, err) result(text)
    character(len=*), intent(in) :: path
    integer, intent(in) :: err
    character(len=:), allocatable :: text

    text = "Failed to export results to '" // path // "': " // errno_text(err) // &
           ' (os error ' // int_to_str(err) // ')'
  end function write_error_message

  pure function is_zero(value) result(z)
    real(real64), intent(in) :: value
    logical :: z
    z = abs(value) < tiny(1.0_real64)
  end function is_zero

  pure function same_real(a, b) result(equal)
    real(real64), intent(in) :: a, b
    logical :: equal
    equal = transfer(a, 0_int64) == transfer(b, 0_int64)
  end function same_real

  pure function result_run_count(result) result(count)
    type(command_result_t), intent(in) :: result
    integer :: count

    count = result_metric_run_count(result)
  end function result_run_count

  pure function metric_sample_value(result, metric, index) result(value)
    type(command_result_t), intent(in) :: result
    integer, intent(in) :: metric, index
    real(real64) :: value

    value = 0.0_real64
    if (allocated(result%metrics(metric)%samples)) then
       if (index >= 1 .and. index <= size(result%metrics(metric)%samples)) then
          value = result%metrics(metric)%samples(index)
       end if
    end if
  end function metric_sample_value

  pure function json_escape(text) result(out)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: out
    type(string_builder_t) :: builder
    character(len=1) :: c
    character(len=6) :: unicode_escape
    integer :: i, code

    call sb_init(builder, len(text))
    do i = 1, len(text)
       c = text(i:i)
       code = iachar(c)
       if (code == 34) then
          call sb_append(builder, '\"')
       else if (code == 92) then
          call sb_append(builder, '\\')
       else if (code < 32) then
          select case (code)
          case (8)
             call sb_append(builder, '\b')
          case (9)
             call sb_append(builder, '\t')
          case (10)
             call sb_append(builder, '\n')
          case (12)
             call sb_append(builder, '\f')
          case (13)
             call sb_append(builder, '\r')
          case default
             unicode_escape = '\u00' // hex_digit(code / 16) // hex_digit(mod(code, 16))
             call sb_append(builder, unicode_escape)
          end select
       else
          call sb_append_char(builder, c)
       end if
    end do
    out = sb_to_string(builder)
  end function json_escape

  pure function hex_digit(value) result(c)
    integer, intent(in) :: value
    character(len=1) :: c
    character(len=16), parameter :: digits = '0123456789ABCDEF'
    c = digits(value + 1:value + 1)
  end function hex_digit

  pure function csv_field(text) result(out)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: out
    type(string_builder_t) :: builder
    logical :: needs_quotes
    integer :: i, code

    needs_quotes = .false.
    do i = 1, len(text)
       code = iachar(text(i:i))
       if (code == 44 .or. code == 34 .or. code == 13 .or. code == 10) then
          needs_quotes = .true.
          exit
       end if
    end do
    if (.not. needs_quotes) then
       out = text
       return
    end if
    call sb_init(builder, len(text) + 2)
    call sb_append_char(builder, '"')
    do i = 1, len(text)
       if (text(i:i) == '"') then
          call sb_append(builder, '""')
       else
          call sb_append_char(builder, text(i:i))
       end if
    end do
    call sb_append_char(builder, '"')
    out = sb_to_string(builder)
  end function csv_field

  pure function format_number(value) result(text)
    ! JSON float notation: shortest round-trip decimal, matching serde_json/ryu.
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text

    text = format_shortest_decimal(value, .true.)
  end function format_number

  pure function format_display_number(value) result(text)
    ! CSV float notation: shortest round-trip decimal, matching Rust f64 Display.
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text

    text = format_shortest_decimal(value, .false.)
  end function format_display_number

  pure function format_shortest_decimal(value, json_style) result(text)
    real(real64), intent(in) :: value
    logical, intent(in) :: json_style
    character(len=:), allocatable :: text
    character(len=64) :: buffer
    character(len=:), allocatable :: formatted, fmt, mantissa, digits, exp_part
    character(len=:), allocatable :: intpart, frac, sign_prefix
    character(len=1) :: exp_sign
    real(real64) :: magnitude, parsed
    integer :: p, ios, epos, i, exp10, digit, j, dlen
    logical :: negative

    if (is_zero(value)) then
       if (json_style) then
          text = '0.0'
       else
          text = '0'
       end if
       return
    end if
    negative = value < 0.0_real64
    magnitude = abs(value)
    if (.not. ieee_is_finite(magnitude)) then
       write(buffer, '(G0)') value
       text = trim(adjustl(buffer))
       return
    end if

    formatted = ''
    do p = 1, 17
       fmt = '(ES40.' // int_to_str(p - 1) // 'E3)'
       write(buffer, fmt) magnitude
       formatted = trim(adjustl(buffer))
       read(formatted, *, iostat=ios) parsed
       if (ios == 0 .and. same_real(parsed, magnitude)) exit
    end do
    if (p > 17) p = 17
    if (len(formatted) == 0) then
       fmt = '(ES40.16E3)'
       write(buffer, fmt) magnitude
       formatted = trim(adjustl(buffer))
    end if

    epos = index(formatted, 'E')
    if (epos == 0) epos = index(formatted, 'e')
    if (epos == 0) then
       if (json_style) then
          text = '0.0'
       else
          text = '0'
       end if
       return
    end if
    mantissa = formatted(1:epos - 1)
    exp_part = formatted(epos + 1:)
    digits = ''
    do i = 1, len(mantissa)
       if (mantissa(i:i) >= '0' .and. mantissa(i:i) <= '9') then
          digits = digits // mantissa(i:i)
       end if
    end do
    if (len(digits) == 0) then
       if (json_style) then
          text = '0.0'
       else
          text = '0'
       end if
       return
    end if
    exp_sign = '+'
    j = 1
    if (len(exp_part) >= 1) then
       if (exp_part(1:1) == '-' .or. exp_part(1:1) == '+') then
          exp_sign = exp_part(1:1)
          j = 2
       end if
    end if
    exp10 = 0
    do while (j <= len(exp_part))
       if (exp_part(j:j) < '0' .or. exp_part(j:j) > '9') exit
       digit = iachar(exp_part(j:j)) - iachar('0')
       exp10 = exp10 * 10 + digit
       j = j + 1
    end do
    if (exp_sign == '-') exp10 = -exp10

    do while (len(digits) > 1)
       if (digits(len(digits):len(digits)) /= '0') exit
       digits = digits(1:len(digits) - 1)
    end do
    if (negative) then
       sign_prefix = '-'
    else
       sign_prefix = ''
    end if

    if (json_style .and. (exp10 < -5 .or. exp10 >= 16)) then
       if (len(digits) == 1) then
          mantissa = digits
       else
          mantissa = digits(1:1) // '.' // digits(2:)
       end if
       if (exp10 >= 0) then
          text = sign_prefix // mantissa // 'e+' // int_to_str(exp10)
       else
          text = sign_prefix // mantissa // 'e-' // int_to_str(-exp10)
       end if
       return
    end if

    dlen = len(digits)
    if (exp10 >= 0) then
       if (exp10 + 1 >= dlen) then
          intpart = digits // repeat('0', exp10 + 1 - dlen)
          frac = ''
       else
          intpart = digits(1:exp10 + 1)
          frac = digits(exp10 + 2:dlen)
       end if
    else
       intpart = '0'
       frac = repeat('0', -exp10 - 1) // digits
    end if
    do while (len(frac) > 0)
       if (frac(len(frac):len(frac)) /= '0') exit
       frac = frac(1:len(frac) - 1)
    end do
    if (json_style) then
       if (len(frac) == 0) then
          text = sign_prefix // intpart // '.0'
       else
          text = sign_prefix // intpart // '.' // frac
       end if
    else
       if (len(frac) == 0) then
          text = sign_prefix // intpart
       else
          text = sign_prefix // intpart // '.' // frac
       end if
    end if
  end function format_shortest_decimal

  pure function floor_div_i64(a, b) result(q)
    integer(int64), intent(in) :: a, b
    integer(int64) :: q, r

    q = a / b
    r = mod(a, b)
    if (r /= 0_int64 .and. ((a < 0_int64) .neqv. (b < 0_int64))) then
       q = q - 1_int64
    end if
  end function floor_div_i64

  pure function format_utc(epoch) result(text)
    integer(int64), intent(in) :: epoch
    character(len=:), allocatable :: text
    integer(int64) :: days, secs, z, era, doe, yoe, y, doy, mp, d, m
    integer :: hour, minute, second
    character(len=40) :: buffer

    days = floor_div_i64(epoch, 86400_int64)
    secs = epoch - days * 86400_int64
    hour = int(secs / 3600_int64)
    minute = int(mod(secs, 3600_int64) / 60_int64)
    second = int(mod(secs, 60_int64))

    z = days + 719468_int64
    era = floor_div_i64(z, 146097_int64)
    doe = z - era * 146097_int64
    yoe = (doe - doe / 1460_int64 + doe / 36524_int64 - doe / 146096_int64) / 365_int64
    y = yoe + era * 400_int64
    doy = doe - (365_int64 * yoe + yoe / 4_int64 - yoe / 100_int64)
    mp = (5_int64 * doy + 2_int64) / 153_int64
    d = doy - (153_int64 * mp + 2_int64) / 5_int64 + 1_int64
    if (mp < 10_int64) then
       m = mp + 3_int64
    else
       m = mp - 9_int64
    end if
    if (m <= 2_int64) y = y + 1_int64

    write(buffer, '(I4.4,"-",I2.2,"-",I2.2,"T",I2.2,":",I2.2,":",I2.2,"Z")') &
         int(y), int(m), int(d), hour, minute, second
    text = trim(buffer)
  end function format_utc

  pure function format_change(mean_value, reference_mean) result(text)
    real(real64), intent(in) :: mean_value, reference_mean
    character(len=:), allocatable :: text
    character(len=64) :: buffer
    real(real64) :: change

    if (is_zero(reference_mean)) then
       text = 'N/A'
       return
    end if
    change = 100.0_real64 * (mean_value / reference_mean - 1.0_real64)
    write(buffer, '(SP,F0.1)') change
    text = normalize_fixed(buffer)
    if (text == '+0.0' .or. text == '-0.0') text = '0.0'
    text = text // '%'
  end function format_change

  pure function format_factor(mean_value, reference_mean, metric) result(text)
    real(real64), intent(in) :: mean_value, reference_mean
    integer, intent(in) :: metric
    character(len=:), allocatable :: text
    character(len=64) :: buffer
    character(len=:), allocatable :: factor_text
    real(real64) :: factor
    logical :: decrease

    text = ''
    if (reference_mean <= 0.0_real64) return
    if (.not. (mean_value >= 1.3_real64 * reference_mean .or. &
               mean_value <= 0.7_real64 * reference_mean)) return
    decrease = mean_value < reference_mean
    if (decrease .and. is_zero(mean_value)) then
       factor_text = char(226) // char(136) // char(158)
    else
       if (decrease) then
          factor = reference_mean / mean_value
       else
          factor = mean_value / reference_mean
       end if
       if (.not. ieee_is_finite(factor)) then
          factor_text = char(226) // char(136) // char(158)
       else
          write(buffer, '(F0.1)') factor
          factor_text = normalize_fixed(buffer)
       end if
    end if
    text = '(' // factor_text // 'x ' // metric_direction(metric, decrease) // ')'
  end function format_factor

  pure function escape_markup_pipes(command) result(out)
    character(len=*), intent(in) :: command
    character(len=:), allocatable :: out
    type(string_builder_t) :: escape_builder
    integer :: i

    call sb_init(escape_builder, len(command) + 2)
    do i = 1, len(command)
       if (command(i:i) == '|') then
          call sb_append(escape_builder, '\|')
       else
          call sb_append_char(escape_builder, command(i:i))
       end if
    end do
    out = sb_to_string(escape_builder)
  end function escape_markup_pipes

  pure function markdown_command(command) result(out)
    character(len=*), intent(in) :: command
    character(len=:), allocatable :: out
    character(len=:), allocatable :: escaped

    escaped = escape_markup_pipes(command)
    out = markdown_command_escaped(escaped)
  end function markdown_command

  pure function markdown_command_escaped(escaped) result(out)
    character(len=*), intent(in) :: escaped
    character(len=:), allocatable :: out
    type(string_builder_t) :: wrap_builder
    character(len=:), allocatable :: delimiter
    integer :: i, run_length, max_run

    max_run = 0
    run_length = 0
    do i = 1, len(escaped)
       if (escaped(i:i) == '`') then
          run_length = run_length + 1
          if (run_length > max_run) max_run = run_length
       else
          run_length = 0
       end if
    end do
    call sb_init(wrap_builder, len(escaped) + 8)
    if (max_run == 0) then
       call sb_append_char(wrap_builder, '`')
       call sb_append(wrap_builder, escaped)
       call sb_append_char(wrap_builder, '`')
    else
       delimiter = repeat('`', max_run + 1)
       call sb_append(wrap_builder, delimiter)
       call sb_append_char(wrap_builder, ' ')
       call sb_append(wrap_builder, escaped)
       call sb_append_char(wrap_builder, ' ')
       call sb_append(wrap_builder, delimiter)
    end if
    out = sb_to_string(wrap_builder)
  end function markdown_command_escaped

  pure function result_display_name(result) result(name)
    type(command_result_t), intent(in) :: result
    character(len=:), allocatable :: name

    if (allocated(result%display_text)) then
       name = result%display_text
    else
       name = result%command_text
    end if
  end function result_display_name

  pure function result_export_name(result) result(name)
    type(command_result_t), intent(in) :: result
    character(len=:), allocatable :: name

    if (allocated(result%name)) then
       name = result%name
    else
       name = result%command_text
    end if
  end function result_export_name

  function format_markup_impl(results, style, primary_metric, use_unit, unit_input, &
                                   status, message) result(text)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in) :: style, primary_metric
    logical, intent(in) :: use_unit
    character(len=*), intent(in) :: unit_input
    integer, intent(out) :: status
    character(len=:), allocatable, intent(out) :: message
    character(len=:), allocatable :: text
    character(len=:), allocatable :: unit_symbol, mean_cell, stddev_cell
    character(len=:), allocatable :: change_cell, factor_cell, display_command
    character(len=:), allocatable :: escaped, command_cell, label
    character(len=:), allocatable :: nl
    type(string_builder_t) :: builder
    real(real64) :: unit_source
    integer :: i, count

    status = 0
    message = ''
    nl = achar(10)
    do i = 1, size(results)
       if (.not. result_metric_complete(results(i), primary_metric)) then
          status = 1
          message = "Metric '" // metric_name(primary_metric) // &
               "' is unavailable for '" // result_export_name(results(i)) // "'"
          text = ''
          return
       end if
    end do

    if (use_unit .and. len(unit_input) > 0) then
       unit_symbol = unit_input
    else
       unit_source = 0.0_real64
       do i = 1, size(results)
          if (.not. is_zero(results(i)%metrics(primary_metric)%mean)) then
             unit_source = results(i)%metrics(primary_metric)%mean
             exit
          end if
       end do
       call select_metric_unit(primary_metric, unit_source, unit_symbol)
    end if
    label = metric_export_label(primary_metric)

    call sb_init(builder)
    if (style == 1) then
       call sb_append(builder, '| Command | Mean ' // label // ' [' // &
            unit_symbol // '] | Change | Factor |' // nl)
       call sb_append(builder, '|:---|---:|---:|:---|' // nl)
    else if (style == 2) then
       call sb_append(builder, '[cols="<,>,>,<"]' // nl)
       call sb_append(builder, '|===' // nl)
       call sb_append(builder, '| Command' // nl)
       call sb_append(builder, '| Mean ' // label // ' [' // unit_symbol // ']' // nl)
       call sb_append(builder, '| Change' // nl)
       call sb_append(builder, '| Factor' // nl)
    else
       call sb_append(builder, '| Command  |  Mean ' // label // ' [' // &
            unit_symbol // '] |  Change |  Factor |' // nl)
       call sb_append(builder, '|--+--+--+--|' // nl)
    end if

    do i = 1, size(results)
       mean_cell = format_metric_markdown_value(primary_metric, &
            results(i)%metrics(primary_metric)%mean, unit_symbol)
       count = result_run_count(results(i))
       if (count > 1) then
          stddev_cell = format_metric_markdown_value(primary_metric, &
               results(i)%metrics(primary_metric)%stddev, unit_symbol)
          mean_cell = mean_cell // ' ' // char(194) // char(177) // ' ' // stddev_cell
       end if
       if (i == 1) then
          change_cell = ''
          factor_cell = ''
       else
          change_cell = format_change(results(i)%metrics(primary_metric)%mean, &
                                      results(1)%metrics(primary_metric)%mean)
          factor_cell = format_factor(results(i)%metrics(primary_metric)%mean, &
                                      results(1)%metrics(primary_metric)%mean, &
                                      primary_metric)
       end if
       display_command = result_display_name(results(i))
       escaped = escape_markup_pipes(display_command)
       if (style == 1) then
          command_cell = markdown_command_escaped(escaped)
          call sb_append(builder, '| ' // command_cell // ' | ' // mean_cell // &
               ' | ' // change_cell // ' | ' // factor_cell // ' |' // nl)
       else if (style == 2) then
          command_cell = '`' // escaped // '`'
          call sb_append(builder, nl)
          call sb_append(builder, '| ' // command_cell // nl)
          call sb_append(builder, '| ' // mean_cell // nl)
          if (len(change_cell) > 0) then
             call sb_append(builder, '| ' // change_cell // nl)
          else
             call sb_append(builder, '|' // nl)
          end if
          if (len(factor_cell) > 0) then
             call sb_append(builder, '| ' // factor_cell // nl)
          else
             call sb_append(builder, '|' // nl)
          end if
       else
          command_cell = '=' // escaped // '='
          call sb_append(builder, '| ' // command_cell // '  |  ' // mean_cell // &
               ' |  ' // change_cell // ' |  ' // factor_cell // ' |' // nl)
       end if
    end do
    if (style == 2) call sb_append(builder, '|===' // nl)
    text = sb_to_string(builder)
  end function format_markup_impl

  function format_markdown(results, primary, primary_unit, status, message) result(text)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in), optional :: primary
    character(len=*), intent(in), optional :: primary_unit
    integer, intent(out), optional :: status
    character(len=:), allocatable, intent(out), optional :: message
    character(len=:), allocatable :: text, msg, unit_input
    integer :: primary_metric, st
    logical :: use_unit

    if (present(primary)) then
       primary_metric = primary
    else
       primary_metric = metric_wall_clock
    end if
    use_unit = .false.
    unit_input = ''
    if (present(primary_unit)) then
       if (len(primary_unit) > 0) then
          use_unit = .true.
          unit_input = primary_unit
       end if
    end if
    text = format_markup_impl(results, 1, primary_metric, use_unit, unit_input, st, msg)
    if (present(status)) status = st
    if (present(message)) message = msg
  end function format_markdown

  function format_asciidoc(results, primary, primary_unit, status, message) result(text)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in), optional :: primary
    character(len=*), intent(in), optional :: primary_unit
    integer, intent(out), optional :: status
    character(len=:), allocatable, intent(out), optional :: message
    character(len=:), allocatable :: text, msg, unit_input
    integer :: primary_metric, st
    logical :: use_unit

    if (present(primary)) then
       primary_metric = primary
    else
       primary_metric = metric_wall_clock
    end if
    use_unit = .false.
    unit_input = ''
    if (present(primary_unit)) then
       if (len(primary_unit) > 0) then
          use_unit = .true.
          unit_input = primary_unit
       end if
    end if
    text = format_markup_impl(results, 2, primary_metric, use_unit, unit_input, st, msg)
    if (present(status)) status = st
    if (present(message)) message = msg
  end function format_asciidoc

  function format_orgmode(results, primary, primary_unit, status, message) result(text)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in), optional :: primary
    character(len=*), intent(in), optional :: primary_unit
    integer, intent(out), optional :: status
    character(len=:), allocatable, intent(out), optional :: message
    character(len=:), allocatable :: text, msg, unit_input
    integer :: primary_metric, st
    logical :: use_unit

    if (present(primary)) then
       primary_metric = primary
    else
       primary_metric = metric_wall_clock
    end if
    use_unit = .false.
    unit_input = ''
    if (present(primary_unit)) then
       if (len(primary_unit) > 0) then
          use_unit = .true.
          unit_input = primary_unit
       end if
    end if
    text = format_markup_impl(results, 3, primary_metric, use_unit, unit_input, st, msg)
    if (present(status)) status = st
    if (present(message)) message = msg
  end function format_orgmode

  pure function format_csv(results, metrics) result(text)
    type(command_result_t), intent(in) :: results(:)
    type(metric_selection_t), intent(in), optional :: metrics(:)
    character(len=:), allocatable :: text
    character(len=:), allocatable :: param_value, param_name, name
    type(string_builder_t) :: builder
    type(metric_selection_t), allocatable :: selected(:), kept(:)
    integer, allocatable :: order(:)
    integer :: i, k, count, metric, filtered_count
    logical :: has_params, found, included, complete

    if (present(metrics)) then
       allocate(selected(size(metrics)))
       selected = metrics
    else
       allocate(selected(2))
       selected(1)%metric = metric_wall_clock
       selected(1)%scale = 1.0_real64
       selected(2)%metric = metric_memory_peak_resident
       selected(2)%scale = 1.0_real64
    end if

    allocate(kept(max(size(selected), 1)))
    filtered_count = 0
    do k = 1, size(selected)
       included = .false.
       do i = 1, size(results)
          if (result_metric_complete(results(i), selected(k)%metric)) then
             included = .true.
             exit
          end if
       end do
       if (included) then
          filtered_count = filtered_count + 1
          kept(filtered_count) = selected(k)
       end if
    end do
    deallocate(selected)
    allocate(selected(filtered_count))
    do k = 1, filtered_count
       selected(k) = kept(k)
    end do
    deallocate(kept)

    call sb_init(builder)
    call sb_append(builder, 'command')
    do k = 1, size(selected)
       name = metric_name(selected(k)%metric)
       call sb_append_char(builder, ',')
       call sb_append(builder, name // '_unit,' // name // '_mean,' // &
                       name // '_stddev,' // name // '_median,' // &
                       name // '_min,' // name // '_max')
    end do
    has_params = .false.
    if (size(results) > 0) then
       if (result_has_parameters(results(1))) then
          has_params = .true.
          order = sorted_parameter_order(results(1)%parameters)
          do k = 1, size(order)
             param_name = 'parameter_' // results(1)%parameters(order(k))%name
             call sb_append_char(builder, ',')
             call sb_append(builder, csv_field(param_name))
          end do
       end if
    end if
    call sb_append_char(builder, achar(10))
    do i = 1, size(results)
       count = result_run_count(results(i))
       if (allocated(results(i)%name)) then
          call sb_append(builder, csv_field(results(i)%name))
       else
          call sb_append(builder, csv_field(results(i)%command_text))
       end if
       do k = 1, size(selected)
          metric = selected(k)%metric
          complete = result_metric_complete(results(i), metric)
          call sb_append_char(builder, ',')
          call sb_append(builder, metric_selection_symbol(selected(k)))
          call sb_append_char(builder, ',')
          if (complete) then
             call sb_append(builder, format_display_number(metric_scaled_value(selected(k), &
                  results(i)%metrics(metric)%mean)))
          end if
          call sb_append_char(builder, ',')
          if (complete .and. count > 1) then
             call sb_append(builder, format_display_number(metric_scaled_value(selected(k), &
                  results(i)%metrics(metric)%stddev)))
          end if
          call sb_append_char(builder, ',')
          if (complete) then
             call sb_append(builder, format_display_number(metric_scaled_value(selected(k), &
                  results(i)%metrics(metric)%median)))
          end if
          call sb_append_char(builder, ',')
          if (complete) then
             call sb_append(builder, format_display_number(metric_scaled_value(selected(k), &
                  results(i)%metrics(metric)%minimum)))
          end if
          call sb_append_char(builder, ',')
          if (complete) then
             call sb_append(builder, format_display_number(metric_scaled_value(selected(k), &
                  results(i)%metrics(metric)%maximum)))
          end if
       end do
       if (has_params) then
          do k = 1, size(order)
             param_name = results(1)%parameters(order(k))%name
             found = .false.
             param_value = ''
             if (allocated(results(i)%parameters)) then
                call find_parameter(results(i)%parameters, param_name, param_value, found)
             end if
             call sb_append_char(builder, ',')
             if (found) then
                call sb_append(builder, csv_field(param_value))
             end if
          end do
       end if
       call sb_append_char(builder, achar(10))
    end do
    text = sb_to_string(builder)
  end function format_csv

  pure subroutine append_json_header(builder, start_time, os_name, arch_name, primary_metric)
    type(string_builder_t), intent(inout) :: builder
    character(len=*), intent(in) :: start_time, os_name, arch_name
    integer, intent(in) :: primary_metric

    call sb_append(builder, '{')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '  "schema_version": 2,')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '  "metadata": {')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '    "hyperfart_version": "0.1.0",')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '    "start_time": "')
    call sb_append(builder, json_escape(start_time))
    call sb_append(builder, '",')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '    "platform": {')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '      "os": "')
    call sb_append(builder, json_escape(os_name))
    call sb_append(builder, '",')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '      "architecture": "')
    call sb_append(builder, json_escape(arch_name))
    call sb_append(builder, '"')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '    }')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '  },')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '  "primary_metric": "')
    call sb_append(builder, json_escape(metric_name(primary_metric)))
    call sb_append(builder, '",')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '  "results": [')
  end subroutine append_json_header

  pure subroutine append_json_result_start(builder, result_index, result)
    type(string_builder_t), intent(inout) :: builder
    integer, intent(in) :: result_index
    type(command_result_t), intent(in) :: result

    if (result_index > 1) call sb_append_char(builder, ',')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '    {')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '      "command": "')
    call sb_append(builder, json_escape(result%command_text))
    call sb_append(builder, '",')
    call sb_append_char(builder, achar(10))
    if (allocated(result%name)) then
       if (result%name /= result%command_text) then
          call sb_append(builder, '      "name": "')
          call sb_append(builder, json_escape(result%name))
          call sb_append(builder, '",')
          call sb_append_char(builder, achar(10))
       end if
    end if
    call sb_append(builder, '      "measurements": [')
  end subroutine append_json_result_start

  pure function sample_exit_code_text(result, index) result(text)
    type(command_result_t), intent(in) :: result
    integer, intent(in) :: index
    character(len=:), allocatable :: text

    if (allocated(result%exit_codes)) then
       if (index <= size(result%exit_codes)) then
          text = int_to_str(result%exit_codes(index))
       else
          text = '0'
       end if
    else
       text = '0'
    end if
  end function sample_exit_code_text

  pure subroutine append_json_measurement(builder, result, index)
    type(string_builder_t), intent(inout) :: builder
    type(command_result_t), intent(in) :: result
    integer, intent(in) :: index
    character(len=:), allocatable :: exit_code_text
    integer :: k, metric

    if (index > 1) call sb_append_char(builder, ',')
    exit_code_text = sample_exit_code_text(result, index)
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '        {')
    call sb_append_char(builder, achar(10))
    do k = 1, metric_count
       metric = json_metric_order(k)
       if (metric_is_counter(metric)) then
          if (.not. result_metric_present(result, metric, index)) cycle
          call sb_append(builder, '          "' // metric_name(metric) // '": {')
          call sb_append_char(builder, achar(10))
          call sb_append(builder, '            "value": ')
          call sb_append(builder, int64_to_str(result_counter_value(result, metric, index)))
          call sb_append_char(builder, achar(10))
          call sb_append(builder, '          },')
          call sb_append_char(builder, achar(10))
          cycle
       end if
       call sb_append(builder, '          "' // metric_name(metric) // '": {')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '            "value": ')
       call sb_append(builder, format_number(metric_sample_value(result, metric, index)))
       call sb_append(builder, ',')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '            "unit": "' // metric_json_unit(metric) // '"')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '          },')
       call sb_append_char(builder, achar(10))
    end do
    call sb_append(builder, '          "exit_code": ')
    call sb_append(builder, exit_code_text)
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '        }')
  end subroutine append_json_measurement

  pure subroutine append_json_result_end(builder, result)
    type(string_builder_t), intent(inout) :: builder
    type(command_result_t), intent(in) :: result
    integer, allocatable :: order(:), env_order(:)
    integer :: k, param_index, count, metric, j, later_metric
    logical :: later

    count = result_run_count(result)
    if (count > 0) call sb_append_char(builder, achar(10))
    call sb_append(builder, '      ]')
    if (result_has_parameters(result)) then
       order = sorted_parameter_order(result%parameters)
       call sb_append(builder, ',')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '      "parameters": {')
       call sb_append_char(builder, achar(10))
       do k = 1, size(order)
          if (k > 1) then
             call sb_append_char(builder, ',')
             call sb_append_char(builder, achar(10))
          end if
          param_index = order(k)
          call sb_append(builder, '        "')
          call sb_append(builder, json_escape(result%parameters(param_index)%name))
          call sb_append(builder, '": {')
          call sb_append_char(builder, achar(10))
          call sb_append(builder, '          "value": "')
          call sb_append(builder, json_escape(result%parameters(param_index)%value))
          call sb_append(builder, '"')
          call sb_append_char(builder, achar(10))
          call sb_append(builder, '        }')
       end do
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '      }')
    end if
    if (result_has_environment(result)) then
       env_order = sorted_env_order(result%environment)
       call sb_append(builder, ',')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '      "environment": {')
       call sb_append_char(builder, achar(10))
       do k = 1, size(env_order)
          if (k > 1) then
             call sb_append_char(builder, ',')
             call sb_append_char(builder, achar(10))
          end if
          param_index = env_order(k)
          call sb_append(builder, '        "')
          call sb_append(builder, json_escape(result%environment(param_index)%name))
          call sb_append(builder, '": "')
          call sb_append(builder, json_escape(result%environment(param_index)%value))
          call sb_append(builder, '"')
       end do
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '      }')
    end if
    call sb_append(builder, ',')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '      "summary": {')
    call sb_append_char(builder, achar(10))
    do k = 1, metric_count
       metric = json_summary_order(k)
       if (.not. result_metric_complete(result, metric)) cycle
       call sb_append(builder, '        "' // metric_name(metric) // '": {')
       call sb_append_char(builder, achar(10))
       if (.not. metric_is_counter(metric)) then
          call sb_append(builder, '          "unit": "' // metric_json_unit(metric) // '",')
          call sb_append_char(builder, achar(10))
       end if
       call sb_append(builder, '          "count": ')
       call sb_append(builder, int_to_str(count))
       call sb_append(builder, ',')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '          "mean": ')
       call sb_append(builder, format_number(result%metrics(metric)%mean))
       call sb_append(builder, ',')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '          "stddev": ')
       if (count == 1) then
          call sb_append(builder, 'null')
       else
          call sb_append(builder, format_number(result%metrics(metric)%stddev))
       end if
       call sb_append(builder, ',')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '          "median": ')
       call sb_append(builder, format_number(result%metrics(metric)%median))
       call sb_append(builder, ',')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '          "min": ')
       call sb_append(builder, format_number(result%metrics(metric)%minimum))
       call sb_append(builder, ',')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '          "max": ')
       call sb_append(builder, format_number(result%metrics(metric)%maximum))
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '        }')
       later = .false.
       do j = k + 1, metric_count
          later_metric = json_summary_order(j)
          if (.not. result_metric_complete(result, later_metric)) cycle
          later = .true.
          exit
       end do
       if (later) call sb_append_char(builder, ',')
       call sb_append_char(builder, achar(10))
    end do
    call sb_append(builder, '      }')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '    }')
  end subroutine append_json_result_end

  pure subroutine append_json_footer(builder, result_count)
    type(string_builder_t), intent(inout) :: builder
    integer, intent(in) :: result_count

    if (result_count > 0) call sb_append_char(builder, achar(10))
    call sb_append(builder, '  ]')
    call sb_append_char(builder, achar(10))
    call sb_append(builder, '}')
    call sb_append_char(builder, achar(10))
  end subroutine append_json_footer

  pure function format_json(results, start_time, os_name, arch_name, primary) result(text)
    type(command_result_t), intent(in) :: results(:)
    character(len=*), intent(in) :: start_time, os_name, arch_name
    integer, intent(in), optional :: primary
    character(len=:), allocatable :: text
    type(string_builder_t) :: builder
    integer :: i, j, count, primary_metric

    if (present(primary)) then
       primary_metric = primary
    else
       primary_metric = metric_wall_clock
    end if
    call sb_init(builder)
    call append_json_header(builder, start_time, os_name, arch_name, primary_metric)
    do i = 1, size(results)
       call append_json_result_start(builder, i, results(i))
       count = result_run_count(results(i))
       do j = 1, count
          call append_json_measurement(builder, results(i), j)
       end do
       call append_json_result_end(builder, results(i))
    end do
    call append_json_footer(builder, size(results))
    text = sb_to_string(builder)
  end function format_json

  subroutine write_stdout_text(text, status_code, message)
    character(len=*), intent(in) :: text
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    integer :: ios

    status_code = 0
    message = ''
    write(output_unit, '(A)', iostat=ios) ''
    if (ios /= 0) then
       status_code = 1
       message = write_error_message('-', current_errno())
       return
    end if
    write(output_unit, '(A)', iostat=ios) text
    if (ios /= 0) then
       status_code = 1
       message = write_error_message('-', current_errno())
       return
    end if
    flush(output_unit, iostat=ios)
    if (ios /= 0) then
       status_code = 1
       message = write_error_message('-', current_errno())
    end if
  end subroutine write_stdout_text

  subroutine write_text_export(text, path, status_code, message)
    character(len=*), intent(in) :: text, path
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    type(c_ptr) :: stream

    if (path == '-') then
       call write_stdout_text(text, status_code, message)
       return
    end if
    call open_export_stream(path, stream, status_code, message)
    if (status_code /= 0) return
    call write_stream_text(stream, path, text, status_code, message)
    if (status_code /= 0) then
       call close_export_stream(stream)
       return
    end if
    call finish_export_stream(stream, path, status_code, message)
  end subroutine write_text_export

  subroutine write_builder_chunk(builder, stream, path, status_code, message)
    type(string_builder_t), intent(inout) :: builder
    type(c_ptr), intent(in) :: stream
    character(len=*), intent(in) :: path
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message

    status_code = 0
    message = ''
    if (builder%length == 0) return
    call write_stream_text(stream, path, builder%buffer(1:builder%length), &
                           status_code, message)
    if (status_code == 0) call sb_reset(builder)
  end subroutine write_builder_chunk

  subroutine write_json_file(results, start_time, os_name, arch_name, primary_metric, path, &
                             status_code, message)
    type(command_result_t), intent(in) :: results(:)
    character(len=*), intent(in) :: start_time, os_name, arch_name, path
    integer, intent(in) :: primary_metric
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    type(string_builder_t) :: builder
    type(c_ptr) :: stream
    integer :: i, j, count

    call open_export_stream(path, stream, status_code, message)
    if (status_code /= 0) return
    call sb_init(builder, json_chunk_size)
    call append_json_header(builder, start_time, os_name, arch_name, primary_metric)
    do i = 1, size(results)
       call append_json_result_start(builder, i, results(i))
       count = result_run_count(results(i))
       do j = 1, count
          call append_json_measurement(builder, results(i), j)
          if (builder%length >= json_chunk_size) then
             call write_builder_chunk(builder, stream, path, status_code, message)
             if (status_code /= 0) then
                call close_export_stream(stream)
                return
             end if
          end if
       end do
       call append_json_result_end(builder, results(i))
       if (builder%length >= json_chunk_size) then
          call write_builder_chunk(builder, stream, path, status_code, message)
          if (status_code /= 0) then
             call close_export_stream(stream)
             return
          end if
       end if
    end do
    call append_json_footer(builder, size(results))
    call write_builder_chunk(builder, stream, path, status_code, message)
    if (status_code /= 0) then
       call close_export_stream(stream)
       return
    end if
    call finish_export_stream(stream, path, status_code, message)
  end subroutine write_json_file

  subroutine create_export_file(path, status_code, message)
    character(len=*), intent(in) :: path
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    type(c_ptr) :: stream

    call open_export_stream(path, stream, status_code, message)
    if (status_code /= 0) return
    call close_export_stream(stream)
  end subroutine create_export_file

  subroutine write_json_export(results, start_epoch, path, status_code, message, primary)
    type(command_result_t), intent(in) :: results(:)
    integer(int64), intent(in) :: start_epoch
    character(len=*), intent(in) :: path
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    integer, intent(in), optional :: primary
    character(len=:), allocatable :: start_time, os_name, arch_name, text
    integer :: primary_metric

    if (present(primary)) then
       primary_metric = primary
    else
       primary_metric = metric_wall_clock
    end if
    start_time = format_utc(start_epoch)
    call get_platform(os_name, arch_name)
    if (path == '-') then
       text = format_json(results, start_time, os_name, arch_name, primary_metric)
       call write_stdout_text(text, status_code, message)
       return
    end if
    call write_json_file(results, start_time, os_name, arch_name, primary_metric, &
                         path, status_code, message)
  end subroutine write_json_export

  subroutine write_csv_export(results, path, status_code, message, metrics)
    type(command_result_t), intent(in) :: results(:)
    character(len=*), intent(in) :: path
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    type(metric_selection_t), intent(in), optional :: metrics(:)
    character(len=:), allocatable :: text

    if (present(metrics)) then
       text = format_csv(results, metrics)
    else
       text = format_csv(results)
    end if
    call write_text_export(text, path, status_code, message)
  end subroutine write_csv_export

  subroutine write_markdown_export(results, path, status_code, message, primary, primary_unit)
    type(command_result_t), intent(in) :: results(:)
    character(len=*), intent(in) :: path
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    integer, intent(in), optional :: primary
    character(len=*), intent(in), optional :: primary_unit

    call write_markup_export(results, 1, path, status_code, message, primary, primary_unit)
  end subroutine write_markdown_export

  subroutine write_asciidoc_export(results, path, status_code, message, primary, primary_unit)
    type(command_result_t), intent(in) :: results(:)
    character(len=*), intent(in) :: path
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    integer, intent(in), optional :: primary
    character(len=*), intent(in), optional :: primary_unit

    call write_markup_export(results, 2, path, status_code, message, primary, primary_unit)
  end subroutine write_asciidoc_export

  subroutine write_orgmode_export(results, path, status_code, message, primary, primary_unit)
    type(command_result_t), intent(in) :: results(:)
    character(len=*), intent(in) :: path
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    integer, intent(in), optional :: primary
    character(len=*), intent(in), optional :: primary_unit

    call write_markup_export(results, 3, path, status_code, message, primary, primary_unit)
  end subroutine write_orgmode_export

  subroutine write_markup_export(results, style, path, status_code, message, primary, primary_unit)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in) :: style
    character(len=*), intent(in) :: path
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    integer, intent(in), optional :: primary
    character(len=*), intent(in), optional :: primary_unit
    character(len=:), allocatable :: text, fmt_message, unit_value
    integer :: primary_metric, fmt_status
    logical :: use_unit

    if (present(primary)) then
       primary_metric = primary
    else
       primary_metric = metric_wall_clock
    end if
    use_unit = .false.
    unit_value = ''
    if (present(primary_unit)) then
       if (len(primary_unit) > 0) then
          use_unit = .true.
          unit_value = primary_unit
       end if
    end if
    if (style == 1) then
       text = format_markup_impl(results, 1, primary_metric, use_unit, unit_value, &
                                 fmt_status, fmt_message)
    else if (style == 2) then
       text = format_markup_impl(results, 2, primary_metric, use_unit, unit_value, &
                                 fmt_status, fmt_message)
    else
       text = format_markup_impl(results, 3, primary_metric, use_unit, unit_value, &
                                 fmt_status, fmt_message)
    end if
    if (fmt_status /= 0) then
       status_code = fmt_status
       message = fmt_message
       return
    end if
    call write_text_export(text, path, status_code, message)
  end subroutine write_markup_export

end module export_mod
