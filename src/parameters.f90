module parameters_mod
  use, intrinsic :: iso_fortran_env, only: int64
  use tokenizer_mod, only: string_t
  implicit none
  private
  public :: parameter_value_t, split_parameter_list, substitute_parameters, &
            parameter_is_used, parameter_unused_suffix, duplicate_parameter_names, &
            sorted_parameter_order, generate_integer_range, generate_decimal_range

  type :: parameter_value_t
    character(len=:), allocatable :: name
    character(len=:), allocatable :: value
  end type parameter_value_t

  integer, parameter :: max_range_values = 100000
  integer, parameter :: max_decimal_places = 12

contains

  pure function split_parameter_list(values) result(tokens)
    character(len=*), intent(in) :: values
    type(string_t), allocatable :: tokens(:)
    type(string_t), allocatable :: work(:)
    character(len=:), allocatable :: current
    character(len=1) :: c, c2
    integer :: i, n, count, current_len

    n = len(values)
    allocate(character(len=max(n, 1)) :: current)
    allocate(work(max(n + 1, 1)))
    current_len = 0
    count = 0

    i = 1
    do while (i <= n)
       c = values(i:i)
       if (c == '\') then
          if (i < n) then
             i = i + 1
             c2 = values(i:i)
             if (c2 == ',' .or. c2 == '\') then
                current_len = current_len + 1
                current(current_len:current_len) = c2
             else
                current_len = current_len + 1
                current(current_len:current_len) = '\'
                current_len = current_len + 1
                current(current_len:current_len) = c2
             end if
          else
             current_len = current_len + 1
             current(current_len:current_len) = '\'
          end if
       else if (c == ',') then
          count = count + 1
          if (current_len == 0) then
             work(count)%s = ''
          else
             work(count)%s = current(1:current_len)
          end if
          current_len = 0
       else
          current_len = current_len + 1
          current(current_len:current_len) = c
       end if
       i = i + 1
    end do

    count = count + 1
    if (current_len == 0) then
       work(count)%s = ''
    else
       work(count)%s = current(1:current_len)
    end if

    allocate(tokens(count))
    do i = 1, count
       tokens(i)%s = work(i)%s
    end do
  end function split_parameter_list

  pure function substitute_parameters(template, params) result(text)
    character(len=*), intent(in) :: template
    type(parameter_value_t), intent(in) :: params(:)
    character(len=:), allocatable :: text
    character(len=:), allocatable :: placeholder
    integer :: i, p, n, plen
    logical :: matched

    text = ''
    n = len(template)
    i = 1
    do while (i <= n)
       matched = .false.
       do p = 1, size(params)
          placeholder = '{' // params(p)%name // '}'
          plen = len(placeholder)
          if (i + plen - 1 <= n) then
             if (template(i:i + plen - 1) == placeholder) then
                text = text // params(p)%value
                i = i + plen
                matched = .true.
                exit
             end if
          end if
       end do
       if (.not. matched) then
          text = text // template(i:i)
          i = i + 1
       end if
    end do
  end function substitute_parameters

  pure function parameter_is_used(template, name) result(used)
    character(len=*), intent(in) :: template, name
    logical :: used
    character(len=:), allocatable :: placeholder

    placeholder = '{' // name // '}'
    used = index(template, placeholder) > 0
  end function parameter_is_used

  pure function parameter_unused_suffix(template, params, env_templates) result(suffix)
    character(len=*), intent(in) :: template
    type(parameter_value_t), intent(in) :: params(:)
    type(string_t), intent(in), optional :: env_templates(:)
    character(len=:), allocatable :: suffix
    logical :: used
    integer :: p, count, j

    suffix = ''
    count = 0
    do p = 1, size(params)
       used = parameter_is_used(template, params(p)%name)
       if (.not. used .and. present(env_templates)) then
          do j = 1, size(env_templates)
             if (parameter_is_used(env_templates(j)%s, params(p)%name)) then
                used = .true.
                exit
             end if
          end do
       end if
       if (.not. used) then
          if (count > 0) suffix = suffix // ', '
          suffix = suffix // params(p)%name // ' = ' // params(p)%value
          count = count + 1
       end if
    end do
    if (count > 0) suffix = ' (' // suffix // ')'
  end function parameter_unused_suffix

  pure function duplicate_parameter_names(names) result(duplicates)
    type(string_t), intent(in) :: names(:)
    type(string_t), allocatable :: duplicates(:)
    type(string_t), allocatable :: trimmed(:)
    integer, allocatable :: counts(:)
    character(len=:), allocatable :: key
    integer :: i, j, k, count, n
    logical :: already

    n = size(names)
    allocate(counts(n))
    counts = 0
    do i = 1, n
       do j = 1, n
          if (names(i)%s == names(j)%s) counts(i) = counts(i) + 1
       end do
    end do

    allocate(duplicates(max(n, 1)))
    count = 0
    do i = 1, n
       if (counts(i) <= 1) cycle
       key = names(i)%s
       already = .false.
       do k = 1, count
          if (duplicates(k)%s == key) then
             already = .true.
             exit
          end if
       end do
       if (already) cycle
       count = count + 1
       duplicates(count)%s = key
    end do

    do i = 2, count
       key = duplicates(i)%s
       j = i - 1
       do while (j >= 1)
          if (duplicates(j)%s <= key) exit
          duplicates(j + 1)%s = duplicates(j)%s
          j = j - 1
       end do
       duplicates(j + 1)%s = key
    end do

    allocate(trimmed(count))
    do i = 1, count
       trimmed(i)%s = duplicates(i)%s
    end do
    call move_alloc(trimmed, duplicates)
  end function duplicate_parameter_names

  pure function sorted_parameter_order(params) result(order)
    type(parameter_value_t), intent(in) :: params(:)
    integer, allocatable :: order(:)
    integer :: i, j, key

    allocate(order(size(params)))
    do i = 1, size(params)
       order(i) = i
    end do
    do i = 2, size(order)
       key = order(i)
       j = i - 1
       do while (j >= 1)
          if (params(order(j))%name <= params(key)%name) exit
          order(j + 1) = order(j)
          j = j - 1
       end do
       order(j + 1) = key
    end do
  end function sorted_parameter_order

  pure subroutine generate_integer_range(start, finish, step, values, status, message)
    integer(int64), intent(in) :: start, finish, step
    type(string_t), allocatable, intent(out) :: values(:)
    integer, intent(out) :: status
    character(len=:), allocatable, intent(out) :: message
    integer(int64) :: current
    integer :: count, k
    logical :: too_large

    allocate(values(0))
    status = 0
    message = ''
    if (finish < start) then
       status = 1
       message = 'Empty parameter range'
       return
    end if
    if (step == 0_int64) then
       status = 1
       message = 'Zero is not a valid parameter step'
       return
    end if
    if (step < 0_int64) then
       status = 1
       message = 'Parameter step size must be positive'
       return
    end if
    call bounded_range_count(start, finish, step, count, too_large)
    if (too_large) then
       status = 1
       message = 'Parameter range is too large'
       return
    end if
    deallocate(values)
    allocate(values(count))
    current = start
    do k = 1, count
       values(k)%s = integer_to_text(current)
       if (k < count) current = current + step
    end do
  end subroutine generate_integer_range

  pure subroutine generate_decimal_range(min_text, max_text, step_text, values, status, &
                                        message, step_missing)
    character(len=*), intent(in) :: min_text, max_text, step_text
    type(string_t), allocatable, intent(out) :: values(:)
    integer, intent(out) :: status
    character(len=:), allocatable, intent(out) :: message
    logical, intent(in), optional :: step_missing
    logical :: negative(3), ok(3), too_large, missing_step
    integer(int64) :: int_parts(3), frac_parts(3), scaled(3), scale, current
    integer :: frac_lens(3), frac_max, i, count, k
    character(len=:), allocatable :: reason1, reason2, reason3, step_required_message

    allocate(values(0))
    status = 0
    message = ''
    reason1 = ''
    reason2 = ''
    reason3 = ''
    missing_step = .false.
    if (present(step_missing)) missing_step = step_missing
    step_required_message = 'A step size is required when the range bounds are ' // &
         'floating point numbers. The step size can be specified with the ' // &
         "'-D/--parameter-step-size <DELTA>' parameter"

    call parse_decimal_text(min_text, negative(1), int_parts(1), frac_parts(1), &
                            frac_lens(1), ok(1), reason1)
    call parse_decimal_text(max_text, negative(2), int_parts(2), frac_parts(2), &
                            frac_lens(2), ok(2), reason2)
    if (missing_step) then
       if (.not. (ok(1) .and. ok(2))) then
          status = 1
          if (.not. ok(1)) then
             message = 'Error while parsing parameter scan arguments ' // &
                  '(Invalid decimal: ' // reason1 // ')'
          else
             message = 'Error while parsing parameter scan arguments ' // &
                  '(Invalid decimal: ' // reason2 // ')'
          end if
          return
       end if
       status = 1
       message = step_required_message
       return
    end if
    call parse_decimal_text(step_text, negative(3), int_parts(3), frac_parts(3), &
                            frac_lens(3), ok(3), reason3)
    if (.not. (ok(1) .and. ok(2) .and. ok(3))) then
       status = 1
       if (.not. ok(1)) then
          message = 'Error while parsing parameter scan arguments ' // &
               '(Invalid decimal: ' // reason1 // ')'
       else if (.not. ok(2)) then
          message = 'Error while parsing parameter scan arguments ' // &
               '(Invalid decimal: ' // reason2 // ')'
       else
          message = 'Error while parsing parameter scan arguments ' // &
               '(Invalid decimal: ' // reason3 // ')'
       end if
       return
    end if

    frac_max = max(frac_lens(1), max(frac_lens(2), frac_lens(3)))
    if (frac_max > max_decimal_places) then
       status = 1
       message = 'too many decimal places in parameter value'
       return
    end if

    do i = 1, 3
       call scaled_decimal(negative(i), int_parts(i), frac_parts(i), frac_lens(i), &
                           frac_max, scaled(i), ok(i))
    end do
    if (.not. (ok(1) .and. ok(2) .and. ok(3))) then
       status = 1
       message = 'decimal parameter value is too large'
       return
    end if

    if (scaled(2) < scaled(1)) then
       status = 1
       message = 'Empty parameter range'
       return
    end if
    if (scaled(3) == 0_int64) then
       status = 1
       message = 'Zero is not a valid parameter step'
       return
    end if
    if (scaled(3) < 0_int64) then
       status = 1
       message = 'Parameter step size must be positive'
       return
    end if
    call bounded_range_count(scaled(1), scaled(2), scaled(3), count, too_large)
    if (too_large) then
       status = 1
       message = 'Parameter range is too large'
       return
    end if
    scale = ten_pow(frac_max)
    deallocate(values)
    allocate(values(count))
    current = scaled(1)
    do k = 1, count
       values(k)%s = format_decimal(current, frac_max, scale)
       if (k < count) current = current + scaled(3)
    end do
  end subroutine generate_decimal_range

  pure subroutine bounded_range_count(start, finish, step, count, too_large)
    integer(int64), intent(in) :: start, finish, step
    integer, intent(out) :: count
    logical, intent(out) :: too_large
    integer(int64) :: current, next

    count = 1
    too_large = .false.
    current = start
    do
       ! The callers validate start <= finish and step > 0.
       ! A next value beyond HUGE cannot be within the requested range.
       if (current > huge(current) - step) return
       next = current + step
       if (next > finish) return
       if (count == max_range_values) then
          too_large = .true.
          return
       end if
       count = count + 1
       current = next
    end do
  end subroutine bounded_range_count

  pure subroutine parse_decimal_text(text, negative, int_value, frac_value, frac_len, &
                                      valid, reason)
    character(len=*), intent(in) :: text
    logical, intent(out) :: negative, valid
    integer(int64), intent(out) :: int_value, frac_value
    integer, intent(out) :: frac_len
    character(len=:), allocatable, intent(out) :: reason
    integer :: i, n, digit, int_digits
    logical :: in_fraction

    negative = .false.
    valid = .false.
    reason = ''
    int_value = 0_int64
    frac_value = 0_int64
    frac_len = 0
    int_digits = 0
    n = len(text)
    if (n == 0) then
       reason = 'empty'
       return
    end if
    i = 1
    if (text(1:1) == '+' .or. text(1:1) == '-') then
       negative = text(1:1) == '-'
       i = 2
    end if
    if (i > n) then
       reason = 'empty'
       return
    end if
    in_fraction = .false.
    do while (i <= n)
       if (text(i:i) == '.') then
          if (in_fraction) then
             reason = 'two decimal points'
             return
          end if
          in_fraction = .true.
          i = i + 1
          cycle
       end if
       if (text(i:i) < '0' .or. text(i:i) > '9') then
          reason = 'unknown character'
          return
       end if
       digit = iachar(text(i:i)) - iachar('0')
       if (.not. in_fraction) then
          ! Keep a negative integer part negative so INT64_MIN is representable.
          if (negative) then
             if (int_value < (-huge(1_int64) - 1_int64 + int(digit, int64)) / 10_int64) then
                reason = 'number too large'
                return
             end if
             int_value = int_value * 10_int64 - int(digit, int64)
          else
             if (int_value > (huge(1_int64) - int(digit, int64)) / 10_int64) then
                reason = 'number too large'
                return
             end if
             int_value = int_value * 10_int64 + int(digit, int64)
          end if
          int_digits = int_digits + 1
       else
          if (frac_value > (huge(1_int64) - int(digit, int64)) / 10_int64) then
             reason = 'number too large'
             return
          end if
          frac_value = frac_value * 10_int64 + int(digit, int64)
          frac_len = frac_len + 1
       end if
       i = i + 1
    end do
    if (int_digits == 0 .and. frac_len == 0) then
       reason = 'empty'
       return
    end if
    valid = .true.
  end subroutine parse_decimal_text

  pure subroutine scaled_decimal(negative, int_value, frac_value, frac_len, common_len, scaled, ok)
    logical, intent(in) :: negative
    integer(int64), intent(in) :: int_value, frac_value
    integer, intent(in) :: frac_len, common_len
    integer(int64), intent(out) :: scaled
    logical, intent(out) :: ok
    integer(int64) :: scale, fraction_term

    scale = ten_pow(common_len)
    fraction_term = frac_value * ten_pow(common_len - frac_len)
    ok = .false.
    scaled = 0_int64
    if (negative) then
       if (int_value < (-huge(1_int64) - 1_int64 + fraction_term) / scale) return
       scaled = int_value * scale - fraction_term
    else
       if (int_value > (huge(1_int64) - fraction_term) / scale) return
       scaled = int_value * scale + fraction_term
    end if
    ok = .true.
  end subroutine scaled_decimal

  pure function format_decimal(scaled, frac_digits, scale) result(text)
    integer(int64), intent(in) :: scaled, scale
    integer, intent(in) :: frac_digits
    character(len=:), allocatable :: text
    integer(int64) :: integer_part, frac_part
    character(len=:), allocatable :: int_text, frac_text, sign_text

    if (frac_digits == 0) then
       text = integer_to_text(scaled)
       return
    end if
    if (scaled < 0_int64) then
       sign_text = '-'
    else
       sign_text = ''
    end if
    integer_part = abs(scaled / scale)
    frac_part = abs(mod(scaled, scale))
    int_text = integer_to_text(integer_part)
    frac_text = integer_to_text(frac_part)
    if (len(frac_text) < frac_digits) then
       frac_text = repeat('0', frac_digits - len(frac_text)) // frac_text
    end if
    text = sign_text // int_text // '.' // frac_text
  end function format_decimal

  pure function integer_to_text(value) result(text)
    integer(int64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function integer_to_text

  pure function ten_pow(exponent) result(value)
    integer, intent(in) :: exponent
    integer(int64) :: value
    integer :: k

    value = 1_int64
    do k = 1, exponent
       value = value * 10_int64
    end do
  end function ten_pow

end module parameters_mod
