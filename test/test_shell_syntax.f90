program test_shell_syntax
  use, intrinsic :: iso_fortran_env, only: output_unit, error_unit
  use shell_syntax_mod, only: starts_with_assignment, first_unquoted_operator
  implicit none

  integer :: failures
  character(len=1) :: nl, tab, cr

  failures = 0
  nl = achar(10)
  tab = achar(9)
  cr = achar(13)

  ! starts_with_assignment reference vectors
  call expect_assignment('A=1 command', .true.)
  call expect_assignment('A=$HOME command', .true.)
  call expect_assignment('A=', .true.)
  call expect_assignment("_A2='hello world' B=2 command", .true.)
  call expect_assignment('A=1', .true.)
  call expect_assignment(' # comment' // nl // ' A=1 command', .true.)
  call expect_assignment('# comment' // nl // ' A=1 command', .true.)

  call expect_assignment('', .false.)
  call expect_assignment('# A=1 command', .false.)
  call expect_assignment('command A=1', .false.)
  call expect_assignment('env A=1 command', .false.)
  call expect_assignment("'A=1' command", .false.)
  call expect_assignment('"A"=1 command', .false.)
  call expect_assignment('A\=1 command', .false.)
  call expect_assignment('./A=1 command', .false.)
  call expect_assignment('1A=1 command', .false.)
  call expect_assignment('A-B=1 command', .false.)
  call expect_assignment('=1 command', .false.)
  call expect_assignment('A', .false.)

  ! first_unquoted_operator reference vectors
  call expect_operator('&&', '&&')
  call expect_operator('||', '||')
  call expect_operator('|', '|')
  call expect_operator(';', ';')
  call expect_operator('>', '>')
  call expect_operator('>>', '>>')
  call expect_operator('<', '<')
  call expect_operator('echo a >> out && next', '>>')
  call expect_operator('echo \' // nl // '&& next', '&&')
  call expect_operator('echo &\' // nl // '& next', '&&')
  call expect_operator('echo &&\' // nl // ' next', '&&')
  call expect_operator('echo # &&' // nl // 'next | cat', '|')
  call expect_operator('echo "&&" || next', '||')
  call expect_operator('echo \&\& | cat', '|')

  call expect_operator('echo "&&"', '')
  call expect_operator("echo '&&'", '')
  call expect_operator('echo \&\&', '')
  call expect_operator('echo &\&', '')
  call expect_operator('echo ''&''"&"', '')
  call expect_operator('echo ""&&', '')
  call expect_operator("echo &&''", '')
  call expect_operator('python -c "print(1 > 0)"', '')
  call expect_operator("sh -c 'true && false'", '')
  call expect_operator('sh -c "echo ''a | b'' && false"', '')
  call expect_operator('sh -c ''echo "a | b" && false''', '')
  call expect_operator('echo "escaped \" && still quoted"', '')
  call expect_operator('echo hello>out', '')
  call expect_operator('true&&false', '')
  call expect_operator('echo a;', '')
  call expect_operator('echo 2> out', '')
  call expect_operator('echo >>> out', '')
  call expect_operator('echo $VARIABLE *.rs ~/path NAME=value', '')
  call expect_operator('echo # && ignored', '')
  call expect_operator('echo foo#bar', '')
  call expect_operator('echo' // char(194) // char(160) // '&&', '')
  call expect_operator('echo &&' // cr, '')

  ! Malformed commands without errors
  call expect_operator('', '')
  call expect_operator('\' // nl, '')
  call expect_operator('\', '')
  call expect_operator('echo \', '')
  call expect_operator("echo 'unclosed &&", '')
  call expect_operator('echo "unclosed &&', '')
  call expect_operator('echo "unclosed\', '')

  ! Comment and continuation tokenization
  call expect_operator('# ignored &&', '')
  call expect_operator('echo # ignored &&' // nl // 'next | cat', '|')
  call expect_operator('\' // nl // ' echo \' // nl // '&& more', '&&')
  call expect_operator('\' // nl // '# comment' // nl // 'echo', '')
  call expect_operator('echo' // tab // '&&', '&&')

  ! Shell-syntax edge cases: assignments across continuations and quotes
  call expect_assignment('\' // nl // ' A=1 command', .true.)
  call expect_assignment('A=' // "'hello" // nl // "world'" // ' command', .true.)
  call expect_assignment('A=1' // nl // 'B=2 command', .true.)
  call expect_assignment('A' // nl // '=1 command', .false.)
  call expect_assignment('A' // tab // '=1 command', .false.)
  call expect_assignment(char(195) // char(169) // '=1 command', .false.)

  ! Command substitution and arithmetic substitution
  call expect_operator('echo $(echo a && echo b)', '&&')
  call expect_operator('echo $(echo a || echo b)', '||')
  call expect_operator('echo $(echo a | cat)', '|')
  call expect_operator('echo $(echo a > out)', '>')
  call expect_operator('echo $(echo $(echo a && echo b))', '&&')
  call expect_operator('echo $(echo "a && b")', '')
  call expect_operator("echo $(echo 'a && b')", '')
  call expect_operator('echo $(echo a \&\& b)', '')
  call expect_operator('echo $((1 + 2))', '')
  call expect_operator('echo $((1 && 2))', '&&')
  call expect_operator('echo $(echo a; echo b)', '')

  ! Backticks
  call expect_operator('echo `true && false`', '&&')
  call expect_operator('echo `true || false`', '||')
  call expect_operator('echo `echo "a && b"`', '')
  call expect_operator("echo `echo 'a && b'`", '')
  call expect_operator('echo `echo \&\&`', '')

  ! Heredocs
  call expect_operator('cat <<EOF' // nl // 'hello && echo bad' // nl // 'EOF', '&&')
  call expect_operator('cat <<EOF' // nl // 'hello | grep h' // nl // 'EOF', '|')
  call expect_operator("cat <<'EOF'" // nl // 'hello' // nl // 'EOF', '')

  ! Subshell and brace groups
  call expect_operator('(echo a && echo b)', '&&')
  call expect_operator('{ echo a && echo b; }', '&&')
  call expect_operator('{ echo a; echo b; }', '')

  ! Nesting, quotes, and line continuations
  call expect_operator('echo "$(printf ''%s'' ''a && b'')"', '')
  call expect_operator('echo "$(echo "a && b")"', '&&')
  call expect_operator('echo a \' // nl // '\' // nl // ' && b', '&&')
  call expect_operator('echo a' // cr // nl // '&& b', '&&')

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, ' shell syntax assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') 'passed: shell syntax guard'
  stop

contains

  subroutine expect_assignment(command, expected)
    character(len=*), intent(in) :: command
    logical, intent(in) :: expected
    logical :: actual
    actual = starts_with_assignment(command)
    if (actual .eqv. expected) then
       write(output_unit, '(A)') 'ok: assignment ' // expected_word(expected) // &
            ' [' // visible(command) // ']'
    else
       write(error_unit, '(A)') 'FAIL: assignment expected ' // &
            expected_word(expected) // ' for [' // visible(command) // ']'
       failures = failures + 1
    end if
  end subroutine expect_assignment

  function expected_word(value) result(text)
    logical, intent(in) :: value
    character(len=:), allocatable :: text

    if (value) then
       text = 'true'
    else
       text = 'false'
    end if
  end function expected_word

  subroutine expect_operator(command, expected)
    character(len=*), intent(in) :: command, expected
    character(len=:), allocatable :: actual
    actual = first_unquoted_operator(command)
    if (actual == expected) then
       if (len(expected) == 0) then
          write(output_unit, '(A)') 'ok: operator none [' // visible(command) // ']'
       else
          write(output_unit, '(A)') 'ok: operator ' // expected // ' [' // &
               visible(command) // ']'
       end if
    else
       write(error_unit, '(A,A,A,A,A)') 'FAIL: operator expected [', expected, &
            '] actual [', actual, '] for [' // visible(command) // ']'
       failures = failures + 1
    end if
  end subroutine expect_operator

  function visible(text) result(out)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: out
    integer :: i, code

    out = ''
    do i = 1, len(text)
       code = iachar(text(i:i))
       if (code == 10) then
          out = out // '\n'
       else if (code == 9) then
          out = out // '\t'
       else if (code == 13) then
          out = out // '\r'
       else
          out = out // text(i:i)
       end if
    end do
  end function visible

end program test_shell_syntax
