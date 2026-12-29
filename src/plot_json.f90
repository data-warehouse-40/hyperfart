module plot_json_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite, &
       ieee_set_flag, ieee_overflow
  implicit none
  private

  public :: plot_result_t, plot_document_t, parse_export_json, read_text_file, &
            result_display_name, json_max_depth

  ! Maximum number of nested JSON containers (objects and arrays) accepted.
  ! The top-level export object counts as depth 1.
  integer, parameter :: json_max_depth = 64

  integer, parameter :: kind_object = 1
  integer, parameter :: kind_array = 2
  integer, parameter :: kind_string = 3
  integer, parameter :: kind_number = 4
  integer, parameter :: kind_bool = 5
  integer, parameter :: kind_null = 6

  type :: plot_result_t
    character(len=:), allocatable :: command
    logical :: has_name = .false.
    character(len=:), allocatable :: name
    real(real64), allocatable :: values(:)
    logical :: has_parameter = .false.
    character(len=:), allocatable :: parameter_name
    real(real64) :: parameter_value = 0.0_real64
    logical :: parameter_valid = .false.
  end type plot_result_t

  type :: plot_document_t
    integer :: schema_version = 0
    character(len=:), allocatable :: version_key
    character(len=:), allocatable :: version_value
    character(len=:), allocatable :: primary_metric
    character(len=:), allocatable :: metric
    type(plot_result_t), allocatable :: results(:)
  end type plot_document_t

  type :: json_node_t
    integer :: kind = 0
    integer :: first_child = 0
    integer :: next_sibling = 0
    character(len=:), allocatable :: key
    character(len=:), allocatable :: sval
    real(real64) :: nval = 0.0_real64
    logical :: bval = .false.
  end type json_node_t

  type :: json_tree_t
    type(json_node_t), allocatable :: nodes(:)
    integer :: count = 0
    integer :: capacity = 0
  end type json_tree_t

  type :: json_parser_t
    character(len=:), allocatable :: text
    integer :: len = 0
    integer :: pos = 1
    logical :: failed = .false.
    character(len=:), allocatable :: err
    type(json_tree_t) :: tree
  end type json_parser_t

