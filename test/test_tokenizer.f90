program test_tokenizer
  use, intrinsic :: iso_fortran_env, only: output_unit, error_unit
  use tokenizer_mod, only: string_t, tokenize
  implicit none

  integer :: failures

  failures = 0

  call check_tokens('sleep 0.05', '[sleep][0.05]', 'simple whitespace splits words')
  call check_tokens('  echo    "a   b"   c ', '[echo][a   b][c]', &
                    'multiple spaces and spaces inside double quotes')
  call check_tokens("echo 'a b'", '[echo][a b]', 'single quotes group text')
  call check_tokens("echo 'a\b'", '[echo][a\b]', 'backslash is literal inside single quotes')
  call check_tokens('echo "a b"', '[echo][a b]', 'double quotes group text')
  call check_tokens('echo "a\"b"', '[echo][a"b]', &
                    'backslash escapes double quote inside double quotes')
  call check_tokens('echo "a\\b"', '[echo][a\b]', 'escaped backslash inside double quotes')
  call check_tokens('echo a\ b', '[echo][a b]', 'backslash escapes space outside quotes')
  call check_tokens('echo a\\b', '[echo][a\b]', 'backslash escapes backslash outside quotes')
  call check_tokens('echo \"x\"', '[echo]["x"]', 'backslash escapes double quote outside quotes')
  call check_tokens('echo ""', '[echo][]', 'empty double-quoted argument')
  call check_tokens("echo ''", '[echo][]', 'empty single-quoted argument')
  call check_tokens("echo a''b", '[echo][ab]', 'empty single-quoted text inside a word')
  call check_tokens('echo ""x', '[echo][x]', 'empty double-quoted prefix inside a word')
  call check_tokens('echo x""', '[echo][x]', 'empty double-quoted suffix inside a word')
  call check_tokens('echo "a b"c', '[echo][a bc]', 'adjacent quoted and unquoted text')
  call check_tokens("echo 'a '", '[echo][a ]', 'trailing space preserved inside quotes')
  call check_tokens("echo ""a'b""", "[echo][a'b]", 'single quote literal inside double quotes')
  call check_tokens('   ', '', 'whitespace-only input yields no tokens')
  call check_error("echo 'abc", 'unterminated single quote is an error')
  call check_error('echo "abc', 'unterminated double quote is an error')
  call check_error('echo abc\', 'trailing backslash is an error')

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, ' tokenizer assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') 'passed: tokenizer'

contains

  function describe(tokens) result(text)
    type(string_t), intent(in) :: tokens(:)
    character(len=:), allocatable :: text
    integer :: i

    text = ''
    do i = 1, size(tokens)
       text = text // '[' // tokens(i)%s // ']'
    end do
  end function describe

  subroutine check_tokens(input, expected, label)
    character(len=*), intent(in) :: input, expected, label
    type(string_t), allocatable :: tokens(:)
    character(len=:), allocatable :: message, actual
    integer :: status

    allocate(tokens(0))
    call tokenize(input, tokens, status, message)
    actual = describe(tokens)
    if (status == 0 .and. actual == expected) then
       call report_pass(label)
    else
       call report_fail(label, 'status=' // int_text(status) // ' tokens=' // actual)
    end if
  end subroutine check_tokens

  subroutine check_error(input, label)
    character(len=*), intent(in) :: input, label
    type(string_t), allocatable :: tokens(:)
    character(len=:), allocatable :: message
    integer :: status

    allocate(tokens(0))
    call tokenize(input, tokens, status, message)
    if (status /= 0 .and. len(message) > 0) then
       call report_pass(label)
    else
       call report_fail(label, 'expected error status, got status=' // int_text(status))
    end if
  end subroutine check_error

  function int_text(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int_text

  subroutine report_pass(label)
    character(len=*), intent(in) :: label
    write(output_unit, '(A)') 'ok: ' // label
  end subroutine report_pass

  subroutine report_fail(label, detail)
    character(len=*), intent(in) :: label, detail
    write(error_unit, '(A,A,A,A)') 'FAIL: ', label, ' (', detail // ')'
    failures = failures + 1
  end subroutine report_fail

end program test_tokenizer
