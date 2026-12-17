program test_parameters
  use, intrinsic :: iso_fortran_env, only: int64, output_unit, error_unit
  use tokenizer_mod, only: string_t
  use parameters_mod, only: parameter_value_t, split_parameter_list, &
       substitute_parameters, parameter_is_used, parameter_unused_suffix, &
       duplicate_parameter_names, sorted_parameter_order, &
       generate_integer_range, generate_decimal_range
  implicit none

  type(string_t), allocatable :: toks(:), names(:), duplicates(:), values(:)
  type(parameter_value_t), allocatable :: params(:)
  integer, allocatable :: order(:)
  integer :: failures, status
  character(len=:), allocatable :: text, message

  failures = 0

  ! List splitter reference vectors
  call check_split('foo,bar,baz', 3, 'foo', 'bar', 'baz')
  call check_split('hello world,foo', 2, 'hello world', 'foo', '')
  call check_split('hello\,world!,baz', 2, 'hello,world!', 'baz', '')
  call check_split('', 1, '', '', '')
  call check_split(',', 2, '', '', '')
  call check_split('foo,,bar', 3, 'foo', '', 'bar')
  call check_split('foo\,', 1, 'foo,', '', '')
  call check_split('\n', 1, '\n', '', '')
  call check_split('\\', 1, '\', '', '')
  call check_split('\\\,', 1, '\,', '', '')
  call check_split(',bar', 2, '', 'bar', '')
  call check_split('bar,', 2, 'bar', '', '')
  call check_split(',,', 3, '', '', '')

  ! Substitution is one left-to-right pass and does not rescan
  allocate(params(2))
  params(1)%name = 'foo'
  params(1)%value = '{bar} baz'
  params(2)%name = 'bar'
  params(2)%value = 'quux'
  text = substitute_parameters('echo {foo} {bar}', params)
  call check_char(text, 'echo {bar} baz quux', 'substitution does not rescan')

  deallocate(params)
  allocate(params(2))
  params(1)%name = 'a'
  params(1)%value = 'X'
  params(2)%name = 'b'
  params(2)%value = 'Y'
  text = substitute_parameters('{a}-{a}-{b}{a}', params)
  call check_char(text, 'X-X-YX', 'substitution repeated and adjacent placeholders')
  text = substitute_parameters('{missing} {a}', params)
  call check_char(text, '{missing} X', 'substitution leaves missing placeholder literal')
  call check_true(parameter_is_used('echo {a}', 'a'), 'parameter_is_used finds placeholder')
  call check_true(.not. parameter_is_used('echo a', 'a'), 'parameter_is_used rejects absent')
  call check_char(parameter_unused_suffix('sleep {a} {b}', params), '', &
                  'unused suffix empty when all used')

  deallocate(params)
  allocate(params(2))
  params(1)%name = 'used'
  params(1)%value = '1'
  params(2)%name = 'unused'
  params(2)%value = 'a'
  call check_char(parameter_unused_suffix('sleep {used}', params), ' (unused = a)', &
                  'unused suffix one unused')

  deallocate(params)
  allocate(params(2))
  params(1)%name = 'b'
  params(1)%value = '2'
  params(2)%name = 'a'
  params(2)%value = '1'
  call check_char(parameter_unused_suffix('true', params), ' (b = 2, a = 1)', &
                  'unused suffix preserves definition order')

  ! Duplicate detection and sorted order
  allocate(names(5))
  names(1)%s = 'a'
  names(2)%s = 'b'
  names(3)%s = 'a'
  names(4)%s = 'c'
  names(5)%s = 'b'
  duplicates = duplicate_parameter_names(names)
  call check_int(size(duplicates), 2, 'duplicate names count')
  call check_char(duplicates(1)%s, 'a', 'duplicate names sorted first a')
  call check_char(duplicates(2)%s, 'b', 'duplicate names sorted second b')
  deallocate(names)
  allocate(names(2))
  names(1)%s = 'x'
  names(2)%s = 'y'
  duplicates = duplicate_parameter_names(names)
  call check_int(size(duplicates), 0, 'no duplicates returns empty')

  deallocate(params)
  allocate(params(3))
  params(1)%name = 'z'
  params(1)%value = '1'
  params(2)%name = 'a'
  params(2)%value = '2'
  params(3)%name = 'm'
  params(3)%value = '3'
  order = sorted_parameter_order(params)
  call check_int(size(order), 3, 'sorted order count')
  call check_int(order(1), 2, 'sorted order first a')
  call check_int(order(2), 3, 'sorted order second m')
  call check_int(order(3), 1, 'sorted order third z')

  ! Integer range generation and errors
  call generate_integer_range(0_int64, 10_int64, 3_int64, values, status, message)
  call check_int(status, 0, 'integer range 0..10 step 3 status')
  call check_int(size(values), 4, 'integer range 0..10 step 3 count')
  call check_char(values(1)%s, '0', 'integer range first 0')
  call check_char(values(4)%s, '9', 'integer range last 9')
  call generate_integer_range(1_int64, 3_int64, 1_int64, values, status, message)
  call check_int(status, 0, 'integer range 1..3 status')
  call check_int(size(values), 3, 'integer range 1..3 count')
  call check_char(values(1)%s, '1', 'integer range 1..3 first 1')
  call check_char(values(3)%s, '3', 'integer range 1..3 last 3')

  call generate_integer_range(5_int64, 3_int64, 1_int64, values, status, message)
  call check_true(status /= 0, 'integer range empty rejected')
  call generate_integer_range(0_int64, 10_int64, 0_int64, values, status, message)
  call check_true(status /= 0, 'integer range zero step rejected')
  call generate_integer_range(0_int64, 10_int64, -1_int64, values, status, message)
  call check_true(status /= 0, 'integer range negative step rejected')
  call generate_integer_range(0_int64, 100000_int64, 1_int64, values, status, message)
  call check_true(status /= 0, 'integer range over 100000 rejected')
  call generate_integer_range(0_int64, 99999_int64, 1_int64, values, status, message)
  call check_int(status, 0, 'integer range of 100000 accepted')
  call check_int(size(values), 100000, 'integer range of 100000 count')
  if (size(values) == 100000) call check_char(values(100000)%s, '99999', 'integer range of 100000 last')

  call generate_integer_range(-huge(1_int64) - 1_int64, huge(1_int64), 1_int64, values, status, message)
  call check_true(status /= 0, 'integer full int64 range is too large')
  call generate_integer_range(-huge(1_int64) - 1_int64, huge(1_int64), huge(1_int64), &
                              values, status, message)
  call check_int(status, 0, 'integer full int64 range with large step accepted')
  call check_int(size(values), 3, 'integer full int64 range with large step count')
  if (size(values) == 3) then
     call check_char(values(1)%s, '-9223372036854775808', 'integer int64 minimum')
     call check_char(values(2)%s, '-1', 'integer int64 range midpoint')
     call check_char(values(3)%s, '9223372036854775806', 'integer int64 range last')
  end if
  call generate_integer_range(huge(1_int64) - 1_int64, huge(1_int64), 1_int64, values, status, message)
  call check_int(status, 0, 'integer range reaches int64 maximum')
  call check_int(size(values), 2, 'integer range at int64 maximum count')
  if (size(values) == 2) call check_char(values(2)%s, '9223372036854775807', 'integer range maximum value')

  ! Decimal range generation and errors
  call generate_decimal_range('0.2', '0.4', '0.1', values, status, message)
  call check_int(status, 0, 'decimal range 0.2..0.4 status')
  call check_int(size(values), 3, 'decimal range 0.2..0.4 count')
  call check_char(values(1)%s, '0.2', 'decimal range 0.2 first')
  call check_char(values(2)%s, '0.3', 'decimal range 0.3 middle')
  call check_char(values(3)%s, '0.4', 'decimal range 0.4 last')

  call generate_decimal_range('0.30', '0.90', '0.30', values, status, message)
  call check_int(status, 0, 'decimal range 0.30..0.90 status')
  call check_int(size(values), 3, 'decimal range 0.30..0.90 count')
  call check_char(values(1)%s, '0.30', 'decimal range 0.30 first')
  call check_char(values(2)%s, '0.60', 'decimal range 0.60 middle')
  call check_char(values(3)%s, '0.90', 'decimal range 0.90 last')

  call generate_decimal_range('0.1', '0.4', '0.2', values, status, message)
  call check_int(status, 0, 'decimal range step not dividing status')
  call check_int(size(values), 2, 'decimal range step not dividing count')
  call check_char(values(1)%s, '0.1', 'decimal range step not dividing first')
  call check_char(values(2)%s, '0.3', 'decimal range step not dividing last')

  call generate_decimal_range('-0.2', '0.2', '0.2', values, status, message)
  call check_int(status, 0, 'decimal range negative start status')
  call check_int(size(values), 3, 'decimal range negative start count')
  call check_char(values(1)%s, '-0.2', 'decimal range negative start first')
  call check_char(values(2)%s, '0.0', 'decimal range negative start middle')
  call check_char(values(3)%s, '0.2', 'decimal range negative start last')

  call generate_decimal_range('abc', '1.0', '0.1', values, status, message)
  call check_true(status /= 0, 'decimal range malformed min rejected')
  call generate_decimal_range('0.0', '1.0', '1.2.3', values, status, message)
  call check_true(status /= 0, 'decimal range malformed step rejected')
  call generate_decimal_range('', '1.0', '0.1', values, status, message)
  call check_true(status /= 0, 'decimal range empty text rejected')
  call generate_decimal_range('0.4', '0.2', '0.1', values, status, message)
  call check_true(status /= 0, 'decimal range empty range rejected')
  call generate_decimal_range('0.0', '1.0', '0.0', values, status, message)
  call check_true(status /= 0, 'decimal range zero step rejected')
  call generate_decimal_range('0.0', '1.0', '-0.1', values, status, message)
  call check_true(status /= 0, 'decimal range negative step rejected')
  call generate_decimal_range('0', '100000', '0.5', values, status, message)
  call check_true(status /= 0, 'decimal range over 100000 rejected')

  call check_decimal_boundary('1.2345678901', '1.2345678902', '0.0000000001', '10 decimal places')
  call check_decimal_boundary('1.23456789012', '1.23456789013', '0.00000000001', '11 decimal places')
  call check_decimal_boundary('1.234567890123', '1.234567890124', '0.000000000001', '12 decimal places')
  call check_decimal_boundary('-1.234567890124', '-1.234567890123', '0.000000000001', &
                              'negative 12 decimal places')

  call generate_decimal_range('-922337203685477580.7', '922337203685477580.7', &
                              '922337203685477580.7', values, status, message)
  call check_int(status, 0, 'decimal wide int64 range accepted')
  call check_int(size(values), 3, 'decimal wide int64 range count')
  if (size(values) == 3) then
     call check_char(values(1)%s, '-922337203685477580.7', 'decimal wide range first')
     call check_char(values(2)%s, '0.0', 'decimal wide range middle')
     call check_char(values(3)%s, '922337203685477580.7', 'decimal wide range last')
  end if
  call generate_decimal_range('-922337203685477580.7', '922337203685477580.7', &
                              '0.1', values, status, message)
  call check_true(status /= 0, 'decimal wide range with small step rejected')
  call check_decimal_boundary('-922337203685477580.8', '-922337203685477580.7', '0.1', &
                              'decimal scaled int64 minimum')
  call check_decimal_boundary('-9223372036854775808', '-9223372036854775807', '1', &
                              'decimal integer int64 minimum')
  call generate_decimal_range('-922337203685477580.9', '-922337203685477580.9', &
                              '0.1', values, status, message)
  call check_true(status /= 0, 'decimal below scaled int64 minimum rejected')
  call generate_decimal_range('922337203685477580.8', '922337203685477580.8', &
                              '0.1', values, status, message)
  call check_true(status /= 0, 'decimal above scaled int64 maximum rejected')

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, ' parameter assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') 'passed: parameter helpers'
  stop