contains

  subroutine read_text_file(path, text, ok, errmsg)
    character(len=*), intent(in) :: path
    character(len=:), allocatable, intent(out) :: text
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(out) :: errmsg
    integer :: unit, ios
    integer(int64) :: nbytes

    ok = .false.
    errmsg = ''
    open(newunit=unit, file=path, access='stream', form='unformatted', &
         status='old', action='read', iostat=ios)
    if (ios /= 0) then
       errmsg = "could not open file '" // path // "'"
       return
    end if
    inquire(unit=unit, size=nbytes, iostat=ios)
    if (ios /= 0 .or. nbytes < 0_int64) then
       close(unit)
       errmsg = "could not determine size of file '" // path // "'"
       return
    end if
    if (nbytes > int(huge(0), int64)) then
       close(unit)
       errmsg = "file '" // path // "' is too large"
       return
    end if
    allocate(character(len=int(nbytes)) :: text)
    if (nbytes > 0_int64) then
       read(unit, iostat=ios) text
       if (ios /= 0) then
          close(unit)
          errmsg = "could not read file '" // path // "'"
          return
       end if
    end if
    close(unit)
    ok = .true.
  end subroutine read_text_file

  subroutine parse_export_json(text, requested_metric, doc, ok, errmsg, &
                               require_parameters)
    character(len=*), intent(in) :: text
    character(len=*), intent(in) :: requested_metric
    type(plot_document_t), intent(out) :: doc
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(out) :: errmsg
    logical, intent(in), optional :: require_parameters
    type(json_parser_t) :: parser
    type(json_tree_t) :: tree
    integer :: root, idx, metadata_idx, results_idx, version_idx
    integer :: result_idx, command_idx, name_idx, measurements_idx, metric_idx
    integer :: value_idx, child, measurement_idx, mcount, rcount
    integer :: parameters_idx, parameter_idx, parameter_count
    integer :: parameter_value_idx
    character(len=:), allocatable :: version_key, metric_name, parameter_name
    real(real64) :: parameter_number
    logical :: version_found, require_params, parameter_ok

    ok = .false.
    errmsg = ''
    require_params = .false.
    if (present(require_parameters)) require_params = require_parameters
    call parse_json_text(text, parser)
    if (parser%failed) then
       errmsg = parser%err
       return
    end if

    tree = parser%tree
    root = 1
    if (tree%nodes(root)%kind /= kind_object) then
       errmsg = 'top-level JSON value must be an object'
       return
    end if

    idx = object_member(tree, root, 'schema_version')
    if (idx == 0) then
       errmsg = "missing required field 'schema_version'"
       return
    end if
    if (tree%nodes(idx)%kind /= kind_number) then
       errmsg = "field 'schema_version' must be a number"
       return
    end if
    if (transfer(tree%nodes(idx)%nval, 0_int64) /= &
        transfer(2.0_real64, 0_int64)) then
       errmsg = 'unsupported schema_version (expected 2)'
       return
    end if
    doc%schema_version = 2

    metadata_idx = object_member(tree, root, 'metadata')
    if (metadata_idx == 0) then
       errmsg = "missing required field 'metadata'"
       return
    end if
    if (tree%nodes(metadata_idx)%kind /= kind_object) then
       errmsg = "field 'metadata' must be an object"
       return
    end if
    version_idx = object_member(tree, metadata_idx, 'hyperfine_version')
    version_key = 'hyperfine_version'
    if (version_idx == 0) then
       version_idx = object_member(tree, metadata_idx, 'hyperfart_version')
       version_key = 'hyperfart_version'
    end if
    version_found = version_idx /= 0
    if (.not. version_found) then
       errmsg = "missing required metadata field 'hyperfine_version' or 'hyperfart_version'"
       return
    end if
    if (tree%nodes(version_idx)%kind /= kind_string) then
       errmsg = "metadata field '" // version_key // "' must be a string"
       return
    end if
    if (len(tree%nodes(version_idx)%sval) == 0) then
       errmsg = "metadata field '" // version_key // "' must not be empty"
       return
    end if
    doc%version_key = version_key
    doc%version_value = tree%nodes(version_idx)%sval

    idx = object_member(tree, root, 'primary_metric')
    if (idx == 0) then
       errmsg = "missing required field 'primary_metric'"
       return
    end if
    if (tree%nodes(idx)%kind /= kind_string) then
       errmsg = "field 'primary_metric' must be a string"
       return
    end if
    if (len(tree%nodes(idx)%sval) == 0) then
       errmsg = "field 'primary_metric' must not be empty"
       return
    end if
    doc%primary_metric = tree%nodes(idx)%sval

    if (len(requested_metric) > 0) then
       metric_name = requested_metric
    else
       metric_name = doc%primary_metric
    end if
    doc%metric = metric_name

    results_idx = object_member(tree, root, 'results')
    if (results_idx == 0) then
       errmsg = "missing required field 'results'"
       return
    end if
    if (tree%nodes(results_idx)%kind /= kind_array) then
       errmsg = "field 'results' must be an array"
       return
    end if
    rcount = count_children(tree, results_idx)
    if (rcount == 0) then
       errmsg = "field 'results' must contain at least one result"
       return
    end if

    allocate(doc%results(rcount))
    do idx = 1, rcount
       doc%results(idx)%parameter_name = ''
    end do
    child = tree%nodes(results_idx)%first_child
    result_idx = 0
    do while (child /= 0)
       result_idx = result_idx + 1
       if (tree%nodes(child)%kind /= kind_object) then
          errmsg = 'result ' // int_to_text(result_idx) // ' must be an object'
          return
       end if
       command_idx = object_member(tree, child, 'command')
       if (command_idx == 0) then
          errmsg = "result " // int_to_text(result_idx) // &
                   " missing required field 'command'"
          return
       end if
       if (tree%nodes(command_idx)%kind /= kind_string) then
          errmsg = 'result ' // int_to_text(result_idx) // &
                   " field 'command' must be a string"
          return
       end if
       doc%results(result_idx)%command = tree%nodes(command_idx)%sval

       name_idx = object_member(tree, child, 'name')
       if (name_idx /= 0) then
          if (tree%nodes(name_idx)%kind /= kind_string) then
             errmsg = 'result ' // int_to_text(result_idx) // &
                      " field 'name' must be a string"
             return
          end if
          doc%results(result_idx)%has_name = .true.
          doc%results(result_idx)%name = tree%nodes(name_idx)%sval
       end if

       measurements_idx = object_member(tree, child, 'measurements')
       if (measurements_idx == 0) then
          errmsg = "result " // int_to_text(result_idx) // &
                   " missing required field 'measurements'"
          return
       end if
       if (tree%nodes(measurements_idx)%kind /= kind_array) then
          errmsg = 'result ' // int_to_text(result_idx) // &
                   " field 'measurements' must be an array"
          return
       end if
       mcount = count_children(tree, measurements_idx)
       if (mcount == 0) then
          errmsg = 'result ' // int_to_text(result_idx) // ' has no measurements'
          return
       end if
       allocate(doc%results(result_idx)%values(mcount))
       measurement_idx = 0
       do measurement_idx = 1, mcount
          if (measurement_idx == 1) then
             value_idx = tree%nodes(measurements_idx)%first_child
          else
             value_idx = tree%nodes(value_idx)%next_sibling
          end if
          if (value_idx == 0 .or. tree%nodes(value_idx)%kind /= kind_object) then
             errmsg = 'result ' // int_to_text(result_idx) // ' measurement ' // &
                      int_to_text(measurement_idx) // ' must be an object'
             return
          end if
          metric_idx = object_member(tree, value_idx, metric_name)
          if (metric_idx == 0) then
             errmsg = "result " // int_to_text(result_idx) // ' measurement ' // &
                      int_to_text(measurement_idx) // &
                      " missing metric '" // metric_name // "'"
             return
          end if
          if (tree%nodes(metric_idx)%kind /= kind_object) then
             errmsg = "metric '" // metric_name // "' in result " // &
                      int_to_text(result_idx) // ' measurement ' // &
                      int_to_text(measurement_idx) // ' must be an object'
             return
          end if
          idx = object_member(tree, metric_idx, 'value')
          if (idx == 0) then
             errmsg = "metric '" // metric_name // "' in result " // &
                      int_to_text(result_idx) // ' measurement ' // &
                      int_to_text(measurement_idx) // " missing field 'value'"
             return
          end if
          if (tree%nodes(idx)%kind /= kind_number) then
             errmsg = "metric '" // metric_name // "' in result " // &
                      int_to_text(result_idx) // ' measurement ' // &
                      int_to_text(measurement_idx) // ' has a non-numeric value'
             return
          end if
          doc%results(result_idx)%values(measurement_idx) = tree%nodes(idx)%nval
       end do

       if (require_params) then
          parameters_idx = object_member(tree, child, 'parameters')
          if (parameters_idx == 0) then
             errmsg = 'result ' // int_to_text(result_idx) // &
                      " missing required field 'parameters'"
             return
          end if
          if (tree%nodes(parameters_idx)%kind /= kind_object) then
             errmsg = 'result ' // int_to_text(result_idx) // &
                      " field 'parameters' must be an object"
             return
          end if
          parameter_count = count_children(tree, parameters_idx)
          if (parameter_count /= 1) then
             errmsg = 'result ' // int_to_text(result_idx) // &
                      " field 'parameters' must contain exactly one parameter"
             return
          end if
          parameter_idx = tree%nodes(parameters_idx)%first_child
          parameter_name = tree%nodes(parameter_idx)%key
          if (tree%nodes(parameter_idx)%kind /= kind_object) then
             errmsg = 'result ' // int_to_text(result_idx) // &
                      " parameter '" // parameter_name // "' must be an object"
             return
          end if
          parameter_value_idx = object_member(tree, parameter_idx, 'value')
          if (parameter_value_idx == 0) then
             errmsg = 'result ' // int_to_text(result_idx) // &
                      " parameter '" // parameter_name // &
                      "' missing field 'value'"
             return
          end if
          parameter_ok = .false.
          select case (tree%nodes(parameter_value_idx)%kind)
          case (kind_number)
             parameter_number = tree%nodes(parameter_value_idx)%nval
             parameter_ok = ieee_is_finite(parameter_number)
          case (kind_string)
             call parse_parameter_string( &
                  tree%nodes(parameter_value_idx)%sval, parameter_number, &
                  parameter_ok)
          case default
             errmsg = 'result ' // int_to_text(result_idx) // &
                      " parameter '" // parameter_name // &
                      "' value must be a number or numeric string"
             return
          end select
          if (.not. parameter_ok) then
             errmsg = 'result ' // int_to_text(result_idx) // &
                      " parameter '" // parameter_name // &
                      "' value is not a finite decimal number"
             return
          end if
          doc%results(result_idx)%has_parameter = .true.
          doc%results(result_idx)%parameter_name = parameter_name
          doc%results(result_idx)%parameter_value = parameter_number
          doc%results(result_idx)%parameter_valid = .true.
       end if

       child = tree%nodes(child)%next_sibling
    end do

    ok = .true.
  end subroutine parse_export_json

  pure function result_display_name(result) result(text)
    type(plot_result_t), intent(in) :: result
    character(len=:), allocatable :: text

    if (result%has_name) then
       text = result%name
    else
       text = result%command
    end if
  end function result_display_name

  subroutine parse_parameter_string(token, value, ok)
    character(len=*), intent(in) :: token
    real(real64), intent(out) :: value
    logical, intent(out) :: ok
    integer :: pos, n, digits, ios
    character(len=1) :: ch

    ok = .false.
    value = 0.0_real64
    n = len(token)
    if (n == 0) return
    pos = 1
    if (token(pos:pos) == '+' .or. token(pos:pos) == '-') then
       pos = pos + 1
       if (pos > n) return
    end if
    digits = 0
    do while (pos <= n)
       ch = token(pos:pos)
       if (ch < '0' .or. ch > '9') exit
       digits = digits + 1
       pos = pos + 1
    end do
    if (digits == 0) return
    if (pos <= n) then
       if (token(pos:pos) == '.') then
          pos = pos + 1
          digits = 0
          do while (pos <= n)
             ch = token(pos:pos)
             if (ch < '0' .or. ch > '9') exit
             digits = digits + 1
             pos = pos + 1
          end do
          if (digits == 0) return
       end if
    end if
    if (pos <= n) then
       if (token(pos:pos) == 'e' .or. token(pos:pos) == 'E') then
          pos = pos + 1
          if (pos <= n) then
             if (token(pos:pos) == '+' .or. token(pos:pos) == '-') then
                pos = pos + 1
             end if
          end if
          digits = 0
          do while (pos <= n)
             ch = token(pos:pos)
             if (ch < '0' .or. ch > '9') exit
             digits = digits + 1
             pos = pos + 1
          end do
          if (digits == 0) return
       end if
    end if
    if (pos <= n) return
    read(token, *, iostat=ios) value
    if (ios /= 0) return
    if (.not. ieee_is_finite(value)) then
       call ieee_set_flag(ieee_overflow, .false.)
       return
    end if
    ok = .true.
  end subroutine parse_parameter_string

  subroutine parse_json_text(text, parser)
    character(len=*), intent(in) :: text
    type(json_parser_t), intent(out) :: parser
    integer :: root

    parser%text = text
    parser%len = len(text)
    parser%pos = 1
    parser%failed = .false.
    parser%err = ''
    call skip_ws(parser)
    if (parser%failed .or. parser%pos > parser%len) then
       if (.not. parser%failed) call fail_at(parser, 'unexpected end of input')
       return
    end if
    call parse_value(parser, 1, root)
    if (parser%failed) return
    call skip_ws(parser)
    if (parser%pos <= parser%len) then
       call fail_at(parser, 'trailing data after JSON value')
    end if
  end subroutine parse_json_text

  recursive subroutine parse_value(parser, depth, idx)
    type(json_parser_t), intent(inout) :: parser
    integer, intent(in) :: depth
    integer, intent(out) :: idx
    character(len=1) :: ch
    character(len=:), allocatable :: str
    real(real64) :: number
    logical :: ok

    idx = 0
    if (parser%failed) return
    call skip_ws(parser)
    if (parser%pos > parser%len) then
       call fail_at(parser, 'unexpected end of input')
       return
    end if
    ch = parser%text(parser%pos:parser%pos)
    select case (ch)
    case ('{')
       if (depth > json_max_depth) then
          call fail_at(parser, 'maximum nesting depth exceeded')
          return
       end if
       call parse_object(parser, depth, idx)
    case ('[')
       if (depth > json_max_depth) then
          call fail_at(parser, 'maximum nesting depth exceeded')
          return
       end if
       call parse_array(parser, depth, idx)
    case ('"')
       call parse_string(parser, str, ok)
       if (.not. ok) return
       idx = tree_add(parser%tree, kind_string)
       parser%tree%nodes(idx)%sval = str
    case ('t')
       call parse_literal(parser, 'true', ok)
       if (.not. ok) return
       idx = tree_add(parser%tree, kind_bool)
       parser%tree%nodes(idx)%bval = .true.
    case ('f')
       call parse_literal(parser, 'false', ok)
       if (.not. ok) return
       idx = tree_add(parser%tree, kind_bool)
       parser%tree%nodes(idx)%bval = .false.
    case ('n')
       call parse_literal(parser, 'null', ok)
       if (.not. ok) return
       idx = tree_add(parser%tree, kind_null)
    case ('-', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9')
       call parse_number(parser, number, ok)
       if (.not. ok) return
       idx = tree_add(parser%tree, kind_number)
       parser%tree%nodes(idx)%nval = number
    case default
       call fail_at(parser, 'unexpected character')
    end select
  end subroutine parse_value

  recursive subroutine parse_object(parser, depth, idx)
    type(json_parser_t), intent(inout) :: parser
    integer, intent(in) :: depth
    integer, intent(out) :: idx
    character(len=:), allocatable :: key
    integer :: child, last_child
    logical :: ok
    character(len=1) :: ch

    idx = tree_add(parser%tree, kind_object)
    parser%pos = parser%pos + 1
    call skip_ws(parser)
    if (parser%pos > parser%len) then
       call fail_at(parser, 'unexpected end of input in object')
       return
    end if
    ch = parser%text(parser%pos:parser%pos)
    if (ch == '}') then
       parser%pos = parser%pos + 1
       return
    end if
    last_child = 0
    do
       call skip_ws(parser)
       if (parser%pos > parser%len .or. &
           parser%text(parser%pos:parser%pos) /= '"') then
          call fail_at(parser, 'expected string member name in object')
          return
       end if
       call parse_string(parser, key, ok)
       if (.not. ok) return
       call skip_ws(parser)
       if (parser%pos > parser%len .or. &
           parser%text(parser%pos:parser%pos) /= ':') then
          call fail_at(parser, "expected ':' after object member name")
          return
       end if
       parser%pos = parser%pos + 1
       call parse_value(parser, depth + 1, child)
       if (parser%failed) return
       parser%tree%nodes(child)%key = key
       if (last_child == 0) then
          parser%tree%nodes(idx)%first_child = child
       else
          parser%tree%nodes(last_child)%next_sibling = child
       end if
       last_child = child
       call skip_ws(parser)
       if (parser%pos > parser%len) then
          call fail_at(parser, 'unexpected end of input in object')
          return
       end if
       ch = parser%text(parser%pos:parser%pos)
       if (ch == ',') then
          parser%pos = parser%pos + 1
          cycle
       end if
       if (ch == '}') then
          parser%pos = parser%pos + 1
          exit
       end if
       call fail_at(parser, "expected ',' or '}' in object")
       return
    end do
  end subroutine parse_object

  recursive subroutine parse_array(parser, depth, idx)
    type(json_parser_t), intent(inout) :: parser
    integer, intent(in) :: depth
    integer, intent(out) :: idx
    integer :: child, last_child
    character(len=1) :: ch

    idx = tree_add(parser%tree, kind_array)
    parser%pos = parser%pos + 1
    call skip_ws(parser)
    if (parser%pos > parser%len) then
       call fail_at(parser, 'unexpected end of input in array')
       return
    end if
    ch = parser%text(parser%pos:parser%pos)
    if (ch == ']') then
       parser%pos = parser%pos + 1
       return
    end if
    last_child = 0
    do
       call parse_value(parser, depth + 1, child)
       if (parser%failed) return
       if (last_child == 0) then
          parser%tree%nodes(idx)%first_child = child
       else
          parser%tree%nodes(last_child)%next_sibling = child
       end if
       last_child = child
       call skip_ws(parser)
       if (parser%pos > parser%len) then
          call fail_at(parser, 'unexpected end of input in array')
          return
       end if
       ch = parser%text(parser%pos:parser%pos)
       if (ch == ',') then
          parser%pos = parser%pos + 1
          call skip_ws(parser)
          if (parser%pos > parser%len .or. &
              parser%text(parser%pos:parser%pos) == ']') then
             call fail_at(parser, 'trailing comma in array')
             return
          end if
          cycle
       end if
       if (ch == ']') then
          parser%pos = parser%pos + 1
          exit
       end if
       call fail_at(parser, "expected ',' or ']' in array")
       return
    end do
  end subroutine parse_array

  subroutine parse_string(parser, out, ok)
    type(json_parser_t), intent(inout) :: parser
    character(len=:), allocatable, intent(out) :: out
    logical, intent(out) :: ok
    character(len=:), allocatable :: buf
    character(len=1) :: ch, esc
    integer :: outpos, code_unit, code_point, low_unit
    integer :: byte_count, b1, b2, b3, b4

    ok = .false.
    out = ''
    parser%pos = parser%pos + 1
    allocate(character(len=max(1, parser%len - parser%pos + 1)) :: buf)
    outpos = 0
    do
       if (parser%pos > parser%len) then
          call fail_at(parser, 'unterminated string')
          return
       end if
       ch = parser%text(parser%pos:parser%pos)
       parser%pos = parser%pos + 1
       if (ch == '"') exit
       if (ichar(ch) < 32) then
          call fail_at(parser, 'unescaped control character in string')
          return
       end if
       if (ch == '\') then
          if (parser%pos > parser%len) then
             call fail_at(parser, 'unterminated escape sequence')
             return
          end if
          esc = parser%text(parser%pos:parser%pos)
          parser%pos = parser%pos + 1
          select case (esc)
          case ('"')
             outpos = outpos + 1
             buf(outpos:outpos) = '"'
          case ('\')
             outpos = outpos + 1
             buf(outpos:outpos) = '\'
          case ('/')
             outpos = outpos + 1
             buf(outpos:outpos) = '/'
          case ('b')
             outpos = outpos + 1
             buf(outpos:outpos) = achar(8)
          case ('f')
             outpos = outpos + 1
             buf(outpos:outpos) = achar(12)
          case ('n')
             outpos = outpos + 1
             buf(outpos:outpos) = achar(10)
          case ('r')
             outpos = outpos + 1
             buf(outpos:outpos) = achar(13)
          case ('t')
             outpos = outpos + 1
             buf(outpos:outpos) = achar(9)
          case ('u')
             call parse_hex4(parser, code_unit, ok)
             if (.not. ok) return
             if (code_unit >= 55296 .and. code_unit <= 56319) then
                if (parser%pos + 1 > parser%len) then
                   call fail_at(parser, 'incomplete surrogate pair in string')
                   return
                end if
                if (parser%text(parser%pos:parser%pos) /= '\' .or. &
                    parser%text(parser%pos + 1:parser%pos + 1) /= 'u') then
                   call fail_at(parser, 'unpaired high surrogate in string')
                   return
                end if
                parser%pos = parser%pos + 2
                call parse_hex4(parser, low_unit, ok)
                if (.not. ok) return
                if (low_unit < 56320 .or. low_unit > 57343) then
                   call fail_at(parser, 'invalid low surrogate in string')
                   return
                end if
                code_point = 65536 + (code_unit - 55296) * 1024 + &
                             (low_unit - 56320)
             else if (code_unit >= 56320 .and. code_unit <= 57343) then
                call fail_at(parser, 'unpaired low surrogate in string')
                return
             else
                code_point = code_unit
             end if
             if (code_point <= 127) then
                byte_count = 1
                b1 = code_point
                b2 = 0
                b3 = 0
                b4 = 0
             else if (code_point <= 2047) then
                byte_count = 2
                b1 = 192 + code_point / 64
                b2 = 128 + mod(code_point, 64)
                b3 = 0
                b4 = 0
             else if (code_point <= 65535) then
                byte_count = 3
                b1 = 224 + code_point / 4096
                b2 = 128 + mod(code_point / 64, 64)
                b3 = 128 + mod(code_point, 64)
                b4 = 0
             else
                byte_count = 4
                b1 = 240 + code_point / 262144
                b2 = 128 + mod(code_point / 4096, 64)
                b3 = 128 + mod(code_point / 64, 64)
                b4 = 128 + mod(code_point, 64)
             end if
             if (outpos + byte_count > len(buf)) then
                call fail_at(parser, 'decoded string exceeds buffer')
                return
             end if
             buf(outpos + 1:outpos + 1) = char(b1)
             if (byte_count >= 2) buf(outpos + 2:outpos + 2) = char(b2)
             if (byte_count >= 3) buf(outpos + 3:outpos + 3) = char(b3)
             if (byte_count >= 4) buf(outpos + 4:outpos + 4) = char(b4)
             outpos = outpos + byte_count
          case default
             call fail_at(parser, 'invalid escape sequence in string')
             return
          end select
       else
          outpos = outpos + 1
          if (outpos > len(buf)) then
             call fail_at(parser, 'decoded string exceeds buffer')
             return
          end if
          buf(outpos:outpos) = ch
       end if
    end do
    out = buf(1:outpos)
    ok = .true.
  end subroutine parse_string

  subroutine parse_hex4(parser, value, ok)
    type(json_parser_t), intent(inout) :: parser
    integer, intent(out) :: value
    logical, intent(out) :: ok
    integer :: i, digit

    ok = .false.
    value = 0
    if (parser%pos + 3 > parser%len) then
       call fail_at(parser, 'incomplete unicode escape in string')
       return
    end if
    do i = 0, 3
       digit = hex_digit(parser%text(parser%pos + i:parser%pos + i))
       if (digit < 0) then
          call fail_at(parser, 'invalid unicode escape in string')
          return
       end if
       value = value * 16 + digit
    end do
    parser%pos = parser%pos + 4
    ok = .true.
  end subroutine parse_hex4

  pure function hex_digit(ch) result(value)
    character(len=1), intent(in) :: ch
    integer :: value
    select case (ch)
    case ('0':'9')
       value = ichar(ch) - ichar('0')
    case ('a':'f')
       value = 10 + ichar(ch) - ichar('a')
    case ('A':'F')
       value = 10 + ichar(ch) - ichar('A')
    case default
       value = -1
    end select
  end function hex_digit

  subroutine parse_number(parser, value, ok)
    type(json_parser_t), intent(inout) :: parser
    real(real64), intent(out) :: value
    logical, intent(out) :: ok
    character(len=:), allocatable :: token
    integer :: start, ios
    character(len=1) :: ch

    ok = .false.
    value = 0.0_real64
    start = parser%pos
    if (parser%text(parser%pos:parser%pos) == '-') then
       parser%pos = parser%pos + 1
       if (parser%pos > parser%len) then
          call fail_at(parser, 'invalid number')
          return
       end if
    end if
    ch = parser%text(parser%pos:parser%pos)
    if (ch == '0') then
       parser%pos = parser%pos + 1
       if (parser%pos <= parser%len) then
          ch = parser%text(parser%pos:parser%pos)
          if (ch >= '0' .and. ch <= '9') then
             call fail_at(parser, 'invalid number with leading zero')
             return
          end if
       end if
    else if (ch >= '1' .and. ch <= '9') then
       parser%pos = parser%pos + 1
       do while (parser%pos <= parser%len)
          ch = parser%text(parser%pos:parser%pos)
          if (ch < '0' .or. ch > '9') exit
          parser%pos = parser%pos + 1
       end do
    else
       call fail_at(parser, 'invalid number')
       return
    end if
    if (parser%pos <= parser%len) then
       ch = parser%text(parser%pos:parser%pos)
       if (ch == '.') then
          parser%pos = parser%pos + 1
          if (parser%pos > parser%len) then
             call fail_at(parser, 'invalid number fraction')
             return
          end if
          ch = parser%text(parser%pos:parser%pos)
          if (ch < '0' .or. ch > '9') then
             call fail_at(parser, 'invalid number fraction')
             return
          end if
          do while (parser%pos <= parser%len)
             ch = parser%text(parser%pos:parser%pos)
             if (ch < '0' .or. ch > '9') exit
             parser%pos = parser%pos + 1
          end do
       end if
    end if
    if (parser%pos <= parser%len) then
       ch = parser%text(parser%pos:parser%pos)
       if (ch == 'e' .or. ch == 'E') then
          parser%pos = parser%pos + 1
          if (parser%pos <= parser%len) then
             ch = parser%text(parser%pos:parser%pos)
             if (ch == '+' .or. ch == '-') parser%pos = parser%pos + 1
          end if
          if (parser%pos > parser%len) then
             call fail_at(parser, 'invalid number exponent')
             return
          end if
          ch = parser%text(parser%pos:parser%pos)
          if (ch < '0' .or. ch > '9') then
             call fail_at(parser, 'invalid number exponent')
             return
          end if
          do while (parser%pos <= parser%len)
             ch = parser%text(parser%pos:parser%pos)
             if (ch < '0' .or. ch > '9') exit
             parser%pos = parser%pos + 1
          end do
       end if
    end if
    token = parser%text(start:parser%pos - 1)
    read(token, *, iostat=ios) value
    if (ios /= 0) then
       call fail_at(parser, 'invalid number')
       return
    end if
    if (.not. ieee_is_finite(value)) then
       call ieee_set_flag(ieee_overflow, .false.)
       call fail_at(parser, 'non-finite number')
       return
    end if
    ok = .true.
  end subroutine parse_number

  subroutine parse_literal(parser, word, ok)
    type(json_parser_t), intent(inout) :: parser
    character(len=*), intent(in) :: word
    logical, intent(out) :: ok
    integer :: n

    ok = .false.
    n = len(word)
    if (parser%pos + n - 1 > parser%len) then
       call fail_at(parser, 'invalid literal')
       return
    end if
    if (parser%text(parser%pos:parser%pos + n - 1) /= word) then
       call fail_at(parser, 'invalid literal')
       return
    end if
    parser%pos = parser%pos + n
    ok = .true.
  end subroutine parse_literal

  subroutine skip_ws(parser)
    type(json_parser_t), intent(inout) :: parser
    character(len=1) :: ch

    do while (parser%pos <= parser%len)
       ch = parser%text(parser%pos:parser%pos)
       if (ch /= ' ' .and. ch /= achar(9) .and. ch /= achar(10) .and. &
           ch /= achar(13)) exit
       parser%pos = parser%pos + 1
    end do
  end subroutine skip_ws

  subroutine fail_at(parser, message)
    type(json_parser_t), intent(inout) :: parser
    character(len=*), intent(in) :: message

    if (parser%failed) return
    parser%failed = .true.
    parser%err = 'JSON syntax error at byte ' // int_to_text(parser%pos) // &
                 ': ' // message
  end subroutine fail_at

  function tree_add(tree, node_kind) result(idx)
    type(json_tree_t), intent(inout) :: tree
    integer, intent(in) :: node_kind
    integer :: idx
    type(json_node_t), allocatable :: grown(:)
    integer :: i, new_capacity

    if (tree%count + 1 > tree%capacity) then
       if (tree%capacity == 0) then
          new_capacity = 64
       else
          new_capacity = tree%capacity * 2
       end if
       allocate(grown(new_capacity))
       do i = 1, tree%count
          grown(i) = tree%nodes(i)
       end do
       call move_alloc(grown, tree%nodes)
       tree%capacity = new_capacity
    end if
    tree%count = tree%count + 1
    idx = tree%count
    tree%nodes(idx)%kind = node_kind
    tree%nodes(idx)%first_child = 0
    tree%nodes(idx)%next_sibling = 0
    tree%nodes(idx)%nval = 0.0_real64
    tree%nodes(idx)%bval = .false.
  end function tree_add

  pure function count_children(tree, idx) result(count)
    type(json_tree_t), intent(in) :: tree
    integer, intent(in) :: idx
    integer :: count, child

    count = 0
    child = tree%nodes(idx)%first_child
    do while (child /= 0)
       count = count + 1
       child = tree%nodes(child)%next_sibling
    end do
  end function count_children

  pure function object_member(tree, idx, key) result(found)
    type(json_tree_t), intent(in) :: tree
    integer, intent(in) :: idx
    character(len=*), intent(in) :: key
    integer :: found, child

    found = 0
    child = tree%nodes(idx)%first_child
    do while (child /= 0)
       if (allocated(tree%nodes(child)%key)) then
          if (tree%nodes(child)%key == key) then
             found = child
             return
          end if
       end if
       child = tree%nodes(child)%next_sibling
    end do
  end function object_member

  pure function int_to_text(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int_to_text

end module plot_json_mod
