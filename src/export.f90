module export_mod
  use, intrinsic :: iso_c_binding
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite, ieee_signbit
  use, intrinsic :: iso_fortran_env, only: real64, int64, output_unit
  use report_mod, only: command_result_t, env_pair_t, result_metric_present, &
                        result_metric_complete, result_metric_run_count, &
                        result_counter_value
  use metrics_mod, only: metric_count, metric_wall_clock, metric_cpu, metric_user, &
                         metric_system, metric_memory_peak_resident, metric_cpu_cycles, &
                         metric_instructions, metric_cache_references, metric_cache_misses, &
                         metric_branch_misses, metric_selection_t, metric_name, &
                         metric_label, metric_json_unit, metric_is_counter, &
                         metric_selection_symbol, metric_scaled_value, select_metric_unit, &
                         is_zero, format_metric_value, format_change_value, &
                         format_factor_value, integer_to_text
  use parameters_mod, only: parameter_value_t, sorted_parameter_order
  use string_builder_mod, only: string_builder_t, sb_init, sb_reset, &
                                sb_append, sb_append_char, sb_to_string
  use os_bindings, only: get_platform
  use posix_mod, only: to_c_string, errno_text, current_errno, &
                        c_time, c_fopen, c_fclose, c_fwrite, c_fflush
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
  integer, parameter :: int128 = selected_int_kind(38)
  integer(int128), parameter :: pow2_52 = 4503599627370496_int128
  integer(int128), parameter :: two53_minus_1 = 9007199254740991_int128
  integer(int128), parameter :: pow5_table(0:34) = [ &
      1_int128, 5_int128, 25_int128, 125_int128, 625_int128, &
      3125_int128, 15625_int128, 78125_int128, 390625_int128, &
      1953125_int128, 9765625_int128, 48828125_int128, &
      244140625_int128, 1220703125_int128, 6103515625_int128, &
      30517578125_int128, 152587890625_int128, 762939453125_int128, &
      3814697265625_int128, 19073486328125_int128, 95367431640625_int128, &
      476837158203125_int128, 2384185791015625_int128, &
      11920928955078125_int128, 59604644775390625_int128, &
      298023223876953125_int128, 1490116119384765625_int128, &
      7450580596923828125_int128, 37252902984619140625_int128, &
      186264514923095703125_int128, 931322574615478515625_int128, &
      4656612873077392578125_int128, 23283064365386962890625_int128, &
      116415321826934814453125_int128, 582076609134674072265625_int128]
  integer(int128), parameter :: pow10_table(0:17) = [ &
      1_int128, 10_int128, 100_int128, 1000_int128, 10000_int128, &
      100000_int128, 1000000_int128, 10000000_int128, 100000000_int128, &
      1000000000_int128, 10000000000_int128, 100000000000_int128, &
      1000000000000_int128, 10000000000000_int128, 100000000000000_int128, &
      1000000000000000_int128, 10000000000000000_int128, &
      100000000000000000_int128]
  character(len=11), parameter :: precision_formats(17) = [character(len=11) :: &
       '(ES40.0E3)', '(ES40.1E3)', '(ES40.2E3)', '(ES40.3E3)', &
       '(ES40.4E3)', '(ES40.5E3)', '(ES40.6E3)', '(ES40.7E3)', &
       '(ES40.8E3)', '(ES40.9E3)', '(ES40.10E3)', '(ES40.11E3)', &
       '(ES40.12E3)', '(ES40.13E3)', '(ES40.14E3)', '(ES40.15E3)', &
       '(ES40.16E3)']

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

  subroutine open_export_stream(path, stream, status_code, message)
    character(len=*), intent(in) :: path
    type(c_ptr), intent(out) :: stream
    integer, intent(out) :: status_code
    character(len=:), allocatable, intent(out) :: message
    character(kind=c_char), allocatable :: c_path(:), c_mode(:)

    status_code = 0
    message = ''
    call to_c_string(path, c_path)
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
           ' (os error ' // integer_to_text(err) // ')'
  end function create_error_message

  function write_error_message(path, err) result(text)
    character(len=*), intent(in) :: path
    integer, intent(in) :: err
    character(len=:), allocatable :: text

    text = "Failed to export results to '" // path // "': " // errno_text(err) // &
           ' (os error ' // integer_to_text(err) // ')'
  end function write_error_message

  pure function same_real(a, b) result(equal)
    real(real64), intent(in) :: a, b
    logical :: equal
    equal = transfer(a, 0_int64) == transfer(b, 0_int64)
  end function same_real

  pure function mul_i128_checked(a, b) result(v)
    integer(int128), intent(in) :: a, b
    integer(int128) :: v

    v = -1_int128
    if (a < 0_int128 .or. b < 0_int128) return
    if (a == 0_int128 .or. b == 0_int128) then
       v = 0_int128
       return
    end if
    if (a > huge(0_int128) / b) return
    v = a * b
  end function mul_i128_checked

  pure function shift_i128_checked(a, n) result(v)
    integer(int128), intent(in) :: a
    integer, intent(in) :: n
    integer(int128) :: v

    v = -1_int128
    if (n < 0 .or. a < 0_int128) return
    if (n == 0 .or. a == 0_int128) then
       v = a
       return
    end if
    if (n > 126) return
    if (a > ishft(huge(0_int128), -n)) return
    v = ishft(a, n)
  end function shift_i128_checked

  pure function pow5_i128(n) result(v)
    integer, intent(in) :: n
    integer(int128) :: v

    if (n < 0 .or. n > 34) then
       v = -1_int128
    else
       v = pow5_table(n)
    end if
  end function pow5_i128

  pure function cmp_decimal_dyadic(d, q, m, e) result(cmp)
    ! Compare d * 10**q with m * 2**e for positive d, m. 2 means invalid.
    integer(int128), intent(in) :: d, m
    integer, intent(in) :: q, e
    integer :: cmp, r
    integer(int128) :: lhs, rhs, v

    cmp = 2
    if (d <= 0_int128 .or. m <= 0_int128) return
    if (q >= 0) then
       v = pow5_i128(q)
       if (v < 0_int128) return
       v = mul_i128_checked(d, v)
       if (v < 0_int128) return
       if (q >= e) then
          lhs = shift_i128_checked(v, q - e)
          rhs = m
       else
          lhs = v
          rhs = shift_i128_checked(m, e - q)
       end if
    else
       r = -q
       v = pow5_i128(r)
       if (v < 0_int128) return
       v = mul_i128_checked(m, v)
       if (v < 0_int128) return
       if (e + r >= 0) then
          lhs = d
          rhs = shift_i128_checked(v, e + r)
       else
          lhs = shift_i128_checked(d, -(e + r))
          rhs = v
       end if
    end if
    if (lhs < 0_int128 .or. rhs < 0_int128) return
    if (lhs < rhs) then
       cmp = -1
    else if (lhs > rhs) then
       cmp = 1
    else
       cmp = 0
    end if
  end function cmp_decimal_dyadic

  pure subroutine precision_candidate(m, e, k, p, d, q, ok)
    integer(int128), intent(in) :: m
    integer, intent(in) :: e, k, p
    integer(int128), intent(out) :: d
    integer, intent(out) :: q
    logical, intent(out) :: ok
    integer :: r
    integer(int128) :: num, den, rem, twice, p5

    d = 0_int128
    q = k - p + 1
    ok = .true.
    if (p < 1 .or. p > 17) then
       ok = .false.
       return
    end if
    if (q >= 0) then
       num = m
       den = pow5_i128(q)
       if (den < 0_int128) then
          ok = .false.
          return
       end if
       if (e - q >= 0) then
          num = shift_i128_checked(num, e - q)
       else
          den = shift_i128_checked(den, q - e)
       end if
    else
       r = -q
       p5 = pow5_i128(r)
       if (p5 < 0_int128) then
          ok = .false.
          return
       end if
       num = mul_i128_checked(m, p5)
       if (num < 0_int128) then
          ok = .false.
          return
       end if
       if (e + r >= 0) then
          num = shift_i128_checked(num, e + r)
          den = 1_int128
       else
          den = shift_i128_checked(1_int128, -(e + r))
       end if
    end if
    if (num < 0_int128 .or. den <= 0_int128) then
       ok = .false.
       return
    end if
    d = num / den
    rem = num - d * den
    if (den > ishft(huge(0_int128), -1)) then
       ok = .false.
       return
    end if
    twice = rem + rem
    if (twice > den .or. (twice == den .and. mod(d, 2_int128) /= 0_int128)) then
       d = d + 1_int128
    end if
    if (d == pow10_table(p)) then
       d = pow10_table(p - 1)
       q = q + 1
    end if
    if (d < pow10_table(p - 1) .or. d >= pow10_table(p)) then
       ok = .false.
       return
    end if
  end subroutine precision_candidate

  pure subroutine precision_roundtrips(m, e, k, p, d, q, ok, roundtrips)
    integer(int128), intent(in) :: m
    integer, intent(in) :: e, k, p
    integer(int128), intent(out) :: d
    integer, intent(out) :: q
    logical, intent(out) :: ok, roundtrips
    logical :: even_sig
    integer(int128) :: lnum, unum
    integer :: lexp, uexp, cmpl, cmpu

    roundtrips = .false.
    d = 0_int128
    q = 0
    call precision_candidate(m, e, k, p, d, q, ok)
    if (.not. ok) return
    if (m == pow2_52) then
       lnum = 2_int128 * m + two53_minus_1
       lexp = e - 2
       unum = 2_int128 * m + 1_int128
       uexp = e - 1
    else
       lnum = 2_int128 * m - 1_int128
       lexp = e - 1
       unum = 2_int128 * m + 1_int128
       uexp = e - 1
    end if
    even_sig = mod(m, 2_int128) == 0_int128
    cmpl = cmp_decimal_dyadic(d, q, lnum, lexp)
    if (cmpl == 2) then
       ok = .false.
       return
    end if
    cmpu = cmp_decimal_dyadic(d, q, unum, uexp)
    if (cmpu == 2) then
       ok = .false.
       return
    end if
    roundtrips = cmpl > 0 .and. cmpu < 0
    if (even_sig) then
       roundtrips = roundtrips .or. cmpl == 0 .or. cmpu == 0
    end if
  end subroutine precision_roundtrips

  pure subroutine try_fast_decimal(magnitude, digits, dlen, exp10, found)
    real(real64), intent(in) :: magnitude
    character(len=32), intent(out) :: digits
    integer, intent(out) :: dlen, exp10
    logical, intent(out) :: found
    integer(int64) :: bits, frac_bits
    integer(int128) :: m, selected_d, tmp, d
    integer :: exp_bits, e, k, p, q, selected_p, selected_q
    integer :: low, high, mid, false_mask, cmpv
    logical :: ok, hit, found_mid

    found = .false.
    digits = ''
    dlen = 0
    exp10 = 0
    bits = transfer(magnitude, 0_int64)
    exp_bits = int(ibits(bits, 52, 11))
    frac_bits = ibits(bits, 0, 52)
    if (exp_bits <= 1 .or. exp_bits >= 2046) return
    m = int(frac_bits, int128) + pow2_52
    if (m <= 0_int128) return
    e = exp_bits - 1075
    k = int(floor(real(e + 52, real64) * 0.3010299956639812_real64))
    do
       cmpv = cmp_decimal_dyadic(1_int128, k, m, e)
       if (cmpv == 2) return
       if (cmpv > 0) then
          k = k - 1
          cycle
       end if
       cmpv = cmp_decimal_dyadic(1_int128, k + 1, m, e)
       if (cmpv == 2) return
       if (cmpv <= 0) then
          k = k + 1
          cycle
       end if
       exit
    end do
    if (k < -15 .or. k > 15) return

    false_mask = 0
    selected_p = 17
    selected_q = 0
    selected_d = 0_int128
    call precision_roundtrips(m, e, k, 1, d, q, ok, hit)
    if (.not. ok) return
    if (hit) then
       selected_p = 1
       selected_q = q
       selected_d = d
       found = .true.
    else
       false_mask = 1
       low = 2
       high = 15
       found_mid = .false.
       do while (low <= high)
          mid = (low + high) / 2
          call precision_roundtrips(m, e, k, mid, d, q, ok, hit)
          if (.not. ok) return
          if (hit) then
             selected_p = mid
             selected_q = q
             selected_d = d
             found_mid = .true.
             high = mid - 1
          else
             false_mask = ior(false_mask, ishft(1, mid - 1))
             low = mid + 1
          end if
       end do
       if (.not. found_mid) then
          call precision_roundtrips(m, e, k, 16, d, q, ok, hit)
          if (.not. ok) return
          if (hit) then
             selected_p = 16
             selected_q = q
             selected_d = d
          else
             call precision_roundtrips(m, e, k, 17, d, q, ok, hit)
             if (.not. ok .or. .not. hit) return
             selected_p = 17
             selected_q = q
             selected_d = d
          end if
          found = .true.
       else
          found = .true.
       end if
       if (found .and. selected_p > 2 .and. selected_p <= 15) then
          if (.not. btest(false_mask, selected_p - 2)) then
             call precision_roundtrips(m, e, k, selected_p - 1, d, q, ok, hit)
             if (.not. ok) return
             if (hit) then
                found = .false.
                do p = 1, 17
                   call precision_roundtrips(m, e, k, p, d, q, ok, hit)
                   if (.not. ok) return
                   if (hit) then
                      selected_p = p
                      selected_q = q
                      selected_d = d
                      found = .true.
                      exit
                   end if
                end do
                if (.not. found) return
             end if
          end if
       end if
    end if
    if (.not. found) return

    tmp = selected_d
    dlen = selected_p
    do p = dlen, 1, -1
       digits(p:p) = achar(48 + int(mod(tmp, 10_int128)))
       tmp = tmp / 10_int128
    end do
    exp10 = selected_q + selected_p - 1
    found = .true.
  end subroutine try_fast_decimal

  pure subroutine probe_decimal_precision(magnitude, precision, buffer, first, last, ok)
    real(real64), intent(in) :: magnitude
    integer, intent(in) :: precision
    character(len=64), intent(out) :: buffer
    integer, intent(out) :: first, last
    logical, intent(out) :: ok
    real(real64) :: parsed
    integer :: ios

    write(buffer, precision_formats(precision)) magnitude
    first = 1
    do while (first <= len(buffer))
       if (buffer(first:first) /= ' ') exit
       first = first + 1
    end do
    last = len(buffer)
    do while (last >= first)
       if (buffer(last:last) /= ' ') exit
       last = last - 1
    end do
    ok = .false.
    if (first > last) return
    read(buffer(first:last), *, iostat=ios) parsed
    ok = ios == 0 .and. same_real(parsed, magnitude)
  end subroutine probe_decimal_precision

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

  pure function build_shortest_text(digits_in, dlen_in, exp10, negative, json_style) result(text)
    character(len=*), intent(in) :: digits_in
    integer, intent(in) :: dlen_in, exp10
    logical, intent(in) :: negative, json_style
    character(len=:), allocatable :: text
    character(len=32) :: digits
    character(len=400) :: out
    character(len=:), allocatable :: exp_text
    integer :: i, k, dlen, pos, frac_start, frac_len, lead_zeros

    digits = digits_in
    dlen = dlen_in
    do while (dlen > 1)
       if (digits(dlen:dlen) /= '0') exit
       dlen = dlen - 1
    end do

    pos = 1
    if (negative) then
       out(pos:pos) = '-'
       pos = pos + 1
    end if
    if (json_style .and. (exp10 < -5 .or. exp10 >= 16)) then
       out(pos:pos) = digits(1:1)
       pos = pos + 1
       if (dlen > 1) then
          out(pos:pos) = '.'
          pos = pos + 1
          out(pos:pos + dlen - 2) = digits(2:dlen)
          pos = pos + dlen - 1
       end if
       if (exp10 >= 0) then
          out(pos:pos + 1) = 'e+'
          exp_text = integer_to_text(exp10)
       else
          out(pos:pos + 1) = 'e-'
          exp_text = integer_to_text(-exp10)
       end if
       pos = pos + 2
       k = len(exp_text)
       out(pos:pos + k - 1) = exp_text
       pos = pos + k
       text = out(1:pos - 1)
       return
    end if

    frac_start = 0
    frac_len = 0
    lead_zeros = 0
    if (exp10 >= 0) then
       if (exp10 + 1 >= dlen) then
          out(pos:pos + dlen - 1) = digits(1:dlen)
          pos = pos + dlen
          do i = 1, exp10 + 1 - dlen
             out(pos:pos) = '0'
             pos = pos + 1
          end do
       else
          k = exp10 + 1
          out(pos:pos + k - 1) = digits(1:k)
          pos = pos + k
          frac_start = k + 1
          frac_len = dlen - k
       end if
    else
       out(pos:pos) = '0'
       pos = pos + 1
       frac_start = 1
       frac_len = dlen
       lead_zeros = -exp10 - 1
    end if
    if (json_style) then
       out(pos:pos) = '.'
       pos = pos + 1
       do i = 1, lead_zeros
          out(pos:pos) = '0'
          pos = pos + 1
       end do
       if (frac_len > 0) then
          out(pos:pos + frac_len - 1) = digits(frac_start:frac_start + frac_len - 1)
          pos = pos + frac_len
       else
          out(pos:pos) = '0'
          pos = pos + 1
       end if
    else if (frac_len > 0 .or. lead_zeros > 0) then
       out(pos:pos) = '.'
       pos = pos + 1
       do i = 1, lead_zeros
          out(pos:pos) = '0'
          pos = pos + 1
       end do
       if (frac_len > 0) then
          out(pos:pos + frac_len - 1) = digits(frac_start:frac_start + frac_len - 1)
          pos = pos + frac_len
       end if
    end if
    text = out(1:pos - 1)
  end function build_shortest_text

  pure function format_shortest_decimal(value, json_style) result(text)
    real(real64), intent(in) :: value
    logical, intent(in) :: json_style
    character(len=:), allocatable :: text
    character(len=64) :: buffer, selected_buffer, trimmed
    character(len=32) :: digits
    character(len=1) :: exp_sign
    real(real64) :: magnitude
    integer :: low, high, mid, selected, first, last, best_first, best_last
    integer :: epos, i, exp10, digit, j, dlen, k, slen
    integer :: false_mask
    logical :: negative, ok, found, fallback

    if (is_zero(value)) then
       if (ieee_signbit(value)) then
          if (json_style) then
             text = '-0.0'
          else
             text = '-0'
          end if
       else
          if (json_style) then
             text = '0.0'
          else
             text = '0'
          end if
       end if
       return
    end if
    negative = ieee_signbit(value)
    magnitude = abs(value)
    if (.not. ieee_is_finite(magnitude)) then
       write(buffer, '(G0)') value
       first = 1
       do while (first <= len(buffer))
          if (buffer(first:first) /= ' ') exit
          first = first + 1
       end do
       last = len(buffer)
       do while (last >= first)
          if (buffer(last:last) /= ' ') exit
          last = last - 1
       end do
       if (first <= last) then
          text = buffer(first:last)
       else
          text = ''
       end if
       return
    end if

    dlen = 0
    exp10 = 0
    call try_fast_decimal(magnitude, digits, dlen, exp10, found)
    if (found) then
       text = build_shortest_text(digits(1:dlen), dlen, exp10, negative, json_style)
       return
    end if

    ! The round-trip predicate is monotone on precisions 1..15. Precision 16
    ! can fail after 15 succeeds near a power of two because the binary
    ! rounding interval is asymmetric while the 16th digit step is comparable
    ! to it; precision 17 always round-trips. Search 1..15, then test 16/17,
    ! and verify the lower boundary with a full linear fallback if it fails.
    false_mask = 0
    call probe_decimal_precision(magnitude, 1, buffer, first, last, ok)
    found = .false.
    selected = 17
    if (ok) then
       selected = 1
       best_first = first
       best_last = last
       selected_buffer = buffer
       found = .true.
    else
       false_mask = 1
       low = 2
       high = 15
       do while (low <= high)
          mid = (low + high) / 2
          call probe_decimal_precision(magnitude, mid, buffer, first, last, ok)
          if (ok) then
             selected = mid
             best_first = first
             best_last = last
             selected_buffer = buffer
             found = .true.
             high = mid - 1
          else
             false_mask = ior(false_mask, ishft(1, mid - 1))
             low = mid + 1
          end if
       end do
       if (.not. found) then
          call probe_decimal_precision(magnitude, 16, buffer, first, last, ok)
          if (ok) then
             selected = 16
             best_first = first
             best_last = last
             selected_buffer = buffer
             found = .true.
          else
             call probe_decimal_precision(magnitude, 17, buffer, first, last, ok)
             selected = 17
             best_first = first
             best_last = last
             selected_buffer = buffer
          end if
       end if
    end if
    fallback = .false.
    if (found .and. selected > 2 .and. selected <= 15) then
       if (.not. btest(false_mask, selected - 2)) then
          call probe_decimal_precision(magnitude, selected - 1, buffer, first, last, ok)
          fallback = ok
       end if
    end if
    if (fallback) then
       found = .false.
       do k = 1, 17
          call probe_decimal_precision(magnitude, k, buffer, first, last, ok)
          if (ok) then
             selected = k
             best_first = first
             best_last = last
             selected_buffer = buffer
             found = .true.
             exit
          end if
       end do
       if (.not. found) then
          selected = 17
          best_first = first
          best_last = last
          selected_buffer = buffer
       end if
    end if

    trimmed = selected_buffer(best_first:best_last)
    slen = best_last - best_first + 1
    epos = index(trimmed(1:slen), 'E')
    if (epos == 0) epos = index(trimmed(1:slen), 'e')
    if (epos == 0) then
       if (json_style) then
          text = '0.0'
       else
          text = '0'
       end if
       return
    end if
    dlen = 0
    do i = 1, epos - 1
       if (trimmed(i:i) >= '0' .and. trimmed(i:i) <= '9') then
          dlen = dlen + 1
          digits(dlen:dlen) = trimmed(i:i)
       end if
    end do
    if (dlen == 0) then
       if (json_style) then
          text = '0.0'
       else
          text = '0'
       end if
       return
    end if
    exp_sign = '+'
    j = epos + 1
    if (j <= slen) then
       if (trimmed(j:j) == '-' .or. trimmed(j:j) == '+') then
          exp_sign = trimmed(j:j)
          j = j + 1
       end if
    end if
    exp10 = 0
    do while (j <= slen)
       if (trimmed(j:j) < '0' .or. trimmed(j:j) > '9') exit
       digit = iachar(trimmed(j:j)) - iachar('0')
       exp10 = exp10 * 10 + digit
       j = j + 1
    end do
    if (exp_sign == '-') exp10 = -exp10

    text = build_shortest_text(digits(1:dlen), dlen, exp10, negative, json_style)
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
    character(len=:), allocatable :: escaped, command_cell, label, mean_header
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
    label = metric_label(primary_metric)
    mean_header = 'Mean ' // label // ' [' // unit_symbol // ']'

    call sb_init(builder)
    if (style == 1) then
       call sb_append(builder, '| Command | ' // mean_header // ' | Change | Factor |' // nl)
       call sb_append(builder, '|:---|---:|---:|:---|' // nl)
    else if (style == 2) then
       call sb_append(builder, '[cols="<,>,>,<"]' // nl)
       call sb_append(builder, '|===' // nl)
       call sb_append(builder, '| Command' // nl)
       call sb_append(builder, '| ' // mean_header // nl)
       call sb_append(builder, '| Change' // nl)
       call sb_append(builder, '| Factor' // nl)
    else
       call sb_append(builder, '| Command  |  ' // mean_header // ' |  Change |  Factor |' // nl)
       call sb_append(builder, '|--+--+--+--|' // nl)
    end if

    do i = 1, size(results)
       mean_cell = format_metric_value(primary_metric, &
            results(i)%metrics(primary_metric)%mean, unit_symbol)
       count = result_metric_run_count(results(i))
       if (count > 1) then
          stddev_cell = format_metric_value(primary_metric, &
               results(i)%metrics(primary_metric)%stddev, unit_symbol)
          mean_cell = mean_cell // ' ' // char(194) // char(177) // ' ' // stddev_cell
       end if
       if (i == 1) then
          change_cell = ''
          factor_cell = ''
       else
          change_cell = format_change_value(results(i)%metrics(primary_metric)%mean, &
                                            results(1)%metrics(primary_metric)%mean)
          factor_cell = format_factor_value(results(i)%metrics(primary_metric)%mean, &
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

  function format_markup(results, style, primary, primary_unit, status, message) result(text)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in) :: style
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
    text = format_markup_impl(results, style, primary_metric, use_unit, unit_input, st, msg)
    if (present(status)) status = st
    if (present(message)) message = msg
  end function format_markup

  function format_markdown(results, primary, primary_unit, status, message) result(text)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in), optional :: primary
    character(len=*), intent(in), optional :: primary_unit
    integer, intent(out), optional :: status
    character(len=:), allocatable, intent(out), optional :: message
    character(len=:), allocatable :: text

    text = format_markup(results, 1, primary, primary_unit, status, message)
  end function format_markdown

  function format_asciidoc(results, primary, primary_unit, status, message) result(text)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in), optional :: primary
    character(len=*), intent(in), optional :: primary_unit
    integer, intent(out), optional :: status
    character(len=:), allocatable, intent(out), optional :: message
    character(len=:), allocatable :: text

    text = format_markup(results, 2, primary, primary_unit, status, message)
  end function format_asciidoc

  function format_orgmode(results, primary, primary_unit, status, message) result(text)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in), optional :: primary
    character(len=*), intent(in), optional :: primary_unit
    integer, intent(out), optional :: status
    character(len=:), allocatable, intent(out), optional :: message
    character(len=:), allocatable :: text

    text = format_markup(results, 3, primary, primary_unit, status, message)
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
       count = result_metric_run_count(results(i))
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
          text = integer_to_text(result%exit_codes(index))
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
          call sb_append(builder, integer_to_text(result_counter_value(result, metric, index)))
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
    character(len=:), allocatable :: mean_text, median_text
    integer :: k, param_index, count, metric, j, later_metric
    logical :: later

    count = result_metric_run_count(result)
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
       call sb_append(builder, integer_to_text(count))
       call sb_append(builder, ',')
       call sb_append_char(builder, achar(10))
       mean_text = format_number(result%metrics(metric)%mean)
       call sb_append(builder, '          "mean": ')
       call sb_append(builder, mean_text)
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
       if (count == 1 .and. same_real(result%metrics(metric)%mean, &
                                       result%metrics(metric)%median)) then
          median_text = mean_text
       else
          median_text = format_number(result%metrics(metric)%median)
       end if
       call sb_append(builder, '          "median": ')
       call sb_append(builder, median_text)
       call sb_append(builder, ',')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '          "min": ')
       if (count == 1) then
          call sb_append(builder, median_text)
       else
          call sb_append(builder, format_number(result%metrics(metric)%minimum))
       end if
       call sb_append(builder, ',')
       call sb_append_char(builder, achar(10))
       call sb_append(builder, '          "max": ')
       if (count == 1) then
          call sb_append(builder, median_text)
       else
          call sb_append(builder, format_number(result%metrics(metric)%maximum))
       end if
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
       count = result_metric_run_count(results(i))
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
       count = result_metric_run_count(results(i))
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
    character(len=:), allocatable :: text, fmt_message
    integer :: fmt_status

    text = format_markup(results, style, primary, primary_unit, fmt_status, fmt_message)
    if (fmt_status /= 0) then
       status_code = fmt_status
       message = fmt_message
       return
    end if
    call write_text_export(text, path, status_code, message)
  end subroutine write_markup_export

end module export_mod
