module cli_mod
  use, intrinsic :: iso_fortran_env, only: int64, real64
  use tokenizer_mod, only: string_t, tokenize
  use parameters_mod, only: parameter_value_t, split_parameter_list, &
       substitute_parameters, parameter_unused_suffix, duplicate_parameter_names, &
       generate_integer_range, generate_decimal_range
  use environment_mod, only: env_assignment_t, parse_environment_assignments, &
       substitute_environment_values
  use metrics_mod, only: metric_wall_clock, metric_memory_peak_resident, &
       metric_selection_t, parse_metrics_selection
  implicit none
  private
  public :: command_t, cli_options_t, parse_cli, parse_integer, usage_text, &
            clamp_adjusted_time, failure_mode_raise, failure_mode_all_nonzero, &
            failure_mode_codes

  integer, parameter :: failure_mode_raise = 0
  integer, parameter :: failure_mode_all_nonzero = 1
  integer, parameter :: failure_mode_codes = 2

  type :: command_t
    character(len=:), allocatable :: text
    character(len=:), allocatable :: template
    character(len=:), allocatable :: name
    character(len=:), allocatable :: display_text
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
  end type command_t

  type :: cli_options_t
    integer :: runs = 10
    integer :: warmup = 0
    logical :: show_help = .false.
    logical :: show_version = .false.
    character(len=:), allocatable :: export_json
    character(len=:), allocatable :: export_csv
    character(len=:), allocatable :: export_markdown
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

  subroutine parse_cli(args, opts, status, message)
    type(string_t), intent(in) :: args(:)
    type(cli_options_t), intent(out) :: opts
    integer, intent(out) :: status
    character(len=:), allocatable, intent(out) :: message

    type(command_t), allocatable :: commands(:)
    type(command_t), allocatable :: expanded(:)
    type(string_t), allocatable :: prepare_values(:)
    type(string_t), allocatable :: conclude_values(:)
    type(string_t), allocatable :: env_value_list(:)
    type(string_t), allocatable :: range_values(:)
    type(string_t), allocatable :: names(:)
    type(string_t), allocatable :: command_name_values(:)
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
    integer :: i, nargs, ncmd, n, ios
    integer :: shell_selectors, prepare_count, list_count, env_count
    integer :: conclude_count, command_name_count
    integer :: scan_status, env_status, ios1, ios2, ios3, imin, imax, istep
    integer :: total, entry_index, cmd_index, list_index, value_index, list_j, d
    logical :: scan_set, step_set, advanced, failure_set, codes_ok
    logical :: setup_set, cleanup_set, metrics_set
    integer :: metrics_status

    status = 0
    message = ''
    opts%runs = 10
    opts%warmup = 0
    opts%show_help = .false.
    opts%show_version = .false.
    opts%shell_mode = .false.
    opts%shell_explicit = .false.
    opts%failure_mode = failure_mode_raise
    opts%show_output = .false.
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
    scan_set = .false.
    step_set = .false.
    failure_set = .false.
    setup_set = .false.
    cleanup_set = .false.
    metrics_set = .false.
    setup_arg = ''
    cleanup_arg = ''
    scan_name = ''
    scan_min = ''
    scan_max = ''

    nargs = size(args)
    allocate(commands(max(nargs, 1)))
    allocate(prepare_values(max(nargs, 1)))
    allocate(conclude_values(max(nargs, 1)))
    allocate(env_value_list(max(nargs, 1)))
    allocate(command_name_values(max(nargs, 1)))
    allocate(list_defs(max(nargs, 1)))
    ncmd = 0

    i = 1
    do while (i <= nargs)
       arg = args(i)%s
       if (arg == '-r' .or. arg == '--runs') then
          i = i + 1
          if (i > nargs) then
             call fail_usage('option ' // arg // ' requires a value')
             return
          end if
          value = args(i)%s
          call parse_integer(value, n, ios)
          if (ios /= 0) then
             call fail_usage('invalid value for ' // arg // ': ' // value)
             return
          end if
          if (n < 1) then
             call fail_usage('runs must be at least 1')
             return
          end if
          opts%runs = n
       else if (starts_with(arg, '--runs=')) then
          value = option_value(arg, '--runs=')
          call parse_integer(value, n, ios)
          if (ios /= 0) then
             call fail_usage('invalid value for --runs: ' // value)
             return
          end if
          if (n < 1) then
             call fail_usage('runs must be at least 1')
             return
          end if
          opts%runs = n
       else if (arg == '-w' .or. arg == '--warmup') then
          i = i + 1
          if (i > nargs) then
             call fail_usage('option ' // arg // ' requires a value')
             return
          end if
          value = args(i)%s
          call parse_integer(value, n, ios)
          if (ios /= 0) then
             call fail_usage('invalid value for ' // arg // ': ' // value)
             return
          end if
          if (n < 0) then
             call fail_usage('warmup must be non-negative')
             return
          end if
          opts%warmup = n
       else if (starts_with(arg, '--warmup=')) then
          value = option_value(arg, '--warmup=')
          call parse_integer(value, n, ios)
          if (ios /= 0) then
             call fail_usage('invalid value for --warmup: ' // value)
             return
          end if
          if (n < 0) then
             call fail_usage('warmup must be non-negative')
             return
          end if
          opts%warmup = n
       else if (arg == '--help') then
          opts%show_help = .true.
       else if (arg == '--version') then
          opts%show_version = .true.
       else if (arg == '--export-json' .or. arg == '--export-csv' .or. &
                arg == '--export-markdown') then
          i = i + 1
          if (i > nargs) then
             call fail_usage('option ' // arg // ' requires a value')
             return
          end if
          value = args(i)%s
          if (len(value) == 0) then
             call fail_usage('option ' // arg // ' requires a non-empty value')
             return
          end if
          if (value == '-') then
             call fail_usage('option ' // arg // ' cannot write to standard output')
             return
          end if
          if (arg == '--export-json') then
             if (allocated(opts%export_json)) then
                call fail_usage('option ' // arg // ' was specified more than once')
                return
             end if
             allocate(character(len=len(value)) :: opts%export_json)
             opts%export_json = value
          else if (arg == '--export-csv') then
             if (allocated(opts%export_csv)) then
                call fail_usage('option ' // arg // ' was specified more than once')
                return
             end if
             allocate(character(len=len(value)) :: opts%export_csv)
             opts%export_csv = value
          else
             if (allocated(opts%export_markdown)) then
                call fail_usage('option ' // arg // ' was specified more than once')
                return
             end if
             allocate(character(len=len(value)) :: opts%export_markdown)
             opts%export_markdown = value
          end if
       else if (starts_with(arg, '--export-json=') .or. &
                starts_with(arg, '--export-csv=') .or. &
                starts_with(arg, '--export-markdown=')) then
          if (starts_with(arg, '--export-json=')) then
             option_name = '--export-json'
             value = option_value(arg, '--export-json=')
          else if (starts_with(arg, '--export-csv=')) then
             option_name = '--export-csv'
             value = option_value(arg, '--export-csv=')
          else
             option_name = '--export-markdown'
             value = option_value(arg, '--export-markdown=')
          end if
          if (len(value) == 0) then
             call fail_usage('option ' // option_name // ' requires a non-empty value')
             return
          end if
          if (value == '-') then
             call fail_usage('option ' // option_name // ' cannot write to standard output')
             return
          end if
          if (option_name == '--export-json') then
             if (allocated(opts%export_json)) then
                call fail_usage('option ' // option_name // ' was specified more than once')
                return
             end if
             allocate(character(len=len(value)) :: opts%export_json)
             opts%export_json = value
          else if (option_name == '--export-csv') then
             if (allocated(opts%export_csv)) then
                call fail_usage('option ' // option_name // ' was specified more than once')
                return
             end if
             allocate(character(len=len(value)) :: opts%export_csv)
             opts%export_csv = value
          else
             if (allocated(opts%export_markdown)) then
                call fail_usage('option ' // option_name // ' was specified more than once')
                return
             end if
             allocate(character(len=len(value)) :: opts%export_markdown)
             opts%export_markdown = value
          end if
       else if (arg == '-p' .or. arg == '--prepare') then
          i = i + 1
          if (i > nargs) then
             call fail_usage('option ' // arg // ' requires a value')
             return
          end if
          value = args(i)%s
          if (len(value) == 0) then
             call fail_usage('option ' // arg // ' requires a non-empty value')
             return
          end if
          prepare_count = prepare_count + 1
          prepare_values(prepare_count)%s = value
       else if (starts_with(arg, '--prepare=')) then
          value = option_value(arg, '--prepare=')
          if (len(value) == 0) then
             call fail_usage('option --prepare requires a non-empty value')
             return
          end if
          prepare_count = prepare_count + 1
          prepare_values(prepare_count)%s = value
       else if (arg == '-s' .or. arg == '--setup') then
          if (setup_set) then
             call fail_usage('option ' // arg // ' was specified more than once')
             return
          end if
          i = i + 1
          if (i > nargs) then
             call fail_usage('option ' // arg // ' requires a value')
             return
          end if
          value = args(i)%s
          if (len(value) == 0) then
             call fail_usage('option ' // arg // ' requires a non-empty value')
             return
          end if
          setup_set = .true.
          setup_arg = value
       else if (starts_with(arg, '--setup=')) then
          if (setup_set) then
             call fail_usage('option --setup was specified more than once')
             return
          end if
          value = option_value(arg, '--setup=')
          if (len(value) == 0) then
             call fail_usage('option --setup requires a non-empty value')
             return
          end if
          setup_set = .true.
          setup_arg = value
       else if (arg == '-C' .or. arg == '--conclude') then
          i = i + 1
          if (i > nargs) then
             call fail_usage('option ' // arg // ' requires a value')
             return
          end if
          value = args(i)%s
          if (len(value) == 0) then
             call fail_usage('option ' // arg // ' requires a non-empty value')
             return
          end if
          conclude_count = conclude_count + 1
          conclude_values(conclude_count)%s = value
       else if (starts_with(arg, '--conclude=')) then
          value = option_value(arg, '--conclude=')
          if (len(value) == 0) then
             call fail_usage('option --conclude requires a non-empty value')
             return
          end if
          conclude_count = conclude_count + 1
          conclude_values(conclude_count)%s = value
       else if (arg == '-c' .or. arg == '--cleanup') then
          if (cleanup_set) then
             call fail_usage('option ' // arg // ' was specified more than once')
             return
          end if
          i = i + 1
          if (i > nargs) then
             call fail_usage('option ' // arg // ' requires a value')
             return
          end if
          value = args(i)%s
          if (len(value) == 0) then
             call fail_usage('option ' // arg // ' requires a non-empty value')
             return
          end if
          cleanup_set = .true.
          cleanup_arg = value
       else if (starts_with(arg, '--cleanup=')) then
          if (cleanup_set) then
             call fail_usage('option --cleanup was specified more than once')
             return
          end if
          value = option_value(arg, '--cleanup=')
          if (len(value) == 0) then
             call fail_usage('option --cleanup requires a non-empty value')
             return
          end if
          cleanup_set = .true.
          cleanup_arg = value
       else if (arg == '--env') then
          i = i + 1
          if (i > nargs) then
             call fail_usage('option --env requires a value')
             return
          end if
          value = args(i)%s
          call parse_environment_assignments(value, parsed_env, env_status, env_message)
          if (env_status /= 0) then
             call fail_usage('invalid --env value: ' // env_message)
             return
          end if
          env_count = env_count + 1
          env_value_list(env_count)%s = value
       else if (starts_with(arg, '--env=')) then
          value = option_value(arg, '--env=')
          call parse_environment_assignments(value, parsed_env, env_status, env_message)
          if (env_status /= 0) then
             call fail_usage('invalid --env value: ' // env_message)
             return
          end if
          env_count = env_count + 1
          env_value_list(env_count)%s = value
       else if (arg == '-n' .or. arg == '--command-name') then
          i = i + 1
          if (i > nargs) then
             call fail_usage('option ' // arg // ' requires a value')
             return
          end if
          command_name_count = command_name_count + 1
          command_name_values(command_name_count)%s = args(i)%s
       else if (starts_with(arg, '--command-name=')) then
          value = option_value(arg, '--command-name=')
          command_name_count = command_name_count + 1
          command_name_values(command_name_count)%s = value
       else if (arg == '-i' .or. arg == '--ignore-failure') then
          if (failure_set) then
             call fail_usage('option ' // arg // ' was specified more than once')
             return
          end if
          failure_set = .true.
          opts%failure_mode = failure_mode_all_nonzero
       else if (starts_with(arg, '--ignore-failure=')) then
          if (failure_set) then
             call fail_usage('option --ignore-failure was specified more than once')
             return
          end if
          failure_set = .true.
          if (len(arg) > len('--ignore-failure=')) then
             value = arg(len('--ignore-failure=') + 1:)
          else
             value = ''
          end if
          if (value == 'all-non-zero') then
             opts%failure_mode = failure_mode_all_nonzero
          else
             call parse_failure_codes(value, opts%failure_codes, codes_ok)
             if (.not. codes_ok) then
                call fail_usage('invalid value for --ignore-failure: ' // value)
                return
             end if
             opts%failure_mode = failure_mode_codes
          end if
       else if (starts_with(arg, '-i=')) then
          if (failure_set) then
             call fail_usage('option -i was specified more than once')
             return
          end if
          failure_set = .true.
          if (len(arg) > len('-i=')) then
             value = arg(len('-i=') + 1:)
          else
             value = ''
          end if
          if (value == 'all-non-zero') then
             opts%failure_mode = failure_mode_all_nonzero
          else
             call parse_failure_codes(value, opts%failure_codes, codes_ok)
             if (.not. codes_ok) then
                call fail_usage('invalid value for -i: ' // value)
                return
             end if
             opts%failure_mode = failure_mode_codes
          end if
       else if (arg == '--show-output') then
          opts%show_output = .true.
       else if (arg == '--metrics') then
          if (metrics_set) then
             call fail_usage('option --metrics was specified more than once')
             return
          end if
          i = i + 1
          if (i > nargs) then
             call fail_usage('option ' // arg // ' requires a value')
             return
          end if
          metrics_set = .true.
          call parse_metrics_selection(args(i)%s, opts%metric_selection, &
                                       metrics_status, metrics_message)
          if (metrics_status /= 0) then
             call fail_usage('invalid --metrics value: ' // metrics_message)
             return
          end if
       else if (starts_with(arg, '--metrics=')) then
          if (metrics_set) then
             call fail_usage('option --metrics was specified more than once')
             return
          end if
          metrics_set = .true.
          if (len(arg) > len('--metrics=')) then
             value = arg(len('--metrics=') + 1:)
          else
             value = ''
          end if
          call parse_metrics_selection(value, opts%metric_selection, &
                                       metrics_status, metrics_message)
          if (metrics_status /= 0) then
             call fail_usage('invalid --metrics value: ' // metrics_message)
             return
          end if
       else if (arg == '-P' .or. arg == '--parameter-scan') then
          if (scan_set) then
             call fail_usage('option ' // arg // ' was specified more than once')
             return
          end if
          if (list_count > 0) then
             call fail_usage('option ' // arg // ' conflicts with --parameter-list')
             return
          end if
          if (i + 3 > nargs) then
             call fail_usage('option ' // arg // ' requires three values')
             return
          end if
          scan_name = args(i + 1)%s
          scan_min = args(i + 2)%s
          scan_max = args(i + 3)%s
          if (len(scan_name) == 0) then
             call fail_usage('parameter name must not be empty')
             return
          end if
          scan_set = .true.
          i = i + 3
       else if (arg == '-D' .or. arg == '--parameter-step-size') then
          if (step_set) then
             call fail_usage('option ' // arg // ' was specified more than once')
             return
          end if
          if (list_count > 0) then
             call fail_usage('option ' // arg // ' conflicts with --parameter-list')
             return
          end if
          i = i + 1
          if (i > nargs) then
             call fail_usage('option ' // arg // ' requires a value')
             return
          end if
          scan_step = args(i)%s
          if (len(scan_step) == 0) then
             call fail_usage('option ' // arg // ' requires a non-empty value')
             return
          end if
          step_set = .true.
       else if (arg == '-L' .or. arg == '--parameter-list') then
          if (scan_set) then
             call fail_usage('option ' // arg // ' conflicts with --parameter-scan')
             return
          end if
          if (step_set) then
             call fail_usage('option ' // arg // ' conflicts with --parameter-step-size')
             return
          end if
          if (i + 2 > nargs) then
             call fail_usage('option ' // arg // ' requires two values')
             return
          end if
          if (len(args(i + 1)%s) == 0) then
             call fail_usage('parameter name must not be empty')
             return
          end if
          list_count = list_count + 1
          list_defs(list_count)%name = args(i + 1)%s
          list_defs(list_count)%values_text = args(i + 2)%s
          i = i + 2
       else if (arg == '-S') then
          if (shell_selectors > 0) then
             call fail_usage('conflicting shell option: ' // arg)
             return
          end if
          shell_selectors = 1
          call select_shell_value('default')
          if (status /= 0) return
          opts%shell_explicit = .true.
       else if (arg == '-N') then
          if (shell_selectors > 0) then
             call fail_usage('conflicting shell option: ' // arg)
             return
          end if
          shell_selectors = 1
          call select_shell_value('none')
          if (status /= 0) return
          opts%shell_explicit = .true.
       else if (arg == '--shell') then
          if (shell_selectors > 0) then
             call fail_usage('conflicting shell option: ' // arg)
             return
          end if
          i = i + 1
          if (i > nargs) then
             call fail_usage('option ' // arg // ' requires a value')
             return
          end if
          call select_shell_value(args(i)%s)
          if (status /= 0) return
          shell_selectors = shell_selectors + 1
          opts%shell_explicit = .true.
       else if (starts_with(arg, '--shell=')) then
          if (shell_selectors > 0) then
             call fail_usage('conflicting shell option: --shell')
             return
          end if
          if (len(arg) == 8) then
             value = ''
          else
             value = arg(9:)
          end if
          call select_shell_value(value)
          if (status /= 0) return
          shell_selectors = shell_selectors + 1
          opts%shell_explicit = .true.
       else if (len(arg) >= 1) then
          if (arg(1:1) == '-') then
             call fail_usage('unknown option: ' // arg)
             return
          end if
          ncmd = ncmd + 1
          commands(ncmd)%text = arg
       else
          ncmd = ncmd + 1
          commands(ncmd)%text = arg
       end if
       i = i + 1
    end do

    if (list_count > 0 .and. scan_set) then
       call fail_usage('option --parameter-list conflicts with --parameter-scan')
       return
    end if
    if (list_count > 0 .and. step_set) then
       call fail_usage('option --parameter-list conflicts with --parameter-step-size')
       return
    end if
    if (step_set .and. .not. scan_set) then
       call fail_usage('option --parameter-step-size requires --parameter-scan')
       return
    end if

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
          call fail_usage('Duplicate parameter names: ' // duplicate_text)
          return
       end if
    end if

    if (.not. opts%show_help .and. .not. opts%show_version) then
       if (ncmd == 0) then
          call fail_usage('no command specified')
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
             call fail_usage('parameter expansion is too large')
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
          if (.not. step_set) then
             call fail_usage('decimal parameter scan requires --parameter-step-size')
             return
          end if
          call generate_decimal_range(scan_min, scan_max, scan_step, range_values, &
                                      scan_status, range_message)
       end if
       if (scan_status /= 0) then
          call fail_usage(range_message)
          return
       end if
       if (ncmd > huge(total) / size(range_values)) then
          call fail_usage('parameter expansion is too large')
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

    if (command_name_count > 0) then
       if (list_count > 0 .or. scan_set) then
          if (command_name_count /= 1 .and. &
              command_name_count /= size(expanded)) then
             call fail_usage('number of --command-name values must be 1 or equal the number of benchmark commands')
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
             call fail_usage('too many --command-name values for the number of benchmark commands')
             return
          end if
          do i = 1, command_name_count
             call assign_command_name(expanded(i), command_name_values(i)%s)
          end do
       end if
    end if

    if (prepare_count > 0) then
       if (prepare_count /= 1 .and. prepare_count /= size(expanded)) then
          call fail_usage('number of --prepare values must be 1 or equal the number of benchmark commands')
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
          call fail_usage('number of --conclude values must be 1 or equal the number of benchmark commands')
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

    if (env_count > 0) then
       if (env_count /= 1 .and. env_count /= size(expanded)) then
          call fail_usage('number of --env values must be 1 or equal the number of benchmark commands')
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
             call fail_usage('invalid --env value: ' // env_message)
             return
          end if
          substituted_env = substitute_environment_values(parsed_env, expanded(i)%parameters)
          call move_alloc(substituted_env, expanded(i)%env)
       end do
    end if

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

  contains

    subroutine fail_usage(err_message)
      character(len=*), intent(in) :: err_message
      status = 2
      message = err_message
    end subroutine fail_usage

    subroutine assign_command_name(target, raw_name)
      type(command_t), intent(inout) :: target
      character(len=*), intent(in) :: raw_name
      character(len=:), allocatable :: substituted, suffix

      substituted = substitute_parameters(raw_name, target%parameters)
      target%name = substituted
      suffix = parameter_unused_suffix(target%template, target%parameters)
      target%display_text = substituted // suffix
    end subroutine assign_command_name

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
      target%display_text = substituted // suffix
      target%has_prepare = .false.
      target%has_setup = .false.
      target%has_conclude = .false.
      target%has_cleanup = .false.
      allocate(target%env(0))
      if (opts%shell_mode) then
         if (is_blank(substituted)) then
            call fail_usage('empty command: ' // substituted)
            return
         end if
      else
         call tokenize(substituted, sub_tokens, tok_status, token_msg)
         if (tok_status /= 0) then
            call fail_usage(token_msg // ': ' // substituted)
            return
         end if
         if (size(sub_tokens) == 0) then
            call fail_usage('empty command: ' // substituted)
            return
         end if
         call move_alloc(sub_tokens, target%argv)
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
         call fail_usage('empty shell command: ' // shell_value)
         return
      end if
      allocate(parts(0))
      call tokenize(shell_value, parts, split_status, split_message)
      if (split_status /= 0) then
         call fail_usage(split_message // ': ' // shell_value)
         return
      end if
      if (size(parts) == 0) then
         call fail_usage('empty shell command: ' // shell_value)
         return
      end if
      if (len(parts(1)%s) == 0) then
         call fail_usage('shell command begins with an empty argument: ' // shell_value)
         return
      end if
      allocate(opts%shell_argv(size(parts)))
      do j = 1, size(parts)
         opts%shell_argv(j)%s = parts(j)%s
      end do
      opts%shell_mode = .true.
    end subroutine select_shell_value

  end subroutine parse_cli

  subroutine parse_failure_codes(text, codes, valid)
    character(len=*), intent(in) :: text
    integer, allocatable, intent(out) :: codes(:)
    logical, intent(out) :: valid
    integer :: i, j, n, count, start, value, digit

    valid = .false.
    allocate(codes(0))
    n = len(text)
    if (n == 0) return
    count = 1
    start = 1
    do i = 1, n
       if (text(i:i) == ',') then
          if (i == start) return
          count = count + 1
          start = i + 1
       else if (text(i:i) < '0' .or. text(i:i) > '9') then
          return
       end if
    end do
    if (start > n) return
    deallocate(codes)
    allocate(codes(count))
    i = 1
    do j = 1, count
       value = 0
       do while (i <= n)
          if (text(i:i) == ',') exit
          digit = iachar(text(i:i)) - iachar('0')
          value = value * 10 + digit
          if (value > 255) then
             deallocate(codes)
             allocate(codes(0))
             return
          end if
          i = i + 1
       end do
       codes(j) = value
       i = i + 1
    end do
    valid = .true.
  end subroutine parse_failure_codes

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

  pure function option_value(arg, prefix) result(value)
    character(len=*), intent(in) :: arg, prefix
    character(len=:), allocatable :: value

    if (len(arg) <= len(prefix)) then
       value = ''
    else
       value = arg(len(prefix) + 1:)
    end if
  end function option_value

  function usage_text() result(text)
    character(len=:), allocatable :: text

    text = 'Usage: hyperfart [OPTIONS] COMMAND...' // new_line('a') // &
           'Benchmark commands by direct exec or through a shell.' // new_line('a') // &
           new_line('a') // &
           'Options:' // new_line('a') // &
           '  -r, --runs N          number of recorded runs (default: 10, N >= 1)' // new_line('a') // &
           '  -w, --warmup N        unrecorded warmup runs (default: 0)' // new_line('a') // &
           '  -n, --command-name NAME  name for a command (repeatable)' // new_line('a') // &
           '  -p, --prepare CMD     shell command to run before each warmup and recorded run' // new_line('a') // &
           '  -s, --setup CMD       shell command to run once before warmup for each command' // new_line('a') // &
           '  -C, --conclude CMD    shell command to run after each warmup and recorded run' // new_line('a') // &
           '  -c, --cleanup CMD     shell command to run once after all runs for each command' // new_line('a') // &
           '      --env VALUE       environment assignments for command and prepare children' // new_line('a') // &
           '  -i, --ignore-failure[=MODE]  ignore non-zero exits (all-non-zero or code list)' // new_line('a') // &
           '      --show-output     accepted for compatibility; child output is always inherited' // new_line('a') // &
           '      --metrics LIST    metrics to report/export: default, time, all, or metric[:unit] names' // new_line('a') // &
           '                        (default: time_wall_clock,memory_peak_resident)' // new_line('a') // &
           '  -P, --parameter-scan VAR MIN MAX  scan VAR from MIN to MAX' // new_line('a') // &
           '  -D, --parameter-step-size DELTA   step size for --parameter-scan' // new_line('a') // &
           '  -L, --parameter-list VAR VALUES   comma-separated values for {VAR}' // new_line('a') // &
           '  -S, --shell=default   run commands through the default shell (sh)' // new_line('a') // &
           '  -N, --shell=none      run commands directly without a shell (default)' // new_line('a') // &
           '      --shell SHELL     run commands through SHELL (name, path, or command line)' // new_line('a') // &
           '      --help            show this help and exit' // new_line('a') // &
           '      --version         show version and exit' // new_line('a') // &
           '      --export-json FILE      write JSON export to FILE' // new_line('a') // &
           '      --export-csv FILE       write CSV export to FILE' // new_line('a') // &
           '      --export-markdown FILE  write Markdown export to FILE' // new_line('a') // &
           new_line('a') // &
           'By default each COMMAND argument is split into argv with shell-like quoting:' // new_line('a') // &
           'whitespace separates words, single quotes and double quotes group text,' // new_line('a') // &
           'and backslash escapes the next character. No shell is invoked.' // new_line('a') // &
           'Long options with a single value accept --option=value; short options and' // new_line('a') // &
           'parameter-scan, parameter-step-size, and parameter-list require separate values.' // new_line('a') // &
           'In shell mode the raw COMMAND text is passed to <shell> -c; shell quoting and' // new_line('a') // &
           'operators are interpreted by the selected shell.'
  end function usage_text

end module cli_mod