contains

  subroutine check_decimal_boundary(first, last, step, label)
    character(len=*), intent(in) :: first, last, step, label

    call generate_decimal_range(first, last, step, values, status, message)
    call check_int(status, 0, label // ' status')
    call check_int(size(values), 2, label // ' count')
    if (size(values) == 2) then
       call check_char(values(1)%s, first, label // ' first')
       call check_char(values(2)%s, last, label // ' last')
    end if
  end subroutine check_decimal_boundary

  subroutine check_split(input, expected_count, expected1, expected2, expected3)
    character(len=*), intent(in) :: input, expected1, expected2, expected3
    integer, intent(in) :: expected_count
    character(len=:), allocatable :: label

    toks = split_parameter_list(input)
    label = 'split [' // input // ']'
    call check_int(size(toks), expected_count, label // ' count')
    if (expected_count >= 1) call check_char(toks(1)%s, expected1, label // ' token 1')
    if (expected_count >= 2) call check_char(toks(2)%s, expected2, label // ' token 2')
    if (expected_count >= 3) call check_char(toks(3)%s, expected3, label // ' token 3')
  end subroutine check_split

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

  subroutine check_char(actual, expected, label)
    character(len=*), intent(in) :: actual, expected, label
    if (actual == expected) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,A,A)') 'FAIL: ', label, &
             ' actual=[', actual, '] expected=[' // expected // ']'
       failures = failures + 1
    end if
  end subroutine check_char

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

end program test_parameters
