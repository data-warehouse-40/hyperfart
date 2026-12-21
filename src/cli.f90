module cli_mod
  use, intrinsic :: iso_fortran_env, only: int64, real64
  use tokenizer_mod, only: string_t, tokenize
  use parameters_mod, only: parameter_value_t, split_parameter_list, &
       substitute_parameters, parameter_unused_suffix, duplicate_parameter_names, &
       generate_integer_range, generate_decimal_range
  use environment_mod, only: env_assignment_t, parse_environment_assignments, &
       substitute_environment_values, shell_quote
  use metrics_mod, only: metric_wall_clock, metric_memory_peak_resident, &
       metric_selection_t, parse_metrics_selection, platform_linux, &
       metric_ensure_available
  use posix_mod, only: path_exists
  implicit none
  private
  public :: command_t, cli_options_t, parse_cli, parse_integer, parse_float_value, &
            usage_text, clamp_adjusted_time, failure_mode_raise, &
            failure_mode_all_nonzero, failure_mode_codes, input_null, input_file, &
            output_null, output_pipe, output_inherit, output_file, &
            output_style_basic, output_style_full, output_style_nocolor, &
            output_style_color, output_style_none, style_possible_values, &
            resolve_output_style, warning_colors_enabled

  integer, parameter :: input_null = 0, input_file = 1
  integer, parameter :: output_null = 0, output_pipe = 1, output_inherit = 2, &
                        output_file = 3
  integer, parameter :: output_style_basic = 1, output_style_full = 2, &
                        output_style_nocolor = 3, output_style_color = 4, &
                        output_style_none = 5

  integer, parameter :: failure_mode_raise = 0
  integer, parameter :: failure_mode_all_nonzero = 1
  integer, parameter :: failure_mode_codes = 2

  type :: output_policy_t
    integer :: kind = output_null
    character(len=:), allocatable :: path
  end type output_policy_t

  type :: command_t
    character(len=:), allocatable :: text
    character(len=:), allocatable :: template
    character(len=:), allocatable :: name
    character(len=:), allocatable :: base_name
    character(len=:), allocatable :: display_text
    integer :: output_policy = output_null
    character(len=:), allocatable :: output_path
    type(parameter_value_t), allocatable :: parameters(:)
    logical :: has_prepare = .false.
    character(len=:), allocatable :: prepare_text
    logical :: has_setup = .false.
    character(len=:), allocatable :: setup_text
    logical :: has_conclude = .false.
    character(len=:), allocatable :: conclude_text
    logical :: has_cleanup = .false.
    character(len=:), allocatable :: cleanup_text
    type(string_t), allocatable :: argv(:)
    type(env_assignment_t), allocatable :: env(:)
    logical :: token_failed = .false.
    character(len=:), allocatable :: token_error
    logical :: empty_command = .false.
  end type command_t

  type :: cli_options_t
    integer(int64) :: runs = 10
    logical :: runs_explicit = .false.
    integer(int64) :: min_runs = 10
    integer(int64) :: max_runs = 0
    logical :: max_runs_set = .false.
    real(real64) :: min_benchmarking_time = 3.0_real64
    logical :: debug_mode = .false.
    logical :: mock_shell_set = .false.
    character(len=:), allocatable :: mock_shell
    integer :: warmup = 0
    logical :: show_help = .false.
    logical :: show_version = .false.
    character(len=:), allocatable :: export_asciidoc
    character(len=:), allocatable :: export_json
    character(len=:), allocatable :: export_csv
    character(len=:), allocatable :: export_markdown
    character(len=:), allocatable :: export_orgmode
    logical :: shell_mode = .false.
    logical :: shell_explicit = .false.
    type(string_t), allocatable :: shell_argv(:)
    type(string_t), allocatable :: prepares(:)
    character(len=:), allocatable :: setup_value
    type(string_t), allocatable :: concludes(:)
    character(len=:), allocatable :: cleanup_value
    type(string_t), allocatable :: env_values(:)
    integer :: failure_mode = failure_mode_raise
    integer, allocatable :: failure_codes(:)
    type(metric_selection_t), allocatable :: metric_selection(:)
    type(string_t), allocatable :: command_names(:)
    logical :: show_output = .false.
    logical :: style_given = .false.
    character(len=:), allocatable :: style
    logical :: diagnostic_color_ready = .false.
    logical :: skip_unavailable_metrics = .false.
    integer :: input_policy = input_null
    character(len=:), allocatable :: input_path
    type(command_t), allocatable :: commands(:)
  end type cli_options_t

  type :: list_definition_t
    character(len=:), allocatable :: name
    character(len=:), allocatable :: values_text
  end type list_definition_t

  type :: parameter_list_t
    character(len=:), allocatable :: name
    type(string_t), allocatable :: values(:)
  end type parameter_list_t

