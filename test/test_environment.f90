program test_environment
  use, intrinsic :: iso_fortran_env, only: output_unit, error_unit
  use parameters_mod, only: parameter_value_t
  use environment_mod, only: env_assignment_t, parse_environment_assignments, &
                             substitute_environment_values, shell_quote
  implicit none

  type(env_assignment_t), allocatable :: assignments(:), substituted(:)
  type(parameter_value_t), allocatable :: params(:)
  character(len=:), allocatable :: message
  integer :: status, failures

  failures = 0
  allocate(assignments(0))

  call parse_environment_assignments('A=1 B="two words"', assignments, status, message)
  call check_int(status, 0, 'parse A=1 B="two words" status 0')
  call check_int(size(assignments), 2, 'parse quoted pair count 2')
  call check_assignment(assignments, 'A', '1', 'parse A=1 value')
  call check_assignment(assignments, 'B', 'two words', 'parse quoted B value')

  call parse_environment_assignments('A=', assignments, status, message)
  call check_int(status, 0, 'parse empty value status 0')
  call check_int(size(assignments), 1, 'parse empty value count 1')
  call check_assignment(assignments, 'A', '', 'parse empty value is empty')

  call parse_environment_assignments('A=x=y', assignments, status, message)
  call check_int(status, 0, 'parse value with equals status 0')
  call check_assignment(assignments, 'A', 'x=y', 'parse value keeps second equals')

  call parse_environment_assignments('_A1=v', assignments, status, message)
  call check_int(status, 0, 'parse underscore digit name status 0')
  call check_assignment(assignments, '_A1', 'v', 'parse underscore digit name value')

  call parse_environment_assignments('A=1   B=2', assignments, status, message)
  call check_int(status, 0, 'parse whitespace separated pair status 0')
  call check_int(size(assignments), 2, 'parse whitespace separated pair count 2')

  call parse_environment_assignments('', assignments, status, message)
  call check_int(status, 0, 'parse empty text status 0')
  call check_int(size(assignments), 0, 'parse empty text count 0')
  call parse_environment_assignments('   ' // achar(9) // ' ', assignments, status, message)
  call check_int(status, 0, 'parse whitespace text status 0')
  call check_int(size(assignments), 0, 'parse whitespace text count 0')

  call parse_environment_assignments('novalue', assignments, status, message)
  call check_int(status, 1, 'parse token without equals status 1')
  call check_true(len(message) > 0, 'parse token without equals message')
  call check_int(size(assignments), 0, 'parse token without equals count 0')

  call parse_environment_assignments('1A=1', assignments, status, message)
  call check_int(status, 1, 'parse invalid name 1A status 1')
  call check_true(len(message) > 0, 'parse invalid name 1A message')
  call parse_environment_assignments('A-B=1', assignments, status, message)
  call check_int(status, 1, 'parse invalid name A-B status 1')
  call parse_environment_assignments('=1', assignments, status, message)
  call check_int(status, 1, 'parse empty name status 1')
  call parse_environment_assignments('A.B=1', assignments, status, message)
  call check_int(status, 1, 'parse invalid name A.B status 1')
  call parse_environment_assignments('A="unterminated', assignments, status, message)
  call check_int(status, 1, 'parse unterminated quote status 1')
  call check_true(len(message) > 0, 'parse unterminated quote message')

  call parse_environment_assignments('A=1 A=2 B=3 A=4', assignments, status, message)
  call check_int(status, 0, 'parse duplicates status 0')
  call check_int(size(assignments), 2, 'parse duplicates count 2')
  call check_assignment(assignments, 'A', '4', 'parse duplicates last A wins')
  call check_assignment(assignments, 'B', '3', 'parse duplicates B preserved')

  call parse_environment_assignments('A={x} B=pre{x}post C={y}', assignments, &
                                     status, message)
  call check_int(status, 0, 'parse placeholders status 0')
  allocate(params(2))
  params(1)%name = 'x'
  params(1)%value = '7'
  params(2)%name = 'y'
  params(2)%value = '{x}'
  substituted = substitute_environment_values(assignments, params)
  call check_int(size(substituted), 3, 'substitute environment count 3')
  call check_assignment(substituted, 'A', '7', 'substitute value A=7')
  call check_assignment(substituted, 'B', 'pre7post', 'substitute value B=pre7post')
  call check_assignment(substituted, 'C', '{x}', 'substitute text is not rescanned')

  deallocate(params)
  allocate(params(0))
  substituted = substitute_environment_values(assignments(1:1), params)
  call check_assignment(substituted, 'A', '{x}', 'substitute without params keeps placeholder')

  call check_text(shell_quote('plain'), 'plain', 'shell quote plain')
  call check_text(shell_quote(''), '''''', 'shell quote empty')
  call check_text(shell_quote('x y'), '''x y''', 'shell quote space')
  call check_text(shell_quote('a=b'), '''a=b''', 'shell quote equals')
  call check_text(shell_quote("a'b"), "'a'\''b'", 'shell quote single quote')
  call check_text(shell_quote('a' // achar(10) // 'b'), "'a" // achar(10) // "b'", &
                  'shell quote newline')
  call check_text(shell_quote('a!b'), 'a!b', 'shell quote leaves exclamation')
  call check_text(shell_quote(']'), ']', 'shell quote leaves right bracket')

  if (allocated(assignments)) deallocate(assignments)
  if (allocated(substituted)) deallocate(substituted)
  if (allocated(params)) deallocate(params)
  if (allocated(message)) deallocate(message)

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, ' environment assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') 'passed: environment assignments'

contains

  subroutine check_text(actual, expected, label)
    character(len=*), intent(in) :: actual, expected, label
    if (actual == expected) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,A,A,A)') 'FAIL: ', label, ' actual=[', &
            actual, '] expected=[', expected // ']'
       failures = failures + 1
    end if
  end subroutine check_text

  subroutine check_assignment(list, name, expected, label)
    type(env_assignment_t), intent(in) :: list(:)
    character(len=*), intent(in) :: name, expected, label
    integer :: i

    do i = 1, size(list)
       if (list(i)%name == name) then
          if (list(i)%value /= expected) then
             write(error_unit, '(A,A,A,A,A,A)') 'FAIL: ', label, ' actual=[', &
                  list(i)%value, '] expected=[', expected // ']'
             failures = failures + 1
             return
          end if
          write(output_unit, '(A)') 'ok: ' // label
          return
       end if
    end do
    write(error_unit, '(A,A,A)') 'FAIL: ', label, ' name missing'
    failures = failures + 1
  end subroutine check_assignment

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

end program test_environment
