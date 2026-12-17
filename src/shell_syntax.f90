module shell_syntax_mod
  ! Direct-mode shell-syntax detection follows hyperfine 2.0.0
  ! (src/shell_syntax.rs, commit c5161524980522320c7d3425e714cc0965a869a5).
  implicit none
  private
  public :: starts_with_assignment, first_unquoted_operator

  character(len=1), parameter :: line_feed = achar(10)
  character(len=1), parameter :: tab = achar(9)
  character(len=1), parameter :: backslash = '\'
  character(len=1), parameter :: hash = '#'
  character(len=1), parameter :: single_quote = "'"
  character(len=1), parameter :: double_quote = '"'

contains

  pure function starts_with_assignment(command) result(found)
    character(len=*), intent(in) :: command
    logical :: found
    character(len=:), allocatable :: token
    integer :: pos, i, code
    logical :: has_token

    found = .false.
    token = ''
    pos = 1
    call next_token(command, pos, token, has_token)
    if (.not. has_token) return
    if (len(token) == 0) return
    code = iachar(token(1:1))
    if (.not. ((code >= 65 .and. code <= 90) .or. &
               (code >= 97 .and. code <= 122) .or. code == 95)) return
    do i = 2, len(token)
       if (token(i:i) == '=') then
          found = .true.
          return
       end if
       code = iachar(token(i:i))
       if (.not. ((code >= 48 .and. code <= 57) .or. &
                  (code >= 65 .and. code <= 90) .or. &
                  (code >= 97 .and. code <= 122) .or. code == 95)) return
    end do
  end function starts_with_assignment

  pure function first_unquoted_operator(command) result(operator)
    character(len=*), intent(in) :: command
    character(len=:), allocatable :: operator
    character(len=:), allocatable :: token, joined
    integer :: pos
    logical :: found

    operator = ''
    token = ''
    joined = ''
    pos = 1
    do
       call next_token(command, pos, token, found)
       if (.not. found) return
       joined = without_continuations(token)
       if (joined == '&&' .or. joined == '||' .or. joined == '|' .or. &
           joined == ';' .or. joined == '>' .or. joined == '>>' .or. &
           joined == '<') then
          operator = joined
          return
       end if
    end do
  end function first_unquoted_operator

  pure function without_continuations(token) result(joined)
    character(len=*), intent(in) :: token
    character(len=:), allocatable :: joined
    integer :: i, n

    joined = ''
    n = len(token)
    i = 1
    do while (i <= n)
       if (token(i:i) == backslash) then
          if (i + 1 <= n) then
             if (token(i + 1:i + 1) == line_feed) then
                i = i + 2
                cycle
             end if
          end if
       end if
       joined = joined // token(i:i)
       i = i + 1
    end do
  end function without_continuations

  pure subroutine next_token(command, pos, token, found)
    character(len=*), intent(in) :: command
    integer, intent(inout) :: pos
    character(len=:), allocatable, intent(out) :: token
    logical, intent(out) :: found

    integer :: n, start, end_pos
    character(len=1) :: c
    logical :: in_single, in_double

    token = ''
    found = .false.
    n = len(command)
    if (pos < 1) pos = 1

    ! Skip whitespace, comments, and backslash-newline continuations.
    do while (pos <= n)
       c = command(pos:pos)
       if (c == ' ' .or. c == tab .or. c == line_feed) then
          pos = pos + 1
       else if (c == hash) then
          do while (pos <= n)
             if (command(pos:pos) == line_feed) then
                pos = pos + 1
                exit
             end if
             pos = pos + 1
          end do
       else if (c == backslash) then
          if (pos + 1 <= n) then
             if (command(pos + 1:pos + 1) == line_feed) then
                pos = pos + 2
             else
                exit
             end if
          else
             exit
          end if
       else
          exit
       end if
    end do

    if (pos > n) return

    start = pos
    in_single = .false.
    in_double = .false.
    do while (pos <= n)
       c = command(pos:pos)
       if (in_single) then
          if (c == single_quote) in_single = .false.
          pos = pos + 1
       else if (in_double) then
          if (c == double_quote) then
             in_double = .false.
             pos = pos + 1
          else if (c == backslash) then
             pos = pos + 2
          else
             pos = pos + 1
          end if
       else
          if (c == single_quote) then
             in_single = .true.
             pos = pos + 1
          else if (c == double_quote) then
             in_double = .true.
             pos = pos + 1
          else if (c == backslash) then
             pos = pos + 2
          else if (c == ' ' .or. c == tab .or. c == line_feed) then
             exit
          else
             pos = pos + 1
          end if
       end if
    end do

    end_pos = min(pos - 1, n)
    token = command(start:end_pos)
    found = .true.
    if (pos <= n) pos = pos + 1
  end subroutine next_token

end module shell_syntax_mod