contains

  pure function clamp_adjusted_time(raw_elapsed, shell_startup) result(adjusted)
    real(real64), intent(in) :: raw_elapsed, shell_startup
    real(real64) :: adjusted

    adjusted = raw_elapsed - shell_startup
    if (adjusted < 0.0_real64) adjusted = 0.0_real64
  end function clamp_adjusted_time

  pure function style_possible_values() result(text)
    character(len=:), allocatable :: text
    text = '  [possible values: auto, basic, full, nocolor, color, none]'
  end function style_possible_values

  pure function resolve_output_style(style_raw, style_given, stdout_is_tty, &
       any_inherit_output, term_present, term_value, no_color_present, &
       no_color_value) result(style)
    character(len=*), intent(in) :: style_raw, term_value, no_color_value
    logical, intent(in) :: style_given, stdout_is_tty, any_inherit_output
    logical, intent(in) :: term_present, no_color_present
    integer :: style
    logical :: automatic

    automatic = .false.
    style = output_style_basic
    if (style_given) then
       select case (style_raw)
       case ('basic')
          style = output_style_basic
       case ('full')
          style = output_style_full
       case ('nocolor')
          style = output_style_nocolor
       case ('color')
          style = output_style_color
       case ('none')
          style = output_style_none
       case default
          automatic = .true.
       end select
    else
       automatic = .true.
    end if
    if (.not. automatic) return
    if (.not. stdout_is_tty .or. any_inherit_output) then
       style = output_style_basic
    else if ((.not. term_present) .or. term_value == 'unknown' .or. &
             term_value == 'dumb' .or. &
             (no_color_present .and. len(no_color_value) > 0)) then
       style = output_style_nocolor
    else
       style = output_style_full
    end if
  end function resolve_output_style

  pure function warning_colors_enabled(style, stdout_is_tty, clicolor_present, &
       clicolor_value, clicolor_force_present, clicolor_force_value, &
       no_color_present) result(enabled)
    integer, intent(in) :: style
    logical, intent(in) :: stdout_is_tty
    logical, intent(in) :: clicolor_present, clicolor_force_present, no_color_present
    character(len=*), intent(in) :: clicolor_value, clicolor_force_value
    logical :: enabled, clicolor, forced_true, forced_false

    select case (style)
    case (output_style_full, output_style_color)
       enabled = .true.
       return
    case (output_style_basic, output_style_nocolor)
       enabled = .false.
       return
    end select

    clicolor = .true.
    if (clicolor_present) then
       if (clicolor_value == '0') clicolor = .false.
    end if
    clicolor = clicolor .and. stdout_is_tty
    forced_true = .false.
    forced_false = .false.
    if (clicolor_force_present) then
       if (clicolor_force_value /= '0') forced_true = .true.
    end if
    if (.not. forced_true .and. no_color_present) forced_false = .true.
    if (forced_true) then
       enabled = .true.
    else if (forced_false) then
       enabled = .false.
    else
       enabled = clicolor
    end if
  end function warning_colors_enabled

  pure function valid_style_value(value) result(valid)
    character(len=*), intent(in) :: value
    logical :: valid
    valid = value == 'auto' .or. value == 'basic' .or. value == 'full' .or. &
            value == 'nocolor' .or. value == 'color' .or. value == 'none'
  end function valid_style_value

  pure function starts_with(text, prefix) result(res)
    character(len=*), intent(in) :: text, prefix
    logical :: res

    if (len(text) < len(prefix)) then
       res = .false.
    else
       res = text(1:len(prefix)) == prefix
    end if
  end function starts_with

  pure function is_blank(text) result(blank)
    character(len=*), intent(in) :: text
    logical :: blank
    character(len=1) :: c
    integer :: i

    blank = .true.
    do i = 1, len(text)
       c = text(i:i)
       if (.not. (c == ' ' .or. c == achar(9) .or. c == achar(10) .or. &
                  c == achar(11) .or. c == achar(12) .or. c == achar(13))) then
          blank = .false.
          return
       end if
    end do
  end function is_blank

  pure function ellipsis_text() result(text)
    character(len=:), allocatable :: text
    text = char(226) // char(128) // char(166)
  end function ellipsis_text

  pure function metrics_syntax() result(text)
    character(len=:), allocatable :: text
    text = '--metrics <PRESET|METRIC[:UNIT],' // ellipsis_text() // '>'
  end function metrics_syntax

  pure function usage_token_for(name) result(token)
    character(len=*), intent(in) :: name
    character(len=:), allocatable :: token

    select case (name)
    case ('--runs')
       token = '--runs <NUM>'
    case ('--warmup')
       token = '--warmup <NUM>'
    case ('--min-runs')
       token = '--min-runs <NUM>'
    case ('--max-runs')
       token = '--max-runs <NUM>'
    case ('--metrics')
       token = metrics_syntax()
    case ('--env')
       token = '--env <ASSIGNMENTS>'
    case ('--setup')
       token = '--setup <CMD>'
    case ('--prepare')
       token = '--prepare <CMD>'
    case ('--conclude')
       token = '--conclude <CMD>'
    case ('--cleanup')
       token = '--cleanup <CMD>'
    case ('--parameter-scan')
       token = '--parameter-scan <VAR> <MIN> <MAX>'
    case ('--parameter-step-size')
       token = '--parameter-step-size <DELTA>'
    case ('--parameter-list')
       token = '--parameter-list <VAR> <VALUES>'
    case ('--shell')
       token = '--shell <SHELL>'
    case ('--ignore-failure')
       token = '--ignore-failure[=<MODE>]'
    case ('--style')
       token = '--style <TYPE>'
    case ('--export-asciidoc')
       token = '--export-asciidoc <FILE>'
    case ('--export-csv')
       token = '--export-csv <FILE>'
    case ('--export-json')
       token = '--export-json <FILE>'
    case ('--export-markdown')
       token = '--export-markdown <FILE>'
    case ('--export-orgmode')
       token = '--export-orgmode <FILE>'
    case ('--show-output')
       token = '--show-output'
    case ('--output')
       token = '--output <WHERE>'
    case ('--input')
       token = '--input <WHERE>'
    case ('--command-name')
       token = '--command-name <NAME>'
    case ('--help')
       token = '--help'
    case ('--version')
       token = '--version'
    case default
       token = name
    end select
  end function usage_token_for

  subroutine parse_cli(args, opts, status, message, platform_kind_in)
    type(string_t), intent(in) :: args(:)
    type(cli_options_t), intent(out) :: opts
    integer, intent(out) :: status
    character(len=:), allocatable, intent(out) :: message
    integer, intent(in), optional :: platform_kind_in

    type(command_t), allocatable :: commands(:)
    type(command_t), allocatable :: expanded(:)
    type(string_t), allocatable :: prepare_values(:)
    type(string_t), allocatable :: conclude_values(:)
    type(string_t), allocatable :: env_value_list(:)
    type(string_t), allocatable :: range_values(:)
    type(string_t), allocatable :: names(:)
    type(string_t), allocatable :: command_name_values(:)
    type(string_t), allocatable :: output_values(:)
    type(output_policy_t), allocatable :: output_policies(:)
    type(string_t), allocatable :: duplicates(:)
    type(list_definition_t), allocatable :: list_defs(:)
    type(parameter_list_t), allocatable :: list_values(:)
    type(parameter_value_t), allocatable :: empty_params(:)
    type(parameter_value_t), allocatable :: params(:)
    type(env_assignment_t), allocatable :: parsed_env(:)
    type(env_assignment_t), allocatable :: substituted_env(:)
    integer, allocatable :: dims(:), idx(:)
    character(len=:), allocatable :: arg, value, option_name
    character(len=:), allocatable :: setup_arg, cleanup_arg
    character(len=:), allocatable :: scan_name, scan_min, scan_max, scan_step
    character(len=:), allocatable :: range_message, duplicate_text
    character(len=:), allocatable :: env_message, metrics_message
    character(len=:), allocatable :: long_name, eq_value, short_key
    character(len=:), allocatable :: shell_value_raw, shell_first_selector
    character(len=:), allocatable :: conflict_first, conflict_second
    character(len=:), allocatable :: metrics_raw, failure_raw, input_value
    character(len=:), allocatable :: metrics_trimmed, metric_availability_message
    character(len=:), allocatable :: attached_value, failure_reason
    character(len=:), allocatable :: min_time_raw, min_time_reason
    character(len=:), allocatable :: conflict_third
    type(string_t), allocatable :: usage_tokens(:)
    integer :: i, nargs, ncmd, n, eq_pos
    integer :: shell_selectors, prepare_count, list_count, env_count
    integer :: conclude_count, command_name_count
    integer :: scan_status, env_status, ios1, ios2, ios3, imin, imax, istep
    integer :: total, entry_index, cmd_index, list_index, value_index, list_j, d
    integer :: usage_count, metrics_status, output_count, policy_index
    integer :: platform_kind_value, metric_index
    integer(int64) :: run_count_value
    logical :: scan_set, step_set, advanced, failure_set, codes_ok
    logical :: setup_set, cleanup_set, metrics_set, metric_available
    logical :: runs_set, min_runs_option_set, max_runs_option_set
    logical :: min_time_set, min_time_ok
    logical :: warmup_set, show_output_set, style_set
    logical :: export_asciidoc_set, export_json_set, export_csv_set, &
               export_markdown_set, export_orgmode_set
    logical :: shell_value_set, option_terminator, conflict_pending
    logical :: saw_default_shell, saw_no_shell, shell_option_seen
    logical :: has_eq, has_attached, ok_value, skip_usage, input_set

    status = 0
    message = ''
    opts%runs = 10_int64
    opts%runs_explicit = .false.
    opts%min_runs = 10_int64
    opts%max_runs = 0_int64
    opts%max_runs_set = .false.
    opts%min_benchmarking_time = 3.0_real64
    opts%debug_mode = .false.
    opts%mock_shell_set = .false.
    opts%warmup = 0
    opts%show_help = .false.
    opts%show_version = .false.
    opts%shell_mode = .false.
    opts%shell_explicit = .false.
    opts%failure_mode = failure_mode_raise
    opts%show_output = .false.
    opts%style_given = .false.
    opts%diagnostic_color_ready = .false.
    opts%skip_unavailable_metrics = .false.
    opts%input_policy = input_null
    if (present(platform_kind_in)) then
       platform_kind_value = platform_kind_in
    else
       platform_kind_value = platform_linux
    end if
    opts%input_path = ''
    allocate(opts%metric_selection(2))
    opts%metric_selection(1)%metric = metric_wall_clock
    opts%metric_selection(1)%scale = 1.0_real64
    opts%metric_selection(2)%metric = metric_memory_peak_resident
    opts%metric_selection(2)%scale = 1.0_real64
    shell_selectors = 0
    prepare_count = 0
    list_count = 0
    env_count = 0
    conclude_count = 0
    command_name_count = 0
    output_count = 0
    usage_count = 0
    scan_set = .false.
    step_set = .false.
    failure_set = .false.
    setup_set = .false.
    cleanup_set = .false.
    metrics_set = .false.
    runs_set = .false.
    min_runs_option_set = .false.
    max_runs_option_set = .false.
    min_time_set = .false.
    min_time_raw = ''
    warmup_set = .false.
    show_output_set = .false.
    style_set = .false.
    input_set = .false.
    input_value = ''
    export_asciidoc_set = .false.
    export_json_set = .false.
    export_csv_set = .false.
    export_markdown_set = .false.
    export_orgmode_set = .false.
    shell_value_set = .false.
    option_terminator = .false.
    conflict_pending = .false.
    saw_default_shell = .false.
    saw_no_shell = .false.
    shell_option_seen = .false.
    setup_arg = ''
    cleanup_arg = ''
    scan_name = ''
    scan_min = ''
    scan_max = ''
    scan_step = ''
    shell_value_raw = ''
    shell_first_selector = ''
    conflict_first = ''
    conflict_second = ''
    conflict_third = ''
    metrics_raw = ''
    failure_raw = ''

    nargs = size(args)
    allocate(commands(max(nargs, 1)))
    allocate(prepare_values(max(nargs, 1)))
    allocate(conclude_values(max(nargs, 1)))
    allocate(env_value_list(max(nargs, 1)))
    allocate(command_name_values(max(nargs, 1)))
    allocate(output_values(max(nargs, 1)))
    allocate(list_defs(max(nargs, 1)))
    allocate(usage_tokens(max(2 * nargs + 2, 2)))
    ncmd = 0

    call scan_arguments()
    if (status /= 0) return

    if (conflict_pending) then
       call fail_conflict(conflict_first, conflict_second, conflict_third)
       return
    end if

    if (opts%show_help .or. opts%show_version) return

    call validate_options()
    if (status /= 0) return

    call expand_commands()
    if (status /= 0) return

    call apply_command_options()
    if (status /= 0) return

    call finalize_options()

  contains

    function integer_text(value) result(text)
      integer, intent(in) :: value
      character(len=:), allocatable :: text
      character(len=32) :: buffer
      write(buffer, '(I0)') value
      text = trim(buffer)
    end function integer_text

    function current_usage() result(usage)
      character(len=:), allocatable :: usage
      integer :: k

      usage = 'hyperfart'
      do k = 1, usage_count
         usage = usage // ' ' // usage_tokens(k)%s
      end do
      usage = usage // ' <command>...'
    end function current_usage

    subroutine add_usage(token)
      character(len=*), intent(in) :: token
      integer :: k

      do k = 1, usage_count
         if (usage_tokens(k)%s == token) return
      end do
      usage_count = usage_count + 1
      usage_tokens(usage_count)%s = token
    end subroutine add_usage

    subroutine fail_parse(msg, usage_line)
      character(len=*), intent(in) :: msg, usage_line
      character(len=1), parameter :: nl = achar(10)

      status = 2
      if (len(usage_line) > 0) then
         message = 'error: ' // msg // nl // nl // 'Usage: ' // usage_line // &
              nl // nl // "For more information, try '--help'."
      else
         message = 'error: ' // msg // nl // nl // &
              "For more information, try '--help'."
      end if
    end subroutine fail_parse

    subroutine fail_legacy_usage(msg)
      character(len=*), intent(in) :: msg
      status = 2
      message = 'hyperfart: ' // msg
    end subroutine fail_legacy_usage

    subroutine fail_validation(msg)
      character(len=*), intent(in) :: msg
      status = 1
      message = msg
    end subroutine fail_validation

    subroutine fail_missing_value(canonical, possible_values)
      character(len=*), intent(in) :: canonical
      character(len=*), intent(in), optional :: possible_values
      character(len=1), parameter :: nl = achar(10)

      if (present(possible_values)) then
         status = 2
         message = 'error: a value is required for ''' // canonical // &
              ''' but none was supplied' // nl // possible_values // nl // nl // &
              "For more information, try '--help'."
      else
         call fail_parse("a value is required for '" // canonical // &
              "' but none was supplied", '')
      end if
    end subroutine fail_missing_value

    subroutine fail_style_parse(msg)
      character(len=*), intent(in) :: msg
      character(len=1), parameter :: nl = achar(10)
      status = 2
      message = 'error: ' // msg // nl // style_possible_values() // nl // nl // &
           "For more information, try '--help'."
    end subroutine fail_style_parse

    subroutine fail_invalid_value(canonical, bad_value, reason)
      character(len=*), intent(in) :: canonical, bad_value, reason
      call fail_parse("invalid value '" // bad_value // "' for '" // canonical // &
           "': " // reason, '')
    end subroutine fail_invalid_value

    subroutine fail_repeated(canonical)
      character(len=*), intent(in) :: canonical
      call fail_parse("the argument '" // canonical // &
           "' cannot be used multiple times", &
           'hyperfart [OPTIONS] <command>...')
    end subroutine fail_repeated

    subroutine add_conflict_extra(token)
      character(len=*), intent(in) :: token

      if (token == conflict_second .or. token == conflict_third) return
      if (len(conflict_third) == 0) then
         conflict_third = token
      end if
    end subroutine add_conflict_extra

    subroutine fail_conflict(first, second, third)
      character(len=*), intent(in) :: first, second, third
      character(len=1), parameter :: nl = achar(10)
      character(len=:), allocatable :: msg

      if (len(third) > 0) then
         msg = "the argument '" // first // "' cannot be used with:" // nl // &
              '  ' // second // nl // '  ' // third
         call fail_parse(msg, current_usage())
      else
         msg = "the argument '" // first // "' cannot be used with '" // second // "'"
         call fail_parse(msg, current_usage())
      end if
    end subroutine fail_conflict

    subroutine fail_flag_value(option_name_in, bad_value)
      character(len=*), intent(in) :: option_name_in, bad_value
      call fail_parse("unexpected value '" // bad_value // "' for '" // &
           option_name_in // "' found; no more were expected", &
           'hyperfart ' // option_name_in // ' <command>...')
    end subroutine fail_flag_value

    subroutine fail_multi_values(canonical, required, provided)
      character(len=*), intent(in) :: canonical
      integer, intent(in) :: required, provided

      if (provided == 0) then
         call fail_missing_value(canonical)
      else if (provided == 1) then
         call fail_parse(integer_text(required) // " values required for '" // &
              canonical // "' but 1 was provided", &
              'hyperfart [OPTIONS] <command>...')
      else
         call fail_parse(integer_text(required) // " values required for '" // &
              canonical // "' but " // integer_text(provided) // ' were provided', &
              'hyperfart [OPTIONS] <command>...')
      end if
    end subroutine fail_multi_values

    subroutine fail_required_command()
      character(len=:), allocatable :: msg
      msg = 'the following required arguments were not provided:' // achar(10) // &
           '  <command>...'
      call fail_parse(msg, current_usage())
    end subroutine fail_required_command

    subroutine fail_required_scan()
      character(len=:), allocatable :: msg, usage
      msg = 'the following required arguments were not provided:' // achar(10) // &
           '  --parameter-scan <VAR> <MIN> <MAX>'
      usage = 'hyperfart --parameter-scan <VAR> <MIN> <MAX>'
      if (usage_count > 0) usage = usage // ' ' // current_usage_tokens()
      usage = usage // ' <command>...'
      call fail_parse(msg, usage)
    end subroutine fail_required_scan

    function current_usage_tokens() result(tokens)
      character(len=:), allocatable :: tokens
      integer :: k
      tokens = ''
      do k = 1, usage_count
         if (k > 1) tokens = tokens // ' '
         tokens = tokens // usage_tokens(k)%s
      end do
    end function current_usage_tokens

    subroutine fail_command_value()
      call fail_parse("a value is required for '<command>...' but none was supplied", '')
    end subroutine fail_command_value

    pure function is_known_option_token(token) result(known)
      character(len=*), intent(in) :: token
      logical :: known
      integer :: eq
      character(len=:), allocatable :: name
      character(len=1) :: first, second

      known = .false.
      if (len(token) == 0) return
      if (token == '--') then
         known = .true.
         return
      end if
      if (len(token) >= 2 .and. token(1:2) == '--') then
         eq = index(token, '=')
         if (eq > 2) then
            name = token(1:eq - 1)
         else
            name = token
         end if
         select case (name)
         case ('--reference', '--help', '--version', '--show-output', '--runs', &
               '--warmup', '--min-runs', '--max-runs', '--metrics', '--env', &
               '--setup', '--prepare', '--conclude', '--cleanup', &
               '--command-name', '--export-asciidoc', '--export-json', &
               '--export-csv', '--export-markdown', '--export-orgmode', &
               '--ignore-failure', '--style', '--shell', &
               '--parameter-scan', '--parameter-step-size', '--parameter-list', &
               '--output', '--input', '--min-benchmarking-time', '--debug-mode')
            known = .true.
         end select
         return
      end if
      first = token(1:1)
      second = ' '
      if (len(token) >= 2) second = token(2:2)
      if (first == '-' .and. second /= ' ') then
         select case (second)
         case ('S', 'N', 'h', 'V', 'i', 'r', 'w', 'n', 'p', 's', 'C', 'c', &
               'P', 'L', 'D', 'm', 'M')
            known = .true.
         end select
      end if
    end function is_known_option_token

    subroutine fail_unexpected(token)
      character(len=*), intent(in) :: token
      character(len=1), parameter :: nl = achar(10)
      character(len=:), allocatable :: suggestion, usage_line, msg
      integer :: k
      character(len=24), parameter :: long_names(21) = [character(len=24) :: &
           '--runs', '--warmup', '--min-runs', '--max-runs', '--metrics', &
           '--env', '--setup', '--prepare', '--conclude', '--cleanup', &
           '--parameter-scan', '--parameter-list', '--command-name', &
           '--export-asciidoc', '--export-json', '--export-orgmode', &
           '--output', '--input', '--min-benchmarking-time', '--debug-mode', &
           '--style']

      suggestion = ''
      if (len(token) > 2) then
         if (token(1:2) == '--') then
            do k = 1, size(long_names)
               if (len(trim(long_names(k))) > len(token)) then
                  if (starts_with(trim(long_names(k)), token)) then
                     suggestion = trim(long_names(k))
                     exit
                  end if
               end if
            end do
         end if
      end if
      status = 2
      if (len(suggestion) > 0) then
         usage_line = 'hyperfart ' // usage_token_for(suggestion) // ' <command>...'
         msg = "unexpected argument '" // token // "' found"
         message = 'error: ' // msg // nl // nl // 'tip: a similar argument exists: ' // &
              "'" // suggestion // "'" // nl // nl // 'Usage: ' // usage_line // &
              nl // nl // "For more information, try '--help'."
      else
         msg = "unexpected argument '" // token // "' found"
         usage_line = 'hyperfart [OPTIONS] <command>...'
         message = 'error: ' // msg // nl // nl // "tip: to pass '" // token // &
              "' as a value, use '-- " // token // "'" // nl // nl // &
              'Usage: ' // usage_line // nl // nl // &
              "For more information, try '--help'."
      end if
    end subroutine fail_unexpected

    subroutine next_value(canonical, attached_present, attached_value, value_out, ok, &
                          possible_values)
      character(len=*), intent(in) :: canonical, attached_value
      logical, intent(in) :: attached_present
      character(len=:), allocatable, intent(out) :: value_out
      logical, intent(out) :: ok
      character(len=*), intent(in), optional :: possible_values
      character(len=:), allocatable :: next_token

      ok = .false.
      value_out = ''
      if (attached_present) then
         value_out = attached_value
         ok = .true.
         return
      end if
      if (i >= nargs) then
         if (present(possible_values)) then
            call fail_missing_value(canonical, possible_values)
         else
            call fail_missing_value(canonical)
         end if
         return
      end if
      next_token = args(i + 1)%s
      if (len(next_token) > 1) then
         if (next_token(1:1) == '-') then
            if (is_known_option_token(next_token)) then
               if (present(possible_values)) then
                  call fail_missing_value(canonical, possible_values)
               else
                  call fail_missing_value(canonical)
               end if
            else
               call fail_unexpected(next_token)
            end if
            return
         end if
      end if
      i = i + 1
      value_out = next_token
      ok = .true.
    end subroutine next_value

    subroutine consume_multi_values(canonical, required, values_out, ok)
      character(len=*), intent(in) :: canonical
      integer, intent(in) :: required
      type(string_t), allocatable, intent(out) :: values_out(:)
      logical, intent(out) :: ok
      integer :: available, k

      ok = .false.
      allocate(values_out(required))
      available = nargs - i
      if (available == 0) then
         call fail_missing_value(canonical)
         return
      end if
      if (available < required) then
         call fail_multi_values(canonical, required, available)
         return
      end if
      do k = 1, required
         values_out(k)%s = args(i + k)%s
      end do
      i = i + required
      ok = .true.
    end subroutine consume_multi_values

    subroutine parse_bound_value(text, value_out, reason)
      character(len=*), intent(in) :: text
      integer(int64), intent(out) :: value_out
      character(len=:), allocatable, intent(out) :: reason
      character(len=:), allocatable :: digits, max_u64, max_i64
      integer :: k, n, first_digit
      integer(int64) :: acc
      integer :: digit

      value_out = 0_int64
      reason = ''
      n = len(text)
      if (n == 0) then
         reason = 'cannot parse integer from empty string'
         return
      end if
      k = 1
      if (text(1:1) == '+') k = 2
      if (k > n) then
         reason = 'invalid digit found in string'
         return
      end if
      do while (k <= n)
         if (text(k:k) < '0' .or. text(k:k) > '9') then
            reason = 'invalid digit found in string'
            return
         end if
         k = k + 1
      end do
      first_digit = 1
      if (text(1:1) == '+') first_digit = 2
      do while (first_digit < n)
         if (text(first_digit:first_digit) /= '0') exit
         first_digit = first_digit + 1
      end do
      digits = text(first_digit:n)
      max_u64 = '18446744073709551615'
      if (len(digits) > len(max_u64)) then
         reason = 'number too large to fit in target type'
         return
      else if (len(digits) == len(max_u64)) then
         if (digits > max_u64) then
            reason = 'number too large to fit in target type'
            return
         end if
      end if
      max_i64 = '9223372036854775807'
      if (len(digits) > len(max_i64) .or. &
          (len(digits) == len(max_i64) .and. digits > max_i64)) then
         value_out = huge(value_out)
      else
         acc = 0_int64
         do k = 1, len(digits)
            digit = iachar(digits(k:k)) - iachar('0')
            acc = acc * 10_int64 + int(digit, int64)
         end do
         value_out = acc
      end if
      if (value_out < 1_int64) then
         reason = '0 is not in 1..18446744073709551615'
      end if
    end subroutine parse_bound_value

    subroutine parse_count_value(text, minimum, value_out, reason)
      character(len=*), intent(in) :: text
      integer, intent(in) :: minimum
      integer, intent(out) :: value_out
      character(len=:), allocatable, intent(out) :: reason
      integer :: k, n, digit
      integer(int64) :: acc, limit

      value_out = 0
      reason = ''
      n = len(text)
      if (n == 0) then
         reason = 'cannot parse integer from empty string'
         return
      end if
      k = 1
      if (text(1:1) == '+') then
         k = 2
      end if
      if (k > n) then
         reason = 'invalid digit found in string'
         return
      end if
      acc = 0_int64
      limit = 2147483647_int64
      do while (k <= n)
         if (text(k:k) < '0' .or. text(k:k) > '9') then
            reason = 'invalid digit found in string'
            return
         end if
         digit = iachar(text(k:k)) - iachar('0')
         if (acc > (limit - int(digit, int64)) / 10_int64) then
            reason = 'number too large to fit in target type'
            return
         end if
         acc = acc * 10_int64 + int(digit, int64)
         k = k + 1
      end do
      value_out = int(acc)
      if (value_out < minimum) then
         if (minimum == 1) then
            reason = integer_text(value_out) // ' is not in 1..18446744073709551615'
         else
            reason = integer_text(value_out) // ' is not in 0..18446744073709551615'
         end if
      end if
    end subroutine parse_count_value

    subroutine assign_command_name(target, raw_name)
      type(command_t), intent(inout) :: target
      character(len=*), intent(in) :: raw_name
      character(len=:), allocatable :: substituted, suffix

      substituted = substitute_parameters(raw_name, target%parameters)
      target%name = substituted
      target%base_name = substituted
      suffix = parameter_unused_suffix(target%template, target%parameters)
      target%display_text = substituted // suffix
    end subroutine assign_command_name

    subroutine update_command_display(target, raw_env)
      type(command_t), intent(inout) :: target
      type(env_assignment_t), intent(in) :: raw_env(:)
      type(string_t), allocatable :: templates(:)
      character(len=:), allocatable :: base, prefix, suffix
      integer :: j

      if (allocated(target%name)) then
         base = target%name
      else if (size(target%env) > 0) then
         prefix = ''
         do j = 1, size(target%env)
            if (j > 1) prefix = prefix // ' '
            prefix = prefix // target%env(j)%name // '=' // &
                 shell_quote(target%env(j)%value)
         end do
         base = prefix // ' ' // target%text
      else
         base = target%text
      end if
      target%base_name = base
      allocate(templates(size(raw_env)))
      do j = 1, size(raw_env)
         templates(j)%s = raw_env(j)%value
      end do
      suffix = parameter_unused_suffix(target%template, target%parameters, templates)
      target%display_text = base // suffix
    end subroutine update_command_display

    pure function path_component_count(path) result(count)
      character(len=*), intent(in) :: path
      integer :: count, i, n, start_pos

      count = 0
      n = len(path)
      i = 1
      if (n > 0) then
         if (path(1:1) == '/') then
            count = 1
            do while (i <= n)
               if (path(i:i) /= '/') exit
               i = i + 1
            end do
         else if (path(1:1) == '.') then
            if (n == 1) then
               count = 1
               i = 2
            else if (path(2:2) == '/') then
               count = 1
               i = 2
               do while (i <= n)
                  if (path(i:i) /= '/') exit
                  i = i + 1
               end do
            end if
         end if
      end if
      do while (i <= n)
         do while (i <= n)
            if (path(i:i) /= '/') exit
            i = i + 1
         end do
         if (i > n) exit
         start_pos = i
         do while (i <= n)
            if (path(i:i) == '/') exit
            i = i + 1
         end do
         if (i - start_pos == 1) then
            if (path(start_pos:start_pos) == '.') cycle
         end if
         count = count + 1
      end do
    end function path_component_count

    subroutine parse_output_policy(value_in, policy)
      character(len=*), intent(in) :: value_in
      type(output_policy_t), intent(inout) :: policy

      if (value_in == 'null') then
         policy%kind = output_null
      else if (value_in == 'pipe') then
         policy%kind = output_pipe
      else if (value_in == 'inherit') then
         policy%kind = output_inherit
      else
         if (path_component_count(value_in) <= 1) then
            call fail_validation("Unknown output policy '" // value_in // &
                 "'. Use './" // value_in // "' to output to a file named '" // &
                 value_in // "'.")
            return
         end if
         policy%kind = output_file
         allocate(character(len=len(value_in)) :: policy%path)
         policy%path = value_in
      end if
    end subroutine parse_output_policy

    subroutine emit_entry(cmd_text, params_in, target)
      character(len=*), intent(in) :: cmd_text
      type(parameter_value_t), intent(in) :: params_in(:)
      type(command_t), intent(inout) :: target
      character(len=:), allocatable :: substituted, suffix, token_msg
      type(string_t), allocatable :: sub_tokens(:)
      integer :: tok_status, k

      target%template = cmd_text
      allocate(target%parameters(size(params_in)))
      do k = 1, size(params_in)
         target%parameters(k)%name = params_in(k)%name
         target%parameters(k)%value = params_in(k)%value
      end do
      substituted = substitute_parameters(cmd_text, params_in)
      suffix = parameter_unused_suffix(cmd_text, params_in)
      target%text = substituted
      target%base_name = substituted
      target%display_text = substituted // suffix
      target%output_policy = output_null
      target%has_prepare = .false.
      target%has_setup = .false.
      target%has_conclude = .false.
      target%has_cleanup = .false.
      allocate(target%env(0))
      if (.not. opts%shell_mode .and. .not. opts%debug_mode) then
         call tokenize(substituted, sub_tokens, tok_status, token_msg)
         if (tok_status /= 0) then
            target%token_failed = .true.
            target%token_error = token_msg
            allocate(target%argv(0))
         else if (size(sub_tokens) == 0) then
            target%empty_command = .true.
            allocate(target%argv(0))
         else
            call move_alloc(sub_tokens, target%argv)
         end if
      end if
    end subroutine emit_entry

    subroutine select_shell_value(shell_value)
      character(len=*), intent(in) :: shell_value
      type(string_t), allocatable :: parts(:)
      character(len=:), allocatable :: split_message
      integer :: split_status, j

      if (shell_value == 'default') then
         allocate(opts%shell_argv(1))
         opts%shell_argv(1)%s = 'sh'
         opts%shell_mode = .true.
         return
      else if (shell_value == 'none') then
         opts%shell_mode = .false.
         if (allocated(opts%shell_argv)) deallocate(opts%shell_argv)
         return
      end if
      if (len(shell_value) == 0 .or. is_blank(shell_value)) then
         call fail_validation("An empty command has been specified for the " // &
              "'--shell <command>' option")
         return
      end if
      allocate(parts(0))
      call tokenize(shell_value, parts, split_status, split_message)
      if (split_status /= 0) then
         call fail_validation("Failed to parse '--shell <command>' expression " // &
              'as command line: ' // split_message)
         return
      end if
      if (size(parts) == 0) then
         call fail_validation("An empty command has been specified for the " // &
              "'--shell <command>' option")
         return
      end if
      if (len(parts(1)%s) == 0) then
         call fail_validation("An empty command has been specified for the " // &
              "'--shell <command>' option")
         return
      end if
      allocate(opts%shell_argv(size(parts)))
      do j = 1, size(parts)
         opts%shell_argv(j)%s = parts(j)%s
      end do
      opts%shell_mode = .true.
    end subroutine select_shell_value

    subroutine filter_available_metrics(selection, shell_enabled, platform)
      type(metric_selection_t), allocatable, intent(inout) :: selection(:)
      logical, intent(in) :: shell_enabled
      integer, intent(in) :: platform
      type(metric_selection_t), allocatable :: kept(:), result(:)
      character(len=:), allocatable :: availability_message
      integer :: k, count
      logical :: available

      allocate(kept(max(size(selection), 1)))
      count = 0
      do k = 1, size(selection)
         call metric_ensure_available(selection(k)%metric, shell_enabled, platform, &
                                      available, availability_message)
         if (.not. available) cycle
         count = count + 1
         kept(count)%metric = selection(k)%metric
         kept(count)%scale = selection(k)%scale
         if (allocated(selection(k)%unit_symbol)) then
            allocate(character(len=len(selection(k)%unit_symbol)) :: &
                 kept(count)%unit_symbol)
            kept(count)%unit_symbol = selection(k)%unit_symbol
         end if
      end do
      allocate(result(count))
      do k = 1, count
         result(k)%metric = kept(k)%metric
         result(k)%scale = kept(k)%scale
         if (allocated(kept(k)%unit_symbol)) then
            allocate(character(len=len(kept(k)%unit_symbol)) :: &
                 result(k)%unit_symbol)
            result(k)%unit_symbol = kept(k)%unit_symbol
         end if
      end do
      call move_alloc(result, selection)
    end subroutine filter_available_metrics

    subroutine scan_arguments()
      logical :: option_stop

      i = 1
      do while (i <= nargs)
         arg = args(i)%s
         skip_usage = .false.
         if (option_terminator) then
            if (len(arg) == 0) then
               call fail_command_value()
               return
            end if
            ncmd = ncmd + 1
            commands(ncmd)%text = arg
            i = i + 1
            cycle
         end if

         if (arg == '--') then
            option_terminator = .true.
            i = i + 1
            cycle
         end if

         if (len(arg) == 0) then
            call fail_command_value()
            return
         end if

         if (arg == '-' .or. arg(1:1) /= '-') then
            ncmd = ncmd + 1
            commands(ncmd)%text = arg
            i = i + 1
            cycle
         end if

         if (len(arg) >= 2 .and. arg(1:2) == '--') then
            eq_pos = index(arg, '=')
            if (eq_pos > 2) then
               long_name = arg(1:eq_pos - 1)
               has_eq = .true.
               eq_value = arg(eq_pos + 1:)
            else
               long_name = arg
               has_eq = .false.
               eq_value = ''
            end if

            select case (long_name)
            case ('--reference')
               if (has_eq) then
                  value = eq_value
               else if (i < nargs) then
                  if (len(args(i + 1)%s) == 0) then
                     value = ''
                  else if (args(i + 1)%s == '-' .or. &
                           args(i + 1)%s(1:1) /= '-') then
                     i = i + 1
                     value = args(i)%s
                  else
                     value = ''
                  end if
               else
                  value = ''
               end if
               call fail_invalid_value('--reference [<CMD>]', value, &
                    'The --reference option has been removed. Put your reference command first instead.')
               return

            case ('--help', '--version')
               if (has_eq) then
                  call fail_flag_value(long_name, eq_value)
                  return
               end if
               if (long_name == '--help') then
                  opts%show_help = .true.
               else
                  opts%show_version = .true.
               end if
               exit

            case ('--show-output')
               if (has_eq) then
                  call fail_flag_value('--show-output', eq_value)
                  return
               end if
               if (show_output_set) then
                  call fail_repeated('--show-output')
                  return
               end if
               show_output_set = .true.
               opts%show_output = .true.
               if (output_count > 0) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     conflict_first = '--output <WHERE>'
                     conflict_second = '--show-output'
                  end if
                  skip_usage = .true.
               end if
               if (style_set) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     conflict_first = '--style <TYPE>'
                     conflict_second = '--show-output'
                  end if
                  skip_usage = .true.
               end if
               if (.not. skip_usage) call add_usage('--show-output')

            case ('--output')
               call next_value('--output <WHERE>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               output_count = output_count + 1
               output_values(output_count)%s = value
               if (show_output_set) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     conflict_first = '--show-output'
                     conflict_second = '--output <WHERE>'
                  end if
                  skip_usage = .true.
               end if
               if (.not. skip_usage) call add_usage('--output <WHERE>')

            case ('--input')
               call next_value('--input <WHERE>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               if (input_set) then
                  call fail_repeated('--input <WHERE>')
                  return
               end if
               input_set = .true.
               input_value = value
               call add_usage('--input <WHERE>')

            case ('--min-runs')
               call next_value('--min-runs <NUM>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               if (min_runs_option_set) then
                  call fail_repeated('--min-runs <NUM>')
                  return
               end if
               call parse_bound_value(value, run_count_value, failure_reason)
               if (len(failure_reason) > 0) then
                  call fail_invalid_value('--min-runs <NUM>', value, failure_reason)
                  return
               end if
               opts%min_runs = run_count_value
               min_runs_option_set = .true.
               skip_usage = .false.
               if (runs_set) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     conflict_first = '--runs <NUM>'
                     conflict_second = '--min-runs <NUM>'
                     skip_usage = .true.
                  else if (conflict_first == '--runs <NUM>') then
                     call add_conflict_extra('--min-runs <NUM>')
                     skip_usage = .true.
                  end if
               end if
               if (.not. skip_usage) call add_usage('--min-runs <NUM>')

            case ('--max-runs')
               call next_value('--max-runs <NUM>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               if (max_runs_option_set) then
                  call fail_repeated('--max-runs <NUM>')
                  return
               end if
               call parse_bound_value(value, run_count_value, failure_reason)
               if (len(failure_reason) > 0) then
                  call fail_invalid_value('--max-runs <NUM>', value, failure_reason)
                  return
               end if
               opts%max_runs = run_count_value
               max_runs_option_set = .true.
               skip_usage = .false.
               if (runs_set) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     conflict_first = '--runs <NUM>'
                     conflict_second = '--max-runs <NUM>'
                     skip_usage = .true.
                  else if (conflict_first == '--runs <NUM>') then
                     call add_conflict_extra('--max-runs <NUM>')
                     skip_usage = .true.
                  end if
               end if
               if (.not. skip_usage) call add_usage('--max-runs <NUM>')

            case ('--runs')
               call next_value('--runs <NUM>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               if (runs_set) then
                  call fail_repeated('--runs <NUM>')
                  return
               end if
               call parse_bound_value(value, run_count_value, failure_reason)
               if (len(failure_reason) > 0) then
                  call fail_invalid_value('--runs <NUM>', value, failure_reason)
                  return
               end if
               opts%runs = run_count_value
               runs_set = .true.
               opts%runs_explicit = .true.
               skip_usage = .false.
               if (min_runs_option_set .or. max_runs_option_set) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     if (min_runs_option_set) then
                        conflict_first = '--min-runs <NUM>'
                     else
                        conflict_first = '--max-runs <NUM>'
                     end if
                     conflict_second = '--runs <NUM>'
                     skip_usage = .true.
                  else if (conflict_first == '--runs <NUM>') then
                     call add_conflict_extra('--runs <NUM>')
                     skip_usage = .true.
                  end if
               end if
               if (.not. skip_usage) call add_usage('--runs <NUM>')

            case ('--min-benchmarking-time')
               call next_value('--min-benchmarking-time <min-benchmarking-time>', &
                               has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               if (min_time_set) then
                  call fail_repeated('--min-benchmarking-time <min-benchmarking-time>')
                  return
               end if
               min_time_set = .true.
               min_time_raw = value

            case ('--debug-mode')
               if (has_eq) then
                  call fail_flag_value('--debug-mode', eq_value)
                  return
               end if
               if (opts%debug_mode) then
                  call fail_repeated('--debug-mode')
                  return
               end if
               opts%debug_mode = .true.
               if (saw_default_shell .or. saw_no_shell) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     conflict_first = shell_first_selector
                     conflict_second = '--debug-mode'
                  end if
               end if

            case ('--warmup')
               call next_value('--warmup <NUM>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               if (warmup_set) then
                  call fail_repeated('--warmup <NUM>')
                  return
               end if
               call parse_count_value(value, 0, n, failure_reason)
               if (len(failure_reason) > 0) then
                  call fail_invalid_value('--warmup <NUM>', value, failure_reason)
                  return
               end if
               opts%warmup = n
               warmup_set = .true.
               call add_usage('--warmup <NUM>')

            case ('--metrics')
               call next_value(metrics_syntax(), has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               if (metrics_set) then
                  call fail_repeated(metrics_syntax())
                  return
               end if
               metrics_set = .true.
               metrics_raw = value
               call add_usage(metrics_syntax())

            case ('--env')
               call next_value('--env <ASSIGNMENTS>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               env_count = env_count + 1
               env_value_list(env_count)%s = value
               call add_usage('--env <ASSIGNMENTS>')

            case ('--setup')
               call next_value('--setup <CMD>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               if (setup_set) then
                  call fail_repeated('--setup <CMD>')
                  return
               end if
               setup_set = .true.
               setup_arg = value
               call add_usage('--setup <CMD>')

            case ('--prepare')
               call next_value('--prepare <CMD>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               prepare_count = prepare_count + 1
               prepare_values(prepare_count)%s = value
               call add_usage('--prepare <CMD>')

            case ('--conclude')
               call next_value('--conclude <CMD>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               conclude_count = conclude_count + 1
               conclude_values(conclude_count)%s = value
               call add_usage('--conclude <CMD>')

            case ('--cleanup')
               call next_value('--cleanup <CMD>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               if (cleanup_set) then
                  call fail_repeated('--cleanup <CMD>')
                  return
               end if
               cleanup_set = .true.
               cleanup_arg = value
               call add_usage('--cleanup <CMD>')

            case ('--command-name')
               call next_value('--command-name <NAME>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               command_name_count = command_name_count + 1
               command_name_values(command_name_count)%s = value
               call add_usage('--command-name <NAME>')

            case ('--style')
               call next_value('--style <TYPE>', has_eq, eq_value, value, ok_value, &
                               style_possible_values())
               if (.not. ok_value) return
               if (style_set) then
                  call fail_repeated('--style <TYPE>')
                  return
               end if
               if (len(value) == 0) then
                  call fail_style_parse("a value is required for '--style <TYPE>' " // &
                       'but none was supplied')
                  return
               end if
               if (.not. valid_style_value(value)) then
                  call fail_style_parse("invalid value '" // value // &
                       "' for '--style <TYPE>'")
                  return
               end if
               style_set = .true.
               opts%style_given = .true.
               allocate(character(len=len(value)) :: opts%style)
               opts%style = value
               if (show_output_set) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     conflict_first = '--show-output'
                     conflict_second = '--style <TYPE>'
                  end if
                  skip_usage = .true.
               end if
               if (.not. skip_usage) call add_usage('--style <TYPE>')

            case ('--export-asciidoc', '--export-json', '--export-csv', &
                  '--export-markdown', '--export-orgmode')
               call next_value(usage_token_for(long_name), has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               if (long_name == '--export-asciidoc' .and. export_asciidoc_set) then
                  call fail_repeated('--export-asciidoc <FILE>')
                  return
               else if (long_name == '--export-json' .and. export_json_set) then
                  call fail_repeated('--export-json <FILE>')
                  return
               else if (long_name == '--export-csv' .and. export_csv_set) then
                  call fail_repeated('--export-csv <FILE>')
                  return
               else if (long_name == '--export-markdown' .and. export_markdown_set) then
                  call fail_repeated('--export-markdown <FILE>')
                  return
               else if (long_name == '--export-orgmode' .and. export_orgmode_set) then
                  call fail_repeated('--export-orgmode <FILE>')
                  return
               end if
               select case (long_name)
               case ('--export-asciidoc')
                  export_asciidoc_set = .true.
                  allocate(character(len=len(value)) :: opts%export_asciidoc)
                  opts%export_asciidoc = value
               case ('--export-json')
                  export_json_set = .true.
                  allocate(character(len=len(value)) :: opts%export_json)
                  opts%export_json = value
               case ('--export-csv')
                  export_csv_set = .true.
                  allocate(character(len=len(value)) :: opts%export_csv)
                  opts%export_csv = value
               case ('--export-markdown')
                  export_markdown_set = .true.
                  allocate(character(len=len(value)) :: opts%export_markdown)
                  opts%export_markdown = value
               case default
                  export_orgmode_set = .true.
                  allocate(character(len=len(value)) :: opts%export_orgmode)
                  opts%export_orgmode = value
               end select
               call add_usage(usage_token_for(long_name))

            case ('--ignore-failure')
               if (has_eq) then
                  if (failure_set) then
                     call fail_repeated('--ignore-failure[=<MODE>]')
                     return
                  end if
                  failure_set = .true.
                  failure_raw = eq_value
               else
                  if (failure_set) then
                     call fail_repeated('--ignore-failure[=<MODE>]')
                     return
                  end if
                  failure_set = .true.
                  failure_raw = 'all-non-zero'
               end if
               call add_usage('--ignore-failure[=<MODE>]')

            case ('--shell')
               call next_value('--shell <SHELL>', has_eq, eq_value, value, ok_value)
               if (.not. ok_value) return
               shell_option_seen = .true.
               if (saw_default_shell .or. saw_no_shell) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     conflict_first = shell_first_selector
                     conflict_second = '--shell <SHELL>'
                  end if
                  skip_usage = .true.
               else
                  shell_value_set = .true.
                  shell_value_raw = value
                  opts%shell_explicit = .true.
                  if (len(shell_first_selector) == 0) &
                       shell_first_selector = '--shell <SHELL>'
                  call add_usage('--shell <SHELL>')
               end if

            case ('--parameter-scan')
               if (has_eq) then
                  call fail_multi_values('--parameter-scan <VAR> <MIN> <MAX>', 3, 1)
                  return
               end if
               call consume_multi_values('--parameter-scan <VAR> <MIN> <MAX>', 3, &
                    range_values, ok_value)
               if (.not. ok_value) return
               if (scan_set) then
                  call fail_repeated('--parameter-scan <VAR> <MIN> <MAX>')
                  return
               end if
               scan_name = range_values(1)%s
               scan_min = range_values(2)%s
               scan_max = range_values(3)%s
               scan_set = .true.
               if (list_count > 0) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     conflict_first = '--parameter-list <VAR> <VALUES>'
                     conflict_second = '--parameter-scan <VAR> <MIN> <MAX>'
                  end if
                  skip_usage = .true.
               end if
               if (.not. skip_usage) &
                    call add_usage('--parameter-scan <VAR> <MIN> <MAX>')

            case ('--parameter-step-size')
               call next_value('--parameter-step-size <DELTA>', has_eq, eq_value, &
                               value, ok_value)
               if (.not. ok_value) return
               if (step_set) then
                  call fail_repeated('--parameter-step-size <DELTA>')
                  return
               end if
               scan_step = value
               step_set = .true.
               if (list_count > 0) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     conflict_first = '--parameter-list <VAR> <VALUES>'
                     conflict_second = '--parameter-step-size <DELTA>'
                  end if
                  skip_usage = .true.
               end if
               if (.not. skip_usage) &
                    call add_usage('--parameter-step-size <DELTA>')

            case ('--parameter-list')
               if (has_eq) then
                  call fail_multi_values('--parameter-list <VAR> <VALUES>', 2, 1)
                  return
               end if
               call consume_multi_values('--parameter-list <VAR> <VALUES>', 2, &
                    range_values, ok_value)
               if (.not. ok_value) return
               list_count = list_count + 1
               list_defs(list_count)%name = range_values(1)%s
               list_defs(list_count)%values_text = range_values(2)%s
               if (scan_set .or. step_set) then
                  if (.not. conflict_pending) then
                     conflict_pending = .true.
                     if (scan_set) then
                        conflict_first = '--parameter-scan <VAR> <MIN> <MAX>'
                     else
                        conflict_first = '--parameter-step-size <DELTA>'
                     end if
                     conflict_second = '--parameter-list <VAR> <VALUES>'
                  end if
                  skip_usage = .true.
               end if
               if (.not. skip_usage) call add_usage('--parameter-list <VAR> <VALUES>')

            case default
               call fail_unexpected(arg)
               return
            end select
            i = i + 1
            cycle
         end if

         call parse_short_option(option_stop)
         if (status /= 0) return
         if (option_stop) return
         i = i + 1
         cycle
      end do
    end subroutine scan_arguments

    subroutine parse_short_option(stop_requested)
      logical, intent(out) :: stop_requested

      stop_requested = .false.
      if (arg == '-S' .or. arg == '-N' .or. arg == '-h' .or. arg == '-V' .or. &
          arg == '-i') then
         select case (arg)
         case ('-h')
            opts%show_help = .true.
            stop_requested = .true.
            return
         case ('-V')
            opts%show_version = .true.
            stop_requested = .true.
            return
         case ('-S')
            if (saw_default_shell) then
               call fail_repeated('-S')
               return
            end if
            if (opts%debug_mode) then
               if (.not. conflict_pending) then
                  conflict_pending = .true.
                  conflict_first = '--debug-mode'
                  conflict_second = '-S'
               end if
               skip_usage = .true.
            else if (saw_no_shell .or. shell_option_seen) then
               if (.not. conflict_pending) then
                  conflict_pending = .true.
                  conflict_first = shell_first_selector
                  conflict_second = '-S'
               end if
               skip_usage = .true.
            else
               saw_default_shell = .true.
               opts%shell_explicit = .true.
               if (len(shell_first_selector) == 0) shell_first_selector = '-S'
               call add_usage('-S')
            end if
         case ('-N')
            if (saw_no_shell) then
               call fail_repeated('-N')
               return
            end if
            if (opts%debug_mode) then
               if (.not. conflict_pending) then
                  conflict_pending = .true.
                  conflict_first = '--debug-mode'
                  conflict_second = '-N'
               end if
               skip_usage = .true.
            else if (saw_default_shell .or. shell_option_seen) then
               if (.not. conflict_pending) then
                  conflict_pending = .true.
                  conflict_first = shell_first_selector
                  conflict_second = '-N'
               end if
               skip_usage = .true.
            else
               saw_no_shell = .true.
               opts%shell_explicit = .true.
               if (len(shell_first_selector) == 0) shell_first_selector = '-N'
               call add_usage('-N')
            end if
         case ('-i')
            if (failure_set) then
               call fail_repeated('--ignore-failure[=<MODE>]')
               return
            end if
            failure_set = .true.
            failure_raw = 'all-non-zero'
            call add_usage('--ignore-failure[=<MODE>]')
         end select
         return
      end if

      if (starts_with(arg, '-i=')) then
         if (failure_set) then
            call fail_repeated('--ignore-failure[=<MODE>]')
            return
         end if
         failure_set = .true.
         if (len(arg) > len('-i=')) then
            failure_raw = arg(len('-i=') + 1:)
         else
            failure_raw = ''
         end if
         call add_usage('--ignore-failure[=<MODE>]')
         return
      end if

      if (starts_with(arg, '-i')) then
         call fail_unexpected(arg)
         return
      end if

      if (arg == '-P' .or. starts_with(arg, '-P')) then
         if (len(arg) > 2) then
            call fail_multi_values('--parameter-scan <VAR> <MIN> <MAX>', 3, 1)
            return
         end if
         call consume_multi_values('--parameter-scan <VAR> <MIN> <MAX>', 3, &
              range_values, ok_value)
         if (.not. ok_value) return
         if (scan_set) then
            call fail_repeated('--parameter-scan <VAR> <MIN> <MAX>')
            return
         end if
         scan_name = range_values(1)%s
         scan_min = range_values(2)%s
         scan_max = range_values(3)%s
         scan_set = .true.
         if (list_count > 0) then
            if (.not. conflict_pending) then
               conflict_pending = .true.
               conflict_first = '--parameter-list <VAR> <VALUES>'
               conflict_second = '--parameter-scan <VAR> <MIN> <MAX>'
            end if
            skip_usage = .true.
         end if
         if (.not. skip_usage) &
              call add_usage('--parameter-scan <VAR> <MIN> <MAX>')
         return
      end if

      if (arg == '-L' .or. starts_with(arg, '-L')) then
         if (len(arg) > 2) then
            call fail_multi_values('--parameter-list <VAR> <VALUES>', 2, 1)
            return
         end if
         call consume_multi_values('--parameter-list <VAR> <VALUES>', 2, &
              range_values, ok_value)
         if (.not. ok_value) return
         list_count = list_count + 1
         list_defs(list_count)%name = range_values(1)%s
         list_defs(list_count)%values_text = range_values(2)%s
         if (scan_set .or. step_set) then
            if (.not. conflict_pending) then
               conflict_pending = .true.
               if (scan_set) then
                  conflict_first = '--parameter-scan <VAR> <MIN> <MAX>'
               else
                  conflict_first = '--parameter-step-size <DELTA>'
               end if
               conflict_second = '--parameter-list <VAR> <VALUES>'
            end if
            skip_usage = .true.
         end if
         if (.not. skip_usage) call add_usage('--parameter-list <VAR> <VALUES>')
         return
      end if

      short_key = arg(1:2)
      if (short_key == '-r' .or. short_key == '-w' .or. short_key == '-n' .or. &
          short_key == '-p' .or. short_key == '-s' .or. short_key == '-C' .or. &
          short_key == '-c' .or. short_key == '-D' .or. short_key == '-m' .or. &
          short_key == '-M') then
         select case (short_key)
         case ('-m')
            option_name = '--min-runs <NUM>'
         case ('-M')
            option_name = '--max-runs <NUM>'
         case ('-r')
            option_name = '--runs <NUM>'
         case ('-w')
            option_name = '--warmup <NUM>'
         case ('-n')
            option_name = '--command-name <NAME>'
         case ('-p')
            option_name = '--prepare <CMD>'
         case ('-s')
            option_name = '--setup <CMD>'
         case ('-C')
            option_name = '--conclude <CMD>'
         case ('-c')
            option_name = '--cleanup <CMD>'
         case default
            option_name = '--parameter-step-size <DELTA>'
         end select
         has_attached = len(arg) > 2
         if (has_attached) then
            attached_value = arg(3:)
            if (len(attached_value) > 0) then
               if (attached_value(1:1) == '=') attached_value = attached_value(2:)
            end if
         else
            attached_value = ''
         end if
         call next_value(option_name, has_attached, attached_value, value, ok_value)
         if (.not. ok_value) return
         select case (short_key)
         case ('-m')
            if (min_runs_option_set) then
               call fail_repeated('--min-runs <NUM>')
               return
            end if
            call parse_bound_value(value, run_count_value, failure_reason)
            if (len(failure_reason) > 0) then
               call fail_invalid_value('--min-runs <NUM>', value, failure_reason)
               return
            end if
            opts%min_runs = run_count_value
            min_runs_option_set = .true.
            skip_usage = .false.
            if (runs_set) then
               if (.not. conflict_pending) then
                  conflict_pending = .true.
                  conflict_first = '--runs <NUM>'
                  conflict_second = '--min-runs <NUM>'
                  skip_usage = .true.
               else if (conflict_first == '--runs <NUM>') then
                  call add_conflict_extra('--min-runs <NUM>')
                  skip_usage = .true.
               end if
            end if
            if (.not. skip_usage) call add_usage('--min-runs <NUM>')
         case ('-M')
            if (max_runs_option_set) then
               call fail_repeated('--max-runs <NUM>')
               return
            end if
            call parse_bound_value(value, run_count_value, failure_reason)
            if (len(failure_reason) > 0) then
               call fail_invalid_value('--max-runs <NUM>', value, failure_reason)
               return
            end if
            opts%max_runs = run_count_value
            max_runs_option_set = .true.
            skip_usage = .false.
            if (runs_set) then
               if (.not. conflict_pending) then
                  conflict_pending = .true.
                  conflict_first = '--runs <NUM>'
                  conflict_second = '--max-runs <NUM>'
                  skip_usage = .true.
               else if (conflict_first == '--runs <NUM>') then
                  call add_conflict_extra('--max-runs <NUM>')
                  skip_usage = .true.
               end if
            end if
            if (.not. skip_usage) call add_usage('--max-runs <NUM>')
         case ('-r')
            if (runs_set) then
               call fail_repeated('--runs <NUM>')
               return
            end if
            call parse_bound_value(value, run_count_value, failure_reason)
            if (len(failure_reason) > 0) then
               call fail_invalid_value('--runs <NUM>', value, failure_reason)
               return
            end if
            opts%runs = run_count_value
            runs_set = .true.
            opts%runs_explicit = .true.
            skip_usage = .false.
            if (min_runs_option_set .or. max_runs_option_set) then
               if (.not. conflict_pending) then
                  conflict_pending = .true.
                  if (min_runs_option_set) then
                     conflict_first = '--min-runs <NUM>'
                  else
                     conflict_first = '--max-runs <NUM>'
                  end if
                  conflict_second = '--runs <NUM>'
                  skip_usage = .true.
               else if (conflict_first == '--runs <NUM>') then
                  call add_conflict_extra('--runs <NUM>')
                  skip_usage = .true.
               end if
            end if
            if (.not. skip_usage) call add_usage('--runs <NUM>')
         case ('-w')
            if (warmup_set) then
               call fail_repeated('--warmup <NUM>')
               return
            end if
            call parse_count_value(value, 0, n, failure_reason)
            if (len(failure_reason) > 0) then
               call fail_invalid_value('--warmup <NUM>', value, failure_reason)
               return
            end if
            opts%warmup = n
            warmup_set = .true.
            call add_usage('--warmup <NUM>')
         case ('-n')
            command_name_count = command_name_count + 1
            command_name_values(command_name_count)%s = value
            call add_usage('--command-name <NAME>')
         case ('-p')
            prepare_count = prepare_count + 1
            prepare_values(prepare_count)%s = value
            call add_usage('--prepare <CMD>')
         case ('-s')
            if (setup_set) then
               call fail_repeated('--setup <CMD>')
               return
            end if
            setup_set = .true.
            setup_arg = value
            call add_usage('--setup <CMD>')
         case ('-C')
            conclude_count = conclude_count + 1
            conclude_values(conclude_count)%s = value
            call add_usage('--conclude <CMD>')
         case ('-c')
            if (cleanup_set) then
               call fail_repeated('--cleanup <CMD>')
               return
            end if
            cleanup_set = .true.
            cleanup_arg = value
            call add_usage('--cleanup <CMD>')
         case default
            if (step_set) then
               call fail_repeated('--parameter-step-size <DELTA>')
               return
            end if
            scan_step = value
            step_set = .true.
            if (list_count > 0) then
               if (.not. conflict_pending) then
                  conflict_pending = .true.
                  conflict_first = '--parameter-list <VAR> <VALUES>'
                  conflict_second = '--parameter-step-size <DELTA>'
               end if
               skip_usage = .true.
            end if
            if (.not. skip_usage) &
                 call add_usage('--parameter-step-size <DELTA>')
         end select
         return
      end if

      call fail_unexpected(arg)
      return
    end subroutine parse_short_option

    subroutine validate_options()
      if (ncmd == 0) then
         call fail_required_command()
         return
      end if

      if (step_set .and. .not. scan_set) then
         call fail_required_scan()
         return
      end if

      if (runs_set) then
         opts%min_runs = opts%runs
         opts%max_runs = opts%runs
         opts%max_runs_set = .true.
      else if (min_runs_option_set .and. max_runs_option_set) then
         if (opts%min_runs > opts%max_runs) then
            call fail_validation('Conflicting requirements for the number of runs ' // &
                 '(empty range, min is larger than max)')
            return
         end if
         opts%max_runs_set = .true.
      else if (min_runs_option_set) then
         opts%max_runs = 0_int64
         opts%max_runs_set = .false.
      else if (max_runs_option_set) then
         if (opts%max_runs < opts%min_runs) opts%min_runs = opts%max_runs
         opts%max_runs_set = .true.
      else
         opts%min_runs = 10_int64
         opts%max_runs = 0_int64
         opts%max_runs_set = .false.
      end if

      allocate(output_policies(output_count))
      do i = 1, output_count
         call parse_output_policy(output_values(i)%s, output_policies(i))
         if (status /= 0) return
      end do
      opts%diagnostic_color_ready = .true.

      shell_selectors = 0
      if (opts%debug_mode) then
         opts%shell_mode = .false.
         opts%shell_explicit = .false.
         if (shell_value_set) then
            opts%mock_shell_set = .true.
            allocate(character(len=len(shell_value_raw)) :: opts%mock_shell)
            opts%mock_shell = shell_value_raw
         end if
      else if (saw_default_shell) then
         call select_shell_value('default')
         if (status /= 0) return
         shell_selectors = 1
      else if (saw_no_shell) then
         call select_shell_value('none')
         if (status /= 0) return
         shell_selectors = 1
      else if (shell_value_set) then
         call select_shell_value(shell_value_raw)
         if (status /= 0) return
         shell_selectors = 1
      end if

      if (failure_set) then
         if (failure_raw == '' .or. failure_raw == 'all-non-zero') then
            opts%failure_mode = failure_mode_all_nonzero
         else
            call parse_failure_codes(failure_raw, opts%failure_codes, codes_ok, &
                                     failure_reason)
            if (.not. codes_ok) then
               call fail_validation("Could not read numeric integer argument to " // &
                    "'--ignore-failure': " // failure_reason)
               return
            end if
            opts%failure_mode = failure_mode_codes
         end if
      end if

      if (metrics_set) then
         call parse_metrics_selection(metrics_raw, opts%metric_selection, &
                                      metrics_status, metrics_message)
         if (metrics_status /= 0) then
            call fail_validation(metrics_message)
            return
         end if
         metrics_trimmed = metrics_raw
         call trim_whitespace(metrics_trimmed)
         if (metrics_trimmed == 'all') then
            if (opts%debug_mode) then
               call filter_available_metrics(opts%metric_selection, &
                    opts%mock_shell_set, platform_kind_value)
            else
               call filter_available_metrics(opts%metric_selection, opts%shell_mode, &
                    platform_kind_value)
            end if
            opts%skip_unavailable_metrics = .true.
         else if (.not. opts%debug_mode) then
            do metric_index = 1, size(opts%metric_selection)
               call metric_ensure_available(opts%metric_selection(metric_index)%metric, &
                    opts%shell_mode, platform_kind_value, metric_available, &
                    metric_availability_message)
               if (.not. metric_available) then
                  call fail_validation(metric_availability_message)
                  return
               end if
            end do
         end if
      end if

      if (min_time_set) then
         call parse_float_value(min_time_raw, opts%min_benchmarking_time, min_time_ok, &
                                min_time_reason)
         if (.not. min_time_ok) then
            call fail_validation("Could not read numeric floating point argument to " // &
                 "'--min-benchmarking-time': " // min_time_reason)
            return
         end if
      end if

      if (input_set) then
         if (input_value == 'null') then
            opts%input_policy = input_null
         else
            if (.not. path_exists(input_value)) then
               call fail_validation("The file '" // input_value // &
                    "' specified as '--input' does not exist")
               return
            end if
            opts%input_policy = input_file
            opts%input_path = input_value
         end if
      end if

    end subroutine validate_options

    subroutine expand_commands()
      ! Remaining checks are post-clap option and command validation (exit 1).
      if (list_count > 0) then
         allocate(names(list_count))
         do i = 1, list_count
            names(i)%s = list_defs(i)%name
         end do
         duplicates = duplicate_parameter_names(names)
         if (size(duplicates) > 0) then
            duplicate_text = ''
            do i = 1, size(duplicates)
               if (i > 1) duplicate_text = duplicate_text // ', '
               duplicate_text = duplicate_text // duplicates(i)%s
            end do
            call fail_validation('Duplicate parameter names: ' // duplicate_text)
            return
         end if
      end if

      allocate(empty_params(0))
      if (list_count > 0) then
         allocate(list_values(list_count))
         total = ncmd
         do list_index = 1, list_count
            list_values(list_index)%name = list_defs(list_index)%name
            list_values(list_index)%values = &
                 split_parameter_list(list_defs(list_index)%values_text)
            if (total > huge(total) / size(list_values(list_index)%values)) then
               call fail_legacy_usage('parameter expansion is too large')
               return
            end if
            total = total * size(list_values(list_index)%values)
         end do
         allocate(expanded(max(total, 0)))
         allocate(dims(list_count + 1))
         dims(1) = ncmd
         do list_j = 1, list_count
            dims(list_j + 1) = size(list_values(list_j)%values)
         end do
         allocate(idx(list_count + 1))
         idx = 1
         entry_index = 0
         if (total > 0) then
            do
               entry_index = entry_index + 1
               allocate(params(list_count))
               do list_j = 1, list_count
                  params(list_j)%name = list_values(list_j)%name
                  value_index = idx(list_j + 1)
                  params(list_j)%value = list_values(list_j)%values(value_index)%s
               end do
               cmd_index = idx(1)
               call emit_entry(commands(cmd_index)%text, params, expanded(entry_index))
               if (status /= 0) return
               deallocate(params)
               advanced = .false.
               do d = 1, list_count + 1
                  idx(d) = idx(d) + 1
                  if (idx(d) <= dims(d)) then
                     advanced = .true.
                     exit
                  else
                     idx(d) = 1
                  end if
               end do
               if (.not. advanced) exit
            end do
         end if
      else if (scan_set) then
         call parse_integer(scan_min, imin, ios1)
         call parse_integer(scan_max, imax, ios2)
         if (step_set) then
            call parse_integer(scan_step, istep, ios3)
         else
            call parse_integer('1', istep, ios3)
         end if
         if (ios1 == 0 .and. ios2 == 0 .and. ios3 == 0) then
            call generate_integer_range(int(imin, int64), int(imax, int64), &
                                        int(istep, int64), range_values, scan_status, &
                                        range_message)
         else
            if (step_set) then
               call generate_decimal_range(scan_min, scan_max, scan_step, range_values, &
                                           scan_status, range_message)
            else
               call generate_decimal_range(scan_min, scan_max, '', range_values, &
                                           scan_status, range_message, step_missing=.true.)
            end if
         end if
         if (scan_status /= 0) then
            call fail_validation(range_message)
            return
         end if
         if (ncmd > huge(total) / size(range_values)) then
            call fail_legacy_usage('parameter expansion is too large')
            return
         end if
         total = ncmd * size(range_values)
         allocate(expanded(total))
         entry_index = 0
         do value_index = 1, size(range_values)
            do cmd_index = 1, ncmd
               allocate(params(1))
               params(1)%name = scan_name
               params(1)%value = range_values(value_index)%s
               entry_index = entry_index + 1
               call emit_entry(commands(cmd_index)%text, params, expanded(entry_index))
               if (status /= 0) return
               deallocate(params)
            end do
         end do
      else
         allocate(expanded(ncmd))
         do cmd_index = 1, ncmd
            call emit_entry(commands(cmd_index)%text, empty_params, expanded(cmd_index))
            if (status /= 0) return
         end do
      end if

    end subroutine expand_commands

    subroutine apply_command_options()
      if (command_name_count > 0) then
         if (list_count > 0 .or. scan_set) then
            if (command_name_count /= 1 .and. &
                command_name_count /= size(expanded)) then
               call fail_validation("'--command-name' has been specified " // &
                    integer_text(command_name_count) // ' times. It has to appear ' // &
                    'exactly once, or exactly ' // integer_text(size(expanded)) // &
                    ' times (number of benchmarks)')
               return
            end if
            do i = 1, size(expanded)
               if (command_name_count == 1) then
                  call assign_command_name(expanded(i), command_name_values(1)%s)
               else
                  call assign_command_name(expanded(i), command_name_values(i)%s)
               end if
            end do
         else
            if (command_name_count > size(expanded)) then
               call fail_validation('Too many --command-name options: Expected ' // &
                    integer_text(size(expanded)) // ' at most')
               return
            end if
            do i = 1, command_name_count
               call assign_command_name(expanded(i), command_name_values(i)%s)
            end do
         end if
      end if

      if (env_count > 0) then
         if (env_count /= 1 .and. env_count /= size(expanded)) then
            call fail_validation("The '--env' option has to be provided just once " // &
                 'or N times, where N=' // integer_text(size(expanded)) // &
                 ' is the number of benchmark commands.')
            return
         end if
         do i = 1, size(expanded)
            if (env_count == 1) then
               value = env_value_list(1)%s
            else
               value = env_value_list(i)%s
            end if
            call parse_environment_assignments(value, parsed_env, env_status, env_message)
            if (env_status /= 0) then
               call fail_validation(env_message)
               return
            end if
            substituted_env = substitute_environment_values(parsed_env, expanded(i)%parameters)
            call move_alloc(substituted_env, expanded(i)%env)
            call update_command_display(expanded(i), parsed_env)
         end do
      end if

      if (prepare_count > 0) then
         if (prepare_count /= 1 .and. prepare_count /= size(expanded)) then
            call fail_validation("The '--prepare' option has to be provided just once " // &
                 'or N times, where N=' // integer_text(size(expanded)) // &
                 ' is the number of benchmark commands.')
            return
         end if
         do i = 1, size(expanded)
            if (prepare_count == 1) then
               value = prepare_values(1)%s
            else
               value = prepare_values(i)%s
            end if
            expanded(i)%has_prepare = .true.
            expanded(i)%prepare_text = substitute_parameters(value, expanded(i)%parameters)
         end do
      end if

      if (setup_set) then
         do i = 1, size(expanded)
            expanded(i)%has_setup = .true.
            expanded(i)%setup_text = substitute_parameters(setup_arg, expanded(i)%parameters)
         end do
      end if

      if (cleanup_set) then
         do i = 1, size(expanded)
            expanded(i)%has_cleanup = .true.
            expanded(i)%cleanup_text = substitute_parameters(cleanup_arg, expanded(i)%parameters)
         end do
      end if

      if (conclude_count > 0) then
         if (conclude_count /= 1 .and. conclude_count /= size(expanded)) then
            call fail_validation("The '--conclude' option has to be provided just once " // &
                 'or N times, where N=' // integer_text(size(expanded)) // &
                 ' is the number of benchmark commands.')
            return
         end if
         do i = 1, size(expanded)
            if (conclude_count == 1) then
               value = conclude_values(1)%s
            else
               value = conclude_values(i)%s
            end if
            expanded(i)%has_conclude = .true.
            expanded(i)%conclude_text = substitute_parameters(value, expanded(i)%parameters)
         end do
      end if

      if (opts%show_output) then
         do i = 1, size(expanded)
            expanded(i)%output_policy = output_inherit
         end do
      else if (output_count > 0) then
         if (output_count /= 1 .and. output_count /= size(expanded)) then
            call fail_validation("The '--output' option has to be provided just once " // &
                 'or N times, where N=' // integer_text(size(expanded)) // &
                 ' is the number of benchmark commands.')
            return
         end if
         do i = 1, size(expanded)
            if (output_count == 1) then
               policy_index = 1
            else
               policy_index = i
            end if
            expanded(i)%output_policy = output_policies(policy_index)%kind
            if (allocated(output_policies(policy_index)%path)) then
               expanded(i)%output_path = output_policies(policy_index)%path
            end if
         end do
      end if
    end subroutine apply_command_options

    subroutine finalize_options()
      allocate(opts%prepares(prepare_count))
      do i = 1, prepare_count
         opts%prepares(i)%s = prepare_values(i)%s
      end do
      if (setup_set) then
         allocate(character(len=len(setup_arg)) :: opts%setup_value)
         opts%setup_value = setup_arg
      end if
      allocate(opts%concludes(conclude_count))
      do i = 1, conclude_count
         opts%concludes(i)%s = conclude_values(i)%s
      end do
      if (cleanup_set) then
         allocate(character(len=len(cleanup_arg)) :: opts%cleanup_value)
         opts%cleanup_value = cleanup_arg
      end if
      allocate(opts%env_values(env_count))
      do i = 1, env_count
         opts%env_values(i)%s = env_value_list(i)%s
      end do
      allocate(opts%command_names(command_name_count))
      do i = 1, command_name_count
         opts%command_names(i)%s = command_name_values(i)%s
      end do
      call move_alloc(expanded, opts%commands)
    end subroutine finalize_options

  end subroutine parse_cli

  subroutine parse_float_value(text, value, valid, reason)
    character(len=*), intent(in) :: text
    real(real64), intent(out) :: value
    logical, intent(out) :: valid
    character(len=:), allocatable, intent(out) :: reason
    character(len=:), allocatable :: lower
    integer :: i, n, p, digits_before, digits_after, exp_digits, ios
    logical :: keyword

    value = 0.0_real64
    valid = .false.
    reason = ''
    n = len(text)
    if (n == 0) then
       reason = 'cannot parse float from empty string'
       return
    end if
    lower = text
    do i = 1, n
       if (text(i:i) >= 'A' .and. text(i:i) <= 'Z') then
          lower(i:i) = achar(iachar(text(i:i)) + 32)
       end if
    end do
    p = 1
    if (text(1:1) == '+' .or. text(1:1) == '-') p = 2
    if (p > n) then
       reason = 'invalid float literal'
       return
    end if
    keyword = .false.
    if (lower(p:n) == 'inf' .or. lower(p:n) == 'infinity' .or. &
        lower(p:n) == 'nan') keyword = .true.
    if (.not. keyword) then
       digits_before = 0
       do while (p <= n)
          if (text(p:p) < '0' .or. text(p:p) > '9') exit
          digits_before = digits_before + 1
          p = p + 1
       end do
       digits_after = 0
       if (p <= n) then
          if (text(p:p) == '.') then
             p = p + 1
             do while (p <= n)
                if (text(p:p) < '0' .or. text(p:p) > '9') exit
                digits_after = digits_after + 1
                p = p + 1
             end do
          end if
       end if
       if (digits_before == 0 .and. digits_after == 0) then
          reason = 'invalid float literal'
          return
       end if
       if (p <= n) then
          if (text(p:p) /= 'e' .and. text(p:p) /= 'E') then
             reason = 'invalid float literal'
             return
          end if
          p = p + 1
          if (p <= n) then
             if (text(p:p) == '+' .or. text(p:p) == '-') p = p + 1
          end if
          exp_digits = 0
          do while (p <= n)
             if (text(p:p) < '0' .or. text(p:p) > '9') exit
             exp_digits = exp_digits + 1
             p = p + 1
          end do
          if (exp_digits == 0) then
             reason = 'invalid float literal'
             return
          end if
       end if
       if (p <= n) then
          reason = 'invalid float literal'
          return
       end if
    end if
    read(text, *, iostat=ios) value
    if (ios /= 0) then
       reason = 'invalid float literal'
       return
    end if
    valid = .true.
  end subroutine parse_float_value

  subroutine parse_failure_codes(text, codes, valid, reason)
    character(len=*), intent(in) :: text
    integer, allocatable, intent(out) :: codes(:)
    logical, intent(out) :: valid
    character(len=:), allocatable, intent(out) :: reason
    type(string_t), allocatable :: parts(:)
    character(len=:), allocatable :: item
    integer :: i, j, p, start_pos, n, count, digit
    integer(int64) :: acc, sign_value
    logical :: negative

    valid = .false.
    reason = ''
    allocate(codes(0))
    n = len(text)
    count = 0
    allocate(parts(max(n + 1, 1)))
    start_pos = 1
    do i = 1, n
       if (text(i:i) == ',') then
          item = text(start_pos:i - 1)
          call trim_whitespace(item)
          count = count + 1
          parts(count)%s = item
          start_pos = i + 1
       end if
    end do
    if (start_pos <= n) then
       item = text(start_pos:n)
    else
       item = ''
    end if
    call trim_whitespace(item)
    count = count + 1
    parts(count)%s = item
    deallocate(codes)
    allocate(codes(count))
    do p = 1, count
       item = parts(p)%s
       if (len(item) == 0) then
          reason = 'cannot parse integer from empty string'
          deallocate(codes)
          allocate(codes(0))
          return
       end if
       j = 1
       negative = .false.
       if (item(1:1) == '-' .or. item(1:1) == '+') then
          negative = item(1:1) == '-'
          j = 2
       end if
       if (j > len(item)) then
          reason = 'invalid digit found in string'
          deallocate(codes)
          allocate(codes(0))
          return
       end if
       acc = 0_int64
       do while (j <= len(item))
          if (item(j:j) < '0' .or. item(j:j) > '9') then
             reason = 'invalid digit found in string'
             deallocate(codes)
             allocate(codes(0))
             return
          end if
          digit = iachar(item(j:j)) - iachar('0')
          acc = acc * 10_int64 + int(digit, int64)
          if (negative) then
             if (acc > 2147483648_int64) then
                reason = 'number too small to fit in target type'
                deallocate(codes)
                allocate(codes(0))
                return
             end if
          else
             if (acc > 2147483647_int64) then
                reason = 'number too large to fit in target type'
                deallocate(codes)
                allocate(codes(0))
                return
             end if
          end if
          j = j + 1
       end do
       if (negative) then
          sign_value = -acc
       else
          sign_value = acc
       end if
       codes(p) = int(sign_value)
    end do
    valid = .true.
  end subroutine parse_failure_codes

  pure subroutine trim_whitespace(text)
    character(len=:), allocatable, intent(inout) :: text
    integer :: first, last
    character(len=1) :: c

    first = 1
    last = len(text)
    do while (first <= last)
       c = text(first:first)
       if (c == ' ' .or. c == achar(9) .or. c == achar(10) .or. &
           c == achar(11) .or. c == achar(12) .or. c == achar(13)) then
          first = first + 1
       else
          exit
       end if
    end do
    do while (last >= first)
       c = text(last:last)
       if (c == ' ' .or. c == achar(9) .or. c == achar(10) .or. &
           c == achar(11) .or. c == achar(12) .or. c == achar(13)) then
          last = last - 1
       else
          exit
       end if
    end do
    if (first > last) then
       text = ''
    else
       text = text(first:last)
    end if
  end subroutine trim_whitespace

  subroutine parse_integer(text, value, ios)
    character(len=*), intent(in) :: text
    integer, intent(out) :: value
    integer, intent(out) :: ios
    integer(int64) :: acc, limit
    integer :: i, n, sign, digit

    value = 0
    ios = 1
    n = len(text)
    if (n == 0) return

    i = 1
    sign = 1
    if (text(1:1) == '+') then
       i = 2
    else if (text(1:1) == '-') then
       sign = -1
       i = 2
    end if
    if (i > n) return

    acc = 0_int64
    limit = 2147483647_int64
    if (sign < 0) limit = limit + 1_int64
    do while (i <= n)
       if (text(i:i) < '0' .or. text(i:i) > '9') return
       digit = iachar(text(i:i)) - iachar('0')
       if (acc > (limit - int(digit, int64)) / 10_int64) return
       acc = acc * 10_int64 + int(digit, int64)
       i = i + 1
    end do
    acc = acc * int(sign, int64)
    if (acc < -2147483648_int64 .or. acc > 2147483647_int64) return
    value = int(acc)
    ios = 0
  end subroutine parse_integer

  function usage_text() result(text)
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)
    character(len=3), parameter :: ell = char(226) // char(128) // char(166)

    ! This help lists only accepted options. --min-benchmarking-time and
    ! --debug-mode remain hidden.

    text = 'A command-line benchmarking tool.' // nl // nl // &
         'Usage: hyperfart [OPTIONS] <command>...' // nl // nl // &
         'Arguments:' // nl // &
         '  <command>...' // nl // &
         '          The command to benchmark. This can be the name of an executable, a command' // nl // &
         '          line like "grep -i todo" or a shell command like "sleep 0.5 && echo test".' // nl // &
         '          The latter requires a shell, which can be enabled via ''-S'' or' // nl // &
         '          ''--shell=...''. If multiple commands are given, hyperfart will show a' // nl // &
         '          comparison with the first command as the reference.' // nl // nl // &
         'Options:' // nl // &
         '      --metrics <PRESET|METRIC[:UNIT],' // ell // '>' // nl // &
         '          Performance metrics to measure, in order.' // nl // nl // &
         '          This is either a preset name, or a comma-separated list of metrics with' // nl // &
         '          optional units. CSV exports all selected metrics; markup exports use the' // nl // &
         '          first metric. JSON always includes all collected metrics.' // nl // nl // &
         '          Presets (use one on its own):' // nl // &
         '            default  Wall-clock time and peak RSS' // nl // &
         '            time     Wall-clock, CPU, user, and system time' // nl // &
         '            all      All available metrics' // nl // nl // &
         '          Presets use automatic units.' // nl // nl // &
         '          Metrics and optional units:' // nl // &
         '            Time: time_wall_clock, time_cpu, time_user, time_system' // nl // &
         '              Units: ns, us, ms, s, min, h' // nl // &
         '            Memory: memory_peak_resident' // nl // &
         '              Units: B, kB, MB, GB, TB, KiB, MiB, GiB, TiB' // nl // &
         '            Counters: cpu_cycles, instructions, cache_references,' // nl // &
         '              cache_misses, branch_misses' // nl // &
         '              Units: count, k (thousand), M (million), B (billion)' // nl // nl // &
         '          Examples:' // nl // &
         '            --metrics time_cpu,time_user' // nl // &
         '            --metrics memory_peak_resident:MiB,time_wall_clock:ms' // nl // &
         '            --metrics time' // nl // &
         '  -w, --warmup <NUM>' // nl // &
         '          Perform NUM warmup runs before the actual benchmark. This can be used to' // nl // &
         '          fill (disk) caches for I/O-heavy programs.' // nl // &
         '  -m, --min-runs <NUM>' // nl // &
         '          Perform at least NUM runs for each command (default: 10).' // nl // &
         '  -M, --max-runs <NUM>' // nl // &
         '          Perform at most NUM runs for each command. By default, there is no limit.' // nl // &
         '  -r, --runs <NUM>' // nl // &
         '          Perform exactly NUM runs for each command. If this option is not specified,' // nl // &
         '          hyperfart automatically determines the number of runs.' // nl // &
         '      --env <ASSIGNMENTS>' // nl // &
         '          Set environment variables for benchmark commands and their respective' // nl // &
         '          setup, prepare, conclude, and cleanup commands. Assignments are' // nl // &
         '          space-separated and support shell-style quoting, but no shell expansion:' // nl // nl // &
         '            hyperfart \' // nl // &
         '              --env ''OMP_NUM_THREADS=8 CFLAGS="-O3 -march=native"'' \' // nl // &
         '              ''my_command''' // nl // nl // &
         '          Specify once for all commands or once per benchmark command:' // nl // nl // &
         '            hyperfart \' // nl // &
         '              --env ''OMP_NUM_THREADS=8'' ''./benchmark-cpp'' \' // nl // &
         '              --env ''RAYON_NUM_THREADS=8'' ''./benchmark-rust''' // nl // nl // &
         '          Use an empty --env='''' for no overrides. Values can contain parameter' // nl // &
         '          placeholders. For example, the following benchmarks ''my_command'' with' // nl // &
         '          OMP_NUM_THREADS ranging from 1 to 8:' // nl // nl // &
         '            hyperfart -P threads 1 8 \' // nl // &
         '              --env ''OMP_NUM_THREADS={threads}'' ''my_command''' // nl // &
         '  -s, --setup <CMD>' // nl // &
         '          Execute CMD before each set of benchmark runs. This is useful for' // nl // &
         '          compiling your software with the provided parameters, or to do any other' // nl // &
         '          work that should happen once before a series of benchmark runs, not every' // nl // &
         '          time as would happen with the --prepare option.' // nl // &
         '  -p, --prepare <CMD>' // nl // &
         '          Execute CMD before each benchmark run. This is useful for clearing disk' // nl // &
         '          caches, for example. The --prepare option can be specified once for all' // nl // &
         '          commands or multiple times, once for each command.' // nl // &
         '  -C, --conclude <CMD>' // nl // &
         '          Execute CMD after each benchmark run. This is useful for killing' // nl // &
         '          long-running processes started (e.g. a web server started in --prepare).' // nl // &
         '          The --conclude option can be specified once for all commands or multiple' // nl // &
         '          times, once for each command.' // nl // &
         '  -c, --cleanup <CMD>' // nl // &
         '          Execute CMD after the completion of all benchmarking runs for each' // nl // &
         '          individual command to be benchmarked. This is useful if the commands to' // nl // &
         '          be benchmarked produce artifacts that need to be cleaned up.' // nl // &
         '  -P, --parameter-scan <VAR> <MIN> <MAX>' // nl // &
         '          Perform benchmark runs for each value in the range MIN..MAX. Replaces the' // nl // &
         '          string ''{VAR}'' in each command by the current parameter value.' // nl // &
         '  -D, --parameter-step-size <DELTA>' // nl // &
         '          This argument requires --parameter-scan to be specified as well.' // nl // &
         '          Traverse the range MIN..MAX in steps of DELTA, which must be positive.' // nl // &
         '  -L, --parameter-list <VAR> <VALUES>' // nl // &
         '          Perform benchmark runs for each value in the comma-separated list VALUES.' // nl // &
         '          Replaces the string ''{VAR}'' in each command by the current parameter' // nl // &
         '          value. The option can be specified multiple times to run benchmarks for' // nl // &
         '          all possible parameter combinations.' // nl // &
         '      --shell <SHELL>' // nl // &
         '          Set the shell to use for executing benchmarked commands, including warmup' // nl // &
         '          runs (default: none). This can be the name or the path to the shell' // nl // &
         '          executable, or a full command line like "bash --norc". It can also be set' // nl // &
         '          to "default" to explicitly select the platform shell or "none" to disable' // nl // &
         '          the shell. Setup, prepare, conclude, and cleanup commands always use a' // nl // &
         '          shell: the selected shell, or the platform shell when this option is' // nl // &
         '          omitted or set to "none".' // nl // &
         '  -S' // nl // &
         '          An alias for ''--shell=default'' (sh on Unix).' // nl // &
         '  -N' // nl // &
         '          An alias for ''--shell=none''.' // nl // &
         '  -i, --ignore-failure[=<MODE>]' // nl // &
         '          Ignore failures of the benchmarked programs. Without a value or with' // nl // &
         '          ''all-non-zero'', all non-zero exit codes are ignored. You can also provide' // nl // &
         '          a comma-separated list of exit codes to ignore (e.g., --ignore-failure=1,2).' // nl // &
         '      --style <TYPE>' // nl // &
         '          Set output style type (default: auto). Set this to ''basic'' to disable' // nl // &
         '          output coloring and interactive elements. Set it to ''full'' to enable' // nl // &
         '          all effects even if no interactive terminal was detected. Set this to' // nl // &
         '          ''nocolor'' to keep the interactive output without any colors. Set this' // nl // &
         '          to ''color'' to keep the colors without any interactive output. Set this' // nl // &
         '          to ''none'' to disable all the output of the tool.' // nl // &
         '      --export-asciidoc <FILE>' // nl // &
         '          Export the primary metric summary statistics as an AsciiDoc table to' // nl // &
         '          the given FILE. The unit can be set with --metrics METRIC:UNIT.' // nl // &
         '      --export-csv <FILE>' // nl // &
         '          Export summary statistics for all selected metrics as CSV to the given' // nl // &
         '          FILE. Column names are prefixed with the metric name. Use the explicitly' // nl // &
         '          selected units, or base units when unspecified.' // nl // &
         '      --export-json <FILE>' // nl // &
         '          Export all collected metrics and individual runs as JSON to the given FILE.' // nl // &
         '          Values always use base units (seconds, bytes, counts).' // nl // &
         '      --export-markdown <FILE>' // nl // &
         '          Export the primary metric summary statistics as a Markdown table to the' // nl // &
         '          given FILE. The unit can be set with --metrics METRIC:UNIT.' // nl // &
         '      --export-orgmode <FILE>' // nl // &
         '          Export the primary metric summary statistics as an Emacs org-mode' // nl // &
         '          table to the given FILE. The unit can be set with --metrics' // nl // &
         '          METRIC:UNIT.' // nl // &
         '      --show-output' // nl // &
         '          Print the stdout and stderr of the benchmark instead of suppressing it.' // nl // &
         '          This will increase the time it takes for benchmarks to run, so it should' // nl // &
         '          only be used for debugging purposes or when trying to benchmark output' // nl // &
         '          speed.' // nl // &
         '      --output <WHERE>' // nl // &
         '          Control where the output of the benchmark is redirected. Note that' // nl // &
         '          some programs like ''grep'' detect when standard output is /dev/null and' // nl // &
         '          apply certain optimizations. To avoid that, consider using' // nl // &
         '          ''--output=pipe''.' // nl // nl // &
         '          <WHERE> can be:' // nl // nl // &
         '            null:     Redirect output to /dev/null (the default).' // nl // nl // &
         '            pipe:     Feed the output through a pipe before discarding it.' // nl // nl // &
         '            inherit:  Don''t redirect the output at all (same as ''--show-output'').' // nl // nl // &
         '            <FILE>:   Write the output to the given file.' // nl // nl // &
         '          This option can be specified once for all commands or multiple times, once' // nl // &
         '          for each command. Note: If you want to log the output of each and every' // nl // &
         '          iteration, you can use a shell redirection and the' // nl // &
         '          ''$HYPERFINE_ITERATION'' environment variable:' // nl // &
         '              hyperfart -S ''my-command > output-${HYPERFINE_ITERATION}.log''' // nl // &
         '      --input <WHERE>' // nl // &
         '          Control where the input of the benchmark comes from.' // nl // nl // &
         '          <WHERE> can be:' // nl // nl // &
         '            null:     Read from /dev/null (the default).' // nl // nl // &
         '            <FILE>:   Read the input from the given file.' // nl // &
         '  -n, --command-name <NAME>' // nl // &
         '          Give a meaningful name to a command. This can be specified multiple times' // nl // &
         '          if several commands are benchmarked.' // nl // &
         '  -h, --help' // nl // &
         '          Print help' // nl // &
         '  -V, --version' // nl // &
         '          Print version' // nl
  end function usage_text

end module cli_mod
