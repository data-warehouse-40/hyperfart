module environment_mod
  use tokenizer_mod, only: string_t, tokenize
  use parameters_mod, only: parameter_value_t, substitute_parameters
  implicit none
  private
  public :: env_assignment_t, parse_environment_assignments, &
            substitute_environment_values, shell_quote

  type :: env_assignment_t
    character(len=:), allocatable :: name
    character(len=:), allocatable :: value
  end type env_assignment_t

contains

  pure function shell_quote(value) result(text)
    character(len=*), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=1) :: c
    integer :: i
    logical :: special

    if (len(value) == 0) then
       text = "''"
       return
    end if
    special = .false.
    do i = 1, len(value)
       c = value(i:i)
       if (c == '|' .or. c == '&' .or. c == ';' .or. c == '<' .or. c == '>' .or. &
           c == '(' .or. c == ')' .or. c == '$' .or. c == '`' .or. c == '\' .or. &
           c == '"' .or. c == ' ' .or. c == achar(9) .or. c == achar(10) .or. &
           c == '*' .or. c == '?' .or. c == '[' .or. c == '#' .or. c == '~' .or. &
           c == '=' .or. c == '%' .or. c == "'") then
          special = .true.
          exit
       end if
    end do
    if (.not. special) then
       text = value
       return
    end if
    text = "'"
    do i = 1, len(value)
       if (value(i:i) == "'") then
          text = text // "'\''"
       else
          text = text // value(i:i)
       end if
    end do
    text = text // "'"
  end function shell_quote

  subroutine parse_environment_assignments(text, assignments, status, message)
    character(len=*), intent(in) :: text
    type(env_assignment_t), allocatable, intent(out) :: assignments(:)
    integer, intent(out) :: status
    character(len=:), allocatable, intent(out) :: message

    type(string_t), allocatable :: words(:)
    type(env_assignment_t), allocatable :: work(:)
    character(len=:), allocatable :: token_message, word, name, value
    integer :: tok_status, i, j, eq, n, count, existing
    logical :: valid_name

    status = 0
    message = ''
    allocate(assignments(0))
    if (len_trim(text) == 0) return

    call tokenize(text, words, tok_status, token_message)
    if (tok_status /= 0) then
       status = 1
       message = "Failed to parse '--env' assignments: " // token_message
       return
    end if
    n = size(words)
    if (n == 0) return

    allocate(work(n))
    count = 0
    do i = 1, n
       word = words(i)%s
       eq = index(word, '=')
       if (eq == 0) then
          status = 1
          message = "Invalid value '" // word // "' for '--env': expected " // &
                    'an assignment like NAME=value or NAME="quoted value".'
          return
       end if
       name = word(1:eq - 1)
       value = word(eq + 1:)
       call validate_environment_name(name, valid_name)
       if (.not. valid_name) then
          status = 1
          message = "Invalid environment variable name '" // name // "' in '--env'"
          return
       end if
       existing = 0
       do j = 1, count
          if (work(j)%name == name) then
             existing = j
             exit
          end if
       end do
       if (existing > 0) then
          do j = existing, count - 1
             work(j)%name = work(j + 1)%name
             work(j)%value = work(j + 1)%value
          end do
          count = count - 1
       end if
       count = count + 1
       work(count)%name = name
       work(count)%value = value
    end do

    deallocate(assignments)
    allocate(assignments(count))
    do i = 1, count
       assignments(i)%name = work(i)%name
       assignments(i)%value = work(i)%value
    end do
  end subroutine parse_environment_assignments

  pure subroutine validate_environment_name(name, valid)
    character(len=*), intent(in) :: name
    logical, intent(out) :: valid
    integer :: i, code

    valid = .false.
    if (len(name) == 0) return
    do i = 1, len(name)
       code = iachar(name(i:i))
       if (i == 1) then
          if (.not. ((code >= iachar('A') .and. code <= iachar('Z')) .or. &
                     (code >= iachar('a') .and. code <= iachar('z')) .or. &
                     code == iachar('_'))) return
       else
          if (.not. ((code >= iachar('A') .and. code <= iachar('Z')) .or. &
                     (code >= iachar('a') .and. code <= iachar('z')) .or. &
                     (code >= iachar('0') .and. code <= iachar('9')) .or. &
                     code == iachar('_'))) return
       end if
    end do
    valid = .true.
  end subroutine validate_environment_name

  pure function substitute_environment_values(assignments, params) result(out)
    type(env_assignment_t), intent(in) :: assignments(:)
    type(parameter_value_t), intent(in) :: params(:)
    type(env_assignment_t), allocatable :: out(:)
    integer :: i

    allocate(out(size(assignments)))
    do i = 1, size(assignments)
       out(i)%name = assignments(i)%name
       out(i)%value = substitute_parameters(assignments(i)%value, params)
    end do
  end function substitute_environment_values

end module environment_mod
