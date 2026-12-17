module tokenizer_mod
  implicit none
  private
  public :: string_t, tokenize

  type :: string_t
    character(len=:), allocatable :: s
  end type string_t

contains

  ! Split a command into argv words using shell-like quoting rules:
  ! whitespace separates words, single quotes are literal, double quotes
  ! group text, and backslash escapes the next character outside single
  ! quotes. An empty quoted word yields an empty argument.
  subroutine tokenize(input, tokens, status, message)
    character(len=*), intent(in) :: input
    type(string_t), allocatable, intent(out) :: tokens(:)
    integer, intent(out) :: status
    character(len=:), allocatable, intent(out) :: message

    type(string_t), allocatable :: work(:)
    character(len=:), allocatable :: current
    character(len=1) :: c
    integer :: n, i, count, current_len
    logical :: in_word, in_single, in_double

    status = 0
    message = ''
    n = len(input)
    if (n == 0) then
       allocate(tokens(0))
       return
    end if

    allocate(character(len=n) :: current)
    allocate(work(n + 1))
    current_len = 0
    count = 0
    in_word = .false.
    in_single = .false.
    in_double = .false.

    i = 1
    do while (i <= n)
       c = input(i:i)
       if (in_single) then
          if (c == "'") then
             in_single = .false.
          else
             call append_char(c)
          end if
       else if (in_double) then
          if (c == '"') then
             in_double = .false.
          else if (c == '\') then
             i = i + 1
             if (i > n) then
                call tokenize_error('trailing backslash in command')
                return
             end if
             call append_char(input(i:i))
          else
             call append_char(c)
          end if
       else
          if (is_space(c)) then
             if (in_word) then
                call finish_word()
             end if
          else if (c == "'") then
             in_single = .true.
             in_word = .true.
          else if (c == '"') then
             in_double = .true.
             in_word = .true.
          else if (c == '\') then
             i = i + 1
             if (i > n) then
                call tokenize_error('trailing backslash in command')
                return
             end if
             call append_char(input(i:i))
             in_word = .true.
          else
             call append_char(c)
             in_word = .true.
          end if
       end if
       i = i + 1
    end do

    if (in_single .or. in_double) then
       call tokenize_error('unterminated quote in command')
       return
    end if
    if (in_word) call finish_word()

    allocate(tokens(count))
    do i = 1, count
       tokens(i)%s = work(i)%s
    end do

  contains

    subroutine append_char(ch)
      character(len=1), intent(in) :: ch
      current_len = current_len + 1
      current(current_len:current_len) = ch
    end subroutine append_char

    subroutine finish_word()
      count = count + 1
      work(count)%s = current(1:current_len)
      current_len = 0
      in_word = .false.
    end subroutine finish_word

    subroutine tokenize_error(err_message)
      character(len=*), intent(in) :: err_message
      status = 1
      message = err_message
      allocate(tokens(0))
    end subroutine tokenize_error

  end subroutine tokenize

  pure function is_space(c) result(res)
    character(len=1), intent(in) :: c
    logical :: res
    res = c == ' ' .or. c == achar(9) .or. c == achar(10) .or. &
          c == achar(11) .or. c == achar(12) .or. c == achar(13)
  end function is_space

end module tokenizer_mod
