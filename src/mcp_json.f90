module mcp_json_mod
  implicit none
  private

  integer, parameter, public :: json_null = 0
  integer, parameter, public :: json_bool = 1
  integer, parameter, public :: json_number = 2
  integer, parameter, public :: json_string = 3
  integer, parameter, public :: json_array = 4
  integer, parameter, public :: json_object = 5

  type, public :: json_node
     integer :: kind = json_null
     logical :: logical_value = .false.
     character(len=:), allocatable :: text
     character(len=:), allocatable :: key
     integer :: first_child = 0
     integer :: next_sibling = 0
  end type json_node

  type, public :: json_document
     type(json_node), allocatable :: nodes(:)
     integer :: count = 0
     integer :: root = 0
  end type json_document

  public :: json_parse, json_object_index, json_child_count, json_escape, json_quote, &
            json_compact

contains

  subroutine json_parse(input, doc, ok, message)
    character(len=*), intent(in) :: input
    type(json_document), intent(out) :: doc
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(out) :: message
    integer :: pos

    pos = 1
    ok = .true.
    message = ''
    doc%root = parse_value(doc, input, pos, ok, message)
    if (.not. ok) return
    call skip_ws(input, pos)
    if (pos <= len(input)) then
       ok = .false.
       message = 'unexpected trailing characters'
    end if
  end subroutine json_parse

  recursive integer function parse_value(doc, input, pos, ok, message) result(idx)
    type(json_document), intent(inout) :: doc
    character(len=*), intent(in) :: input
    integer, intent(inout) :: pos
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(inout) :: message
    character(len=1) :: ch
    character(len=:), allocatable :: text

    call skip_ws(input, pos)
    if (pos > len(input)) then
       ok = .false.
       message = 'unexpected end of input'
       idx = 0
       return
    end if
    ch = input(pos:pos)
    select case (ch)
    case ('{')
       idx = parse_object(doc, input, pos, ok, message)
    case ('[')
       idx = parse_array(doc, input, pos, ok, message)
    case ('"')
       idx = new_node(doc, json_string)
       call parse_string(input, pos, text, ok, message)
       if (ok) doc%nodes(idx)%text = text
    case ('t')
       idx = new_node(doc, json_bool)
       call parse_literal(input, pos, 'true', ok, message)
       if (ok) doc%nodes(idx)%logical_value = .true.
    case ('f')
       idx = new_node(doc, json_bool)
       call parse_literal(input, pos, 'false', ok, message)
       if (ok) doc%nodes(idx)%logical_value = .false.
    case ('n')
       idx = new_node(doc, json_null)
       call parse_literal(input, pos, 'null', ok, message)
    case ('-', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9')
       idx = new_node(doc, json_number)
       call parse_number(input, pos, text, ok, message)
       if (ok) doc%nodes(idx)%text = text
    case default
       ok = .false.
       message = 'unexpected character'
       idx = new_node(doc, json_null)
    end select
  end function parse_value

  recursive integer function parse_object(doc, input, pos, ok, message) result(idx)
    type(json_document), intent(inout) :: doc
    character(len=*), intent(in) :: input
    integer, intent(inout) :: pos
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(inout) :: message
    character(len=:), allocatable :: key
    integer :: child, last_child

    ok = .true.
    idx = new_node(doc, json_object)
    pos = pos + 1
    call skip_ws(input, pos)
    if (pos <= len(input)) then
       if (input(pos:pos) == '}') then
          pos = pos + 1
          return
       end if
    end if
    last_child = 0
    do
       call skip_ws(input, pos)
       if (pos > len(input)) then
          ok = .false.
          message = 'unterminated object'
          return
       end if
       if (input(pos:pos) /= '"') then
          ok = .false.
          message = 'object key must be a string'
          return
       end if
       call parse_string(input, pos, key, ok, message)
       if (.not. ok) return
       call skip_ws(input, pos)
       if (pos > len(input)) then
          ok = .false.
          message = 'unterminated object'
          return
       end if
       if (input(pos:pos) /= ':') then
          ok = .false.
          message = 'expected colon after object key'
          return
       end if
       pos = pos + 1
       child = parse_value(doc, input, pos, ok, message)
       if (.not. ok) return
       doc%nodes(child)%key = key
       call attach_child(doc, idx, child, last_child)
       call skip_ws(input, pos)
       if (pos > len(input)) then
          ok = .false.
          message = 'unterminated object'
          return
       end if
       if (input(pos:pos) == ',') then
          pos = pos + 1
          call skip_ws(input, pos)
          if (pos <= len(input)) then
             if (input(pos:pos) == '}') then
                ok = .false.
                message = 'trailing comma in object'
                return
             end if
          end if
          cycle
       else if (input(pos:pos) == '}') then
          pos = pos + 1
          exit
       else
          ok = .false.
          message = 'expected comma or closing brace'
          return
       end if
    end do
  end function parse_object

  recursive integer function parse_array(doc, input, pos, ok, message) result(idx)
    type(json_document), intent(inout) :: doc
    character(len=*), intent(in) :: input
    integer, intent(inout) :: pos
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(inout) :: message
    integer :: child, last_child

    ok = .true.
    idx = new_node(doc, json_array)
    pos = pos + 1
    call skip_ws(input, pos)
    if (pos <= len(input)) then
       if (input(pos:pos) == ']') then
          pos = pos + 1
          return
       end if
    end if
    last_child = 0
    do
       child = parse_value(doc, input, pos, ok, message)
       if (.not. ok) return
       call attach_child(doc, idx, child, last_child)
       call skip_ws(input, pos)
       if (pos > len(input)) then
          ok = .false.
          message = 'unterminated array'
          return
       end if
       if (input(pos:pos) == ',') then
          pos = pos + 1
          call skip_ws(input, pos)
          if (pos <= len(input)) then
             if (input(pos:pos) == ']') then
                ok = .false.
                message = 'trailing comma in array'
                return
             end if
          end if
          cycle
       else if (input(pos:pos) == ']') then
          pos = pos + 1
          exit
       else
          ok = .false.
          message = 'expected comma or closing bracket'
          return
       end if
    end do
  end function parse_array

  integer function new_node(doc, kind) result(idx)
    type(json_document), intent(inout) :: doc
    integer, intent(in) :: kind
    type(json_node), allocatable :: grown(:)

    if (.not. allocated(doc%nodes)) then
       allocate(doc%nodes(16))
       doc%count = 0
    else if (doc%count >= size(doc%nodes)) then
       allocate(grown(size(doc%nodes) * 2))
       grown(1:doc%count) = doc%nodes(1:doc%count)
       call move_alloc(grown, doc%nodes)
    end if
    doc%count = doc%count + 1
    idx = doc%count
    doc%nodes(idx)%kind = kind
    doc%nodes(idx)%logical_value = .false.
    doc%nodes(idx)%first_child = 0
    doc%nodes(idx)%next_sibling = 0
  end function new_node

  subroutine attach_child(doc, parent, child, last_child)
    type(json_document), intent(inout) :: doc
    integer, intent(in) :: parent
    integer, intent(in) :: child
    integer, intent(inout) :: last_child

    if (last_child == 0) then
       doc%nodes(parent)%first_child = child
    else
       doc%nodes(last_child)%next_sibling = child
    end if
    last_child = child
  end subroutine attach_child

  subroutine parse_string(input, pos, output, ok, message)
    character(len=*), intent(in) :: input
    integer, intent(inout) :: pos
    character(len=:), allocatable, intent(out) :: output
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(inout) :: message
    character(len=1) :: ch
    integer :: code, cp, low

    ok = .true.
    output = ''
    pos = pos + 1
    do
       if (pos > len(input)) then
          ok = .false.
          message = 'unterminated string'
          return
       end if
       ch = input(pos:pos)
       code = iachar(ch)
       if (ch == '"') then
          pos = pos + 1
          return
       else if (code < 32) then
          ok = .false.
          message = 'control character in string'
          return
       else if (ch == achar(92)) then
          pos = pos + 1
          if (pos > len(input)) then
             ok = .false.
             message = 'unterminated escape'
             return
          end if
          ch = input(pos:pos)
          select case (ch)
          case ('"')
             output = output // '"'
             pos = pos + 1
          case ('\')
             output = output // achar(92)
             pos = pos + 1
          case ('/')
             output = output // '/'
             pos = pos + 1
          case ('b')
             output = output // achar(8)
             pos = pos + 1
          case ('f')
             output = output // achar(12)
             pos = pos + 1
          case ('n')
             output = output // achar(10)
             pos = pos + 1
          case ('r')
             output = output // achar(13)
             pos = pos + 1
          case ('t')
             output = output // achar(9)
             pos = pos + 1
          case ('u')
             pos = pos + 1
             call parse_hex4(input, pos, cp, ok, message)
             if (.not. ok) return
             if (cp >= 55296 .and. cp <= 56319) then
                if (pos + 5 > len(input)) then
                   ok = .false.
                   message = 'unpaired unicode surrogate'
                   return
                end if
                if (input(pos:pos + 1) /= achar(92) // 'u') then
                   ok = .false.
                   message = 'unpaired unicode surrogate'
                   return
                end if
                pos = pos + 2
                call parse_hex4(input, pos, low, ok, message)
                if (.not. ok) return
                if (low < 56320 .or. low > 57343) then
                   ok = .false.
                   message = 'invalid unicode surrogate pair'
                   return
                end if
                cp = 65536 + (cp - 55296) * 1024 + (low - 56320)
             else if (cp >= 56320 .and. cp <= 57343) then
                ok = .false.
                message = 'unpaired unicode surrogate'
                return
             end if
             output = output // encode_utf8(cp)
          case default
             ok = .false.
             message = 'invalid string escape'
             return
          end select
       else
          output = output // ch
          pos = pos + 1
       end if
    end do
  end subroutine parse_string

  subroutine parse_hex4(input, pos, value, ok, message)
    character(len=*), intent(in) :: input
    integer, intent(inout) :: pos
    integer, intent(out) :: value
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(inout) :: message
    integer :: i, digit

    value = 0
    if (pos + 3 > len(input)) then
       ok = .false.
       message = 'incomplete unicode escape'
       return
    end if
    do i = 0, 3
       digit = hex_digit(input(pos + i:pos + i))
       if (digit < 0) then
          ok = .false.
          message = 'invalid unicode escape'
          return
       end if
       value = value * 16 + digit
    end do
    pos = pos + 4
    ok = .true.
  end subroutine parse_hex4

  integer function hex_digit(ch) result(value)
    character(len=1), intent(in) :: ch
    integer :: code
    code = iachar(ch)
    if (code >= iachar('0') .and. code <= iachar('9')) then
       value = code - iachar('0')
    else if (code >= iachar('a') .and. code <= iachar('f')) then
       value = code - iachar('a') + 10
    else if (code >= iachar('A') .and. code <= iachar('F')) then
       value = code - iachar('A') + 10
    else
       value = -1
    end if
  end function hex_digit

  function encode_utf8(cp) result(text)
    integer, intent(in) :: cp
    character(len=:), allocatable :: text
    if (cp <= 127) then
       text = achar(cp)
    else if (cp <= 2047) then
       text = achar(192 + cp / 64) // achar(128 + mod(cp, 64))
    else if (cp <= 65535) then
       text = achar(224 + cp / 4096) // &
            achar(128 + mod(cp / 64, 64)) // achar(128 + mod(cp, 64))
    else
       text = achar(240 + cp / 262144) // &
            achar(128 + mod(cp / 4096, 64)) // &
            achar(128 + mod(cp / 64, 64)) // achar(128 + mod(cp, 64))
    end if
  end function encode_utf8

  subroutine parse_number(input, pos, output, ok, message)
    character(len=*), intent(in) :: input
    integer, intent(inout) :: pos
    character(len=:), allocatable, intent(out) :: output
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(inout) :: message
    integer :: start

    ok = .true.
    start = pos
    if (input(pos:pos) == '-') pos = pos + 1
    if (pos > len(input)) then
       ok = .false.
       message = 'invalid number'
       output = ''
       return
    end if
    if (input(pos:pos) == '0') then
       pos = pos + 1
    else if (input(pos:pos) >= '1' .and. input(pos:pos) <= '9') then
       do
          pos = pos + 1
          if (pos > len(input)) exit
          if (input(pos:pos) < '0' .or. input(pos:pos) > '9') exit
       end do
    else
       ok = .false.
       message = 'invalid number'
       output = ''
       return
    end if
    if (pos <= len(input)) then
       if (input(pos:pos) == '.') then
          pos = pos + 1
          if (pos > len(input)) then
             ok = .false.
             message = 'invalid number'
             output = ''
             return
          end if
          if (input(pos:pos) < '0' .or. input(pos:pos) > '9') then
             ok = .false.
             message = 'invalid number'
             output = ''
             return
          end if
          do
             pos = pos + 1
             if (pos > len(input)) exit
             if (input(pos:pos) < '0' .or. input(pos:pos) > '9') exit
          end do
       end if
    end if
    if (pos <= len(input)) then
       if (input(pos:pos) == 'e' .or. input(pos:pos) == 'E') then
          pos = pos + 1
          if (pos <= len(input)) then
             if (input(pos:pos) == '+' .or. input(pos:pos) == '-') pos = pos + 1
          end if
          if (pos > len(input)) then
             ok = .false.
             message = 'invalid number'
             output = ''
             return
          end if
          if (input(pos:pos) < '0' .or. input(pos:pos) > '9') then
             ok = .false.
             message = 'invalid number'
             output = ''
             return
          end if
          do
             pos = pos + 1
             if (pos > len(input)) exit
             if (input(pos:pos) < '0' .or. input(pos:pos) > '9') exit
          end do
       end if
    end if
    output = input(start:pos - 1)
  end subroutine parse_number

  subroutine parse_literal(input, pos, literal, ok, message)
    character(len=*), intent(in) :: input
    integer, intent(inout) :: pos
    character(len=*), intent(in) :: literal
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(inout) :: message
    integer :: n

    n = len(literal)
    if (pos + n - 1 > len(input)) then
       ok = .false.
       message = 'unexpected end of input'
       return
    end if
    if (input(pos:pos + n - 1) /= literal) then
       ok = .false.
       message = 'invalid literal'
       return
    end if
    pos = pos + n
    ok = .true.
  end subroutine parse_literal

  subroutine skip_ws(input, pos)
    character(len=*), intent(in) :: input
    integer, intent(inout) :: pos
    do while (pos <= len(input))
       if (input(pos:pos) == ' ' .or. input(pos:pos) == achar(9) .or. &
            input(pos:pos) == achar(10) .or. input(pos:pos) == achar(13)) then
          pos = pos + 1
       else
          exit
       end if
    end do
  end subroutine skip_ws

  integer function json_object_index(doc, parent, key) result(idx)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: parent
    character(len=*), intent(in) :: key
    integer :: child

    idx = 0
    if (parent <= 0) return
    if (parent > doc%count) return
    if (doc%nodes(parent)%kind /= json_object) return
    child = doc%nodes(parent)%first_child
    do while (child /= 0)
       if (doc%nodes(child)%key == key) then
          idx = child
          return
       end if
       child = doc%nodes(child)%next_sibling
    end do
  end function json_object_index

  integer function json_child_count(doc, parent) result(count)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: parent
    integer :: child

    count = 0
    if (parent <= 0) return
    if (parent > doc%count) return
    child = doc%nodes(parent)%first_child
    do while (child /= 0)
       count = count + 1
       child = doc%nodes(child)%next_sibling
    end do
  end function json_child_count

  function json_escape(text) result(escaped)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: escaped
    character(len=1) :: ch
    integer :: i, code

    escaped = ''
    do i = 1, len(text)
       ch = text(i:i)
       code = iachar(ch)
       select case (code)
       case (34)
          escaped = escaped // achar(92) // '"'
       case (92)
          escaped = escaped // achar(92) // achar(92)
       case (8)
          escaped = escaped // achar(92) // 'b'
       case (12)
          escaped = escaped // achar(92) // 'f'
       case (10)
          escaped = escaped // achar(92) // 'n'
       case (13)
          escaped = escaped // achar(92) // 'r'
       case (9)
          escaped = escaped // achar(92) // 't'
       case default
          if (code < 32) then
             escaped = escaped // achar(92) // 'u00' // &
                  hex_digit_char(code / 16) // hex_digit_char(mod(code, 16))
          else
             escaped = escaped // ch
          end if
       end select
    end do
  end function json_escape

  function json_quote(text) result(quoted)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: quoted
    quoted = '"' // json_escape(text) // '"'
  end function json_quote

  recursive function json_compact(doc, idx) result(text)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: idx
    character(len=:), allocatable :: text
    character(len=:), allocatable :: part
    integer :: child
    character(len=:), allocatable :: key_text

    select case (doc%nodes(idx)%kind)
    case (json_null)
       text = 'null'
    case (json_bool)
       if (doc%nodes(idx)%logical_value) then
          text = 'true'
       else
          text = 'false'
       end if
    case (json_number)
       text = doc%nodes(idx)%text
    case (json_string)
       text = json_quote(doc%nodes(idx)%text)
    case (json_array)
       text = '['
       child = doc%nodes(idx)%first_child
       do while (child /= 0)
          if (len(text) > 1) text = text // ','
          part = json_compact(doc, child)
          text = text // part
          child = doc%nodes(child)%next_sibling
       end do
       text = text // ']'
    case (json_object)
       text = '{'
       child = doc%nodes(idx)%first_child
       do while (child /= 0)
          if (len(text) > 1) text = text // ','
          key_text = doc%nodes(child)%key
          part = json_compact(doc, child)
          text = text // json_quote(key_text) // ':' // part
          child = doc%nodes(child)%next_sibling
       end do
       text = text // '}'
    case default
       text = 'null'
    end select
  end function json_compact

  function hex_digit_char(value) result(ch)
    integer, intent(in) :: value
    character(len=1) :: ch
    if (value < 10) then
       ch = achar(iachar('0') + value)
    else
       ch = achar(iachar('a') + value - 10)
    end if
  end function hex_digit_char

end module mcp_json_mod
