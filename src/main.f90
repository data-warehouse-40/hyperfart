module main_helpers_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  use cli_mod, only: command_t
  use statistics_mod, only: mean, sample_stddev, median, minimum_value, maximum_value, &
                            mean_ci95, cohens_d
  use outliers_mod, only: count_outliers
  use metrics_mod, only: metric_count
  use report_mod, only: command_result_t
  implicit none
  private
  public :: assemble_command_result
contains

  subroutine assemble_command_result(command, results, cmd_index, primary_metric, &
                                     selected_count, run_metric_samples, &
                                     run_counter_samples, run_metric_present, &
                                     run_exit_codes)
    type(command_t), intent(in) :: command
    type(command_result_t), intent(inout) :: results(:)
    integer, intent(in) :: cmd_index, primary_metric, selected_count
    real(real64), allocatable, intent(inout) :: run_metric_samples(:,:)
    integer(int64), allocatable, intent(inout) :: run_counter_samples(:,:)
    logical, allocatable, intent(inout) :: run_metric_present(:,:)
    integer, allocatable, intent(inout) :: run_exit_codes(:)
    integer :: env_index, metric_index, run_index
    logical :: metric_recorded
    real(real64) :: metric_median

    results(cmd_index)%command_text = command%text
    if (allocated(command%base_name)) then
       if (command%base_name /= command%text) then
          results(cmd_index)%name = command%base_name
       end if
    end if
    results(cmd_index)%display_text = command%display_text
    results(cmd_index)%parameters = command%parameters
    allocate(results(cmd_index)%counter_samples(selected_count, 5))
    results(cmd_index)%counter_samples = run_counter_samples(1:selected_count, :)
    allocate(results(cmd_index)%metric_present(selected_count, metric_count))
    results(cmd_index)%metric_present = run_metric_present(1:selected_count, :)
    if (size(command%env) > 0) then
       allocate(results(cmd_index)%environment(size(command%env)))
       do env_index = 1, size(command%env)
          results(cmd_index)%environment(env_index)%name = &
               command%env(env_index)%name
          results(cmd_index)%environment(env_index)%value = &
               command%env(env_index)%value
       end do
    end if
    do metric_index = 1, metric_count
       allocate(results(cmd_index)%metrics(metric_index)%samples(selected_count))
       results(cmd_index)%metrics(metric_index)%samples = &
            run_metric_samples(1:selected_count, metric_index)
       metric_recorded = .false.
       do run_index = 1, selected_count
          if (results(cmd_index)%metric_present(run_index, metric_index)) then
             metric_recorded = .true.
             exit
          end if
       end do
       if (metric_recorded) then
          results(cmd_index)%metrics(metric_index)%mean = &
               mean(results(cmd_index)%metrics(metric_index)%samples)
          results(cmd_index)%metrics(metric_index)%stddev = &
               sample_stddev(results(cmd_index)%metrics(metric_index)%samples)
          metric_median = median(results(cmd_index)%metrics(metric_index)%samples)
          results(cmd_index)%metrics(metric_index)%median = metric_median
          results(cmd_index)%metrics(metric_index)%minimum = &
               minimum_value(results(cmd_index)%metrics(metric_index)%samples)
          results(cmd_index)%metrics(metric_index)%maximum = &
               maximum_value(results(cmd_index)%metrics(metric_index)%samples)
          results(cmd_index)%metrics(metric_index)%outliers = &
               count_outliers(results(cmd_index)%metrics(metric_index)%samples, &
                              metric_median)
       end if
    end do
    deallocate(run_metric_samples)
    deallocate(run_counter_samples)
    deallocate(run_metric_present)
    call move_alloc(run_exit_codes, results(cmd_index)%exit_codes)

    call mean_ci95(results(cmd_index)%metrics(primary_metric)%samples, &
                   results(cmd_index)%ci_lower, results(cmd_index)%ci_upper, &
                   results(cmd_index)%ci_valid)
    if (cmd_index > 1) then
       call cohens_d(results(cmd_index)%metrics(primary_metric)%samples, &
                     results(1)%metrics(primary_metric)%samples, &
                     results(cmd_index)%effect_size, results(cmd_index)%effect_valid)
    end if
  end subroutine assemble_command_result

end module main_helpers_mod

program hyperfart
  use, intrinsic :: iso_fortran_env, only: real64, int64, output_unit, error_unit
  use main_helpers_mod, only: assemble_command_result
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite, ieee_is_nan
  use tokenizer_mod, only: string_t
  use cli_mod, only: cli_options_t, command_t, parse_cli, parse_float_value, &
                     usage_text, clamp_adjusted_time, failure_mode_all_nonzero, &
                     failure_mode_codes, output_null, output_inherit, &
                     output_style_full, output_style_color, output_style_none, &
                     resolve_output_style, warning_colors_enabled
  use environment_mod, only: env_assignment_t, shell_quote
  use shell_syntax_mod, only: starts_with_assignment, first_unquoted_operator
  use posix_mod, only: monotonic_seconds, prepared_command_t, prepare_command, &
                       run_prepared_command, release_command, terminate_process, &
                       get_process_environment, set_process_environment, &
                       unset_process_environment, platform_kind, &
                       stdout_is_tty, stdout_width, stderr_is_tty
  use statistics_mod, only: mean, median, sample_stddev, minimum_value, maximum_value, &
                            mean_ci95, cohens_d
  use outliers_mod, only: count_outliers, is_initial_outlier
  use metrics_mod, only: metric_count, metric_wall_clock, metric_cpu, metric_user, &
                         metric_system, metric_memory_peak_resident, metric_cpu_cycles, &
                         metric_branch_misses, metric_selection_t, &
                         check_metric_availability, integer_to_text
  use report_mod, only: command_result_t, env_pair_t, render_report, &
                        write_report_text, warning_fast_shell_message, &
                        warning_ignored_failure_message, &
                        warning_initial_outlier_message, format_warning_line, &
                        should_warn_fast_shell, should_warn_ignored_failure, &
                        compact_width_threshold, format_display_value
  use export_mod, only: write_json_export, write_csv_export, write_markdown_export, &
                        write_asciidoc_export, write_orgmode_export, &
                        create_export_file, current_epoch
  use progress_mod, only: progress_style_visible, progress_configure, &
                          progress_start_bar, progress_set_header, &
                          progress_set_initial_template, &
                          progress_finish_initial, progress_set_estimate, &
                          progress_set_length, progress_inc, progress_finish_clear, &
                          progress_abort, progress_is_active
  implicit none

  type :: saved_env_t
    character(len=:), allocatable :: name
    character(len=:), allocatable :: value
    logical :: present = .false.
  end type saved_env_t

  integer, parameter :: calibration_runs = 50
  integer, parameter :: when_phase_non_benchmark = 0
  integer, parameter :: when_phase_warmup = 1
  integer, parameter :: when_phase_benchmark = 2

  type(cli_options_t) :: opts
  type(prepared_command_t) :: prepared
  type(prepared_command_t) :: prepared_prepare
  type(prepared_command_t) :: prepared_setup
  type(prepared_command_t) :: prepared_conclude
  type(prepared_command_t) :: prepared_cleanup
  type(string_t), allocatable :: raw_args(:)
  type(string_t), allocatable :: lifecycle_argv(:)
  type(string_t), allocatable :: default_shell_argv(:)
  type(command_result_t), allocatable :: results(:)
  type(saved_env_t), allocatable :: saved_env(:)
  real(real64), allocatable :: run_metric_samples(:,:)
  integer(int64), allocatable :: run_counter_samples(:,:)
  logical, allocatable :: run_metric_present(:,:)
  logical :: collect_counters
  integer, allocatable :: run_exit_codes(:)
  character(len=:), allocatable :: message
  character(len=:), allocatable :: shell_operator
  character(len=:), allocatable :: saved_iteration
  real(real64) :: shell_startup
  real(real64) :: shell_startup_user, shell_startup_system
  real(real64) :: initial_wall, initial_user, initial_system, initial_rss
  real(real64) :: prep_overhead, conclusion_overhead
  real(real64) :: executor_overhead, mock_shell_time
  integer(int64) :: start_epoch
  integer(int64) :: initial_counters(5)
  logical :: initial_counter_present(5)
  integer :: initial_stored_code, selected_count
  logical :: mock_ok
  character(len=:), allocatable :: mock_reason
  logical :: has_prepare, has_setup, has_conclude, has_cleanup
  logical :: iteration_present
  integer :: argc, i, cmd_index, status
  integer :: ignored_failures, primary_metric
  integer :: style_option, width_value
  logical :: style_enabled, color_enabled, warning_color_enabled, compact_report
  logical :: diagnostic_color_enabled
  logical :: stdout_tty, stderr_tty, width_ok, any_inherit_output, term_present
  logical :: no_color_present, clicolor_present, clicolor_force_present
  character(len=:), allocatable :: term_value, no_color_value
  character(len=:), allocatable :: clicolor_value, clicolor_force_value

  argc = command_argument_count()
  allocate(raw_args(argc))
  do i = 1, argc
     raw_args(i)%s = get_argument(i)
  end do

  call parse_cli(raw_args, opts, status, message, platform_kind)
  if (status == 2) then
     call exit_with_parse_error(message)
  end if

  if (status == 0 .and. opts%show_help) then
     write(output_unit, '(A)') usage_text()
     flush(output_unit)
     call terminate_process(0)
  end if

  if (status == 0 .and. opts%show_version) then
     write(output_unit, '(A)') 'hyperfart 0.1.0'
     flush(output_unit)
     call terminate_process(0)
  end if

  stdout_tty = stdout_is_tty()
  width_ok = .false.
  width_value = 0
  if (stdout_tty) width_value = stdout_width(width_ok)
  compact_report = stdout_tty .and. width_ok .and. &
       width_value < compact_width_threshold
  any_inherit_output = opts%show_output
  if (allocated(opts%commands)) then
     do cmd_index = 1, size(opts%commands)
        if (opts%commands(cmd_index)%output_policy == output_inherit) &
             any_inherit_output = .true.
     end do
  end if
  call get_process_environment('TERM', term_value, term_present)
  call get_process_environment('NO_COLOR', no_color_value, no_color_present)
  call get_process_environment('CLICOLOR', clicolor_value, clicolor_present)
  call get_process_environment('CLICOLOR_FORCE', clicolor_force_value, &
                               clicolor_force_present)
  if (allocated(opts%style)) then
     style_option = resolve_output_style(opts%style, opts%style_given, stdout_tty, &
          any_inherit_output, term_present, term_value, no_color_present, &
          no_color_value)
  else
     style_option = resolve_output_style('', opts%style_given, stdout_tty, &
          any_inherit_output, term_present, term_value, no_color_present, &
          no_color_value)
  end if
  style_enabled = style_option /= output_style_none
  color_enabled = style_option == output_style_full .or. &
       style_option == output_style_color
  warning_color_enabled = warning_colors_enabled(style_option, stdout_tty, &
       clicolor_present, clicolor_value, clicolor_force_present, &
       clicolor_force_value, no_color_present)
  diagnostic_color_enabled = warning_color_enabled
  if (status == 1) then
     if (.not. opts%diagnostic_color_ready) diagnostic_color_enabled = .false.
     call exit_with_error(message, 1)
  end if
  stderr_tty = stderr_is_tty()
  call progress_configure(progress_style_visible(style_option, stderr_tty), &
       color_enabled)

  if (.not. opts%shell_mode .and. .not. opts%shell_explicit .and. &
      .not. opts%debug_mode) then
     do cmd_index = 1, size(opts%commands)
        if (starts_with_assignment(opts%commands(cmd_index)%text)) then
           call exit_with_error("Cannot run '" // opts%commands(cmd_index)%text // &
                "' directly because it starts with a variable assignment." // &
                new_line('a') // &
                'Use the --env option to set environment variables, for example:' // &
                new_line('a') // new_line('a') // &
                '  hyperfart --env ''OMP_NUM_THREADS=8 CFLAGS="-O3 -march=native"'' ' // &
                '''my_command''' // new_line('a') // new_line('a') // &
                'Alternatively, use -S / --shell=default to run the command in a shell.', 1)
        end if
        shell_operator = first_unquoted_operator(opts%commands(cmd_index)%text)
        if (len(shell_operator) > 0) then
           call exit_with_error("Command '" // opts%commands(cmd_index)%text // &
                "' contains unquoted shell syntax ('" // shell_operator // "')." // &
                new_line('a') // &
                'Explicitly choose how to execute it:' // new_line('a') // &
                '  -S / --shell=default  Interpret shell syntax.' // new_line('a') // &
                "  -N / --shell=none     Run directly, passing '" // shell_operator // &
                "' as a literal argument.", 1)
        end if
        deallocate(shell_operator)
     end do
  end if

  if (allocated(opts%export_asciidoc)) then
     if (opts%export_asciidoc /= '-') then
        call create_export_file(opts%export_asciidoc, status, message)
        if (status /= 0) call exit_with_error(message, 1)
     end if
  end if
  if (allocated(opts%export_json)) then
     if (opts%export_json /= '-') then
        call create_export_file(opts%export_json, status, message)
        if (status /= 0) call exit_with_error(message, 1)
     end if
  end if
  if (allocated(opts%export_csv)) then
     if (opts%export_csv /= '-') then
        call create_export_file(opts%export_csv, status, message)
        if (status /= 0) call exit_with_error(message, 1)
     end if
  end if
  if (allocated(opts%export_markdown)) then
     if (opts%export_markdown /= '-') then
        call create_export_file(opts%export_markdown, status, message)
        if (status /= 0) call exit_with_error(message, 1)
     end if
  end if
  if (allocated(opts%export_orgmode)) then
     if (opts%export_orgmode /= '-') then
        call create_export_file(opts%export_orgmode, status, message)
        if (status /= 0) call exit_with_error(message, 1)
     end if
  end if

  if (.not. opts%shell_mode .and. .not. opts%debug_mode) then
     do cmd_index = 1, size(opts%commands)
        if (opts%commands(cmd_index)%token_failed) then
           call exit_with_error("Failed to parse command '" // &
                opts%commands(cmd_index)%text // "': " // &
                opts%commands(cmd_index)%token_error, 1)
        else if (opts%commands(cmd_index)%empty_command) then
           call exit_with_error('Can not execute empty command', 1)
        end if
     end do
  end if

  start_epoch = current_epoch()

  allocate(results(size(opts%commands)))
  allocate(default_shell_argv(1))
  default_shell_argv(1)%s = 'sh'

  shell_startup = 0.0_real64
  shell_startup_user = 0.0_real64
  shell_startup_system = 0.0_real64
  if (opts%shell_mode) then
     call calibrate_shell(opts%shell_argv, shell_startup, shell_startup_user, &
                           shell_startup_system)
  end if

  mock_shell_time = 0.0_real64
  if (opts%debug_mode .and. opts%mock_shell_set) then
     call parse_mock_sleep(opts%mock_shell, mock_shell_time, mock_ok, mock_reason)
     if (.not. mock_ok) then
        call exit_with_error("Invalid --debug-mode shell overhead '" // &
             opts%mock_shell // "': " // mock_reason, 1)
     end if
  end if
  if (opts%debug_mode) then
     executor_overhead = mock_shell_time
  else if (opts%shell_mode) then
     executor_overhead = shell_startup
  else
     executor_overhead = 0.0_real64
  end if
  collect_counters = (.not. opts%shell_mode) .and. (.not. opts%debug_mode)

  primary_metric = opts%metric_selection(1)%metric
  do cmd_index = 1, size(opts%commands)
     call prepare_command_run(opts, cmd_index, default_shell_argv, saved_env, &
          saved_iteration, iteration_present, prepared, prepared_prepare, prepared_setup, &
          prepared_conclude, prepared_cleanup, has_prepare, has_setup, &
          has_conclude, has_cleanup)

     call run_warmup_phase(opts, cmd_index, has_prepare, has_conclude, &
          prepared, prepared_prepare, prepared_conclude)

     call measure_initial_run(opts, cmd_index, has_prepare, has_conclude, &
          prepared, prepared_prepare, prepared_conclude, shell_startup, &
          shell_startup_user, shell_startup_system, executor_overhead, &
          collect_counters, prep_overhead, conclusion_overhead, initial_wall, &
          initial_user, initial_system, initial_rss, initial_counters, &
          initial_counter_present, initial_stored_code, ignored_failures)

     call collect_run_samples(opts, cmd_index, has_prepare, has_conclude, &
          prepared, prepared_prepare, prepared_conclude, executor_overhead, &
          prep_overhead, conclusion_overhead, collect_counters, shell_startup, &
          shell_startup_user, shell_startup_system, initial_wall, initial_user, &
          initial_system, initial_rss, initial_counters, initial_counter_present, &
          initial_stored_code, saved_iteration, iteration_present, &
          ignored_failures, selected_count, run_metric_samples, &
          run_counter_samples, run_metric_present, run_exit_codes)

     call assemble_command_result(opts%commands(cmd_index), results, cmd_index, &
          primary_metric, selected_count, run_metric_samples, &
          run_counter_samples, run_metric_present, run_exit_codes)

     call render_command_report(opts, cmd_index, results, style_enabled, &
          color_enabled, compact_report, warning_color_enabled, primary_metric, &
          ignored_failures)

     call finish_command_cycle(opts, cmd_index, has_prepare, has_setup, &
          has_conclude, has_cleanup, prepared, prepared_prepare, prepared_setup, &
          prepared_conclude, prepared_cleanup, saved_env, style_enabled)
  end do

  call write_export_set(size(opts%commands), .true.)

  call terminate_process(0)

contains

  subroutine prepare_command_run(cmd_opts, cmd_idx, default_shell_argv_in, &
       saved_env_out, saved_iteration_out, iteration_present_out, prepared_main, &
       prepared_prepare_cmd, prepared_setup_cmd, prepared_conclude_cmd, &
       prepared_cleanup_cmd, has_prepare_out, has_setup_out, has_conclude_out, &
       has_cleanup_out)
    type(cli_options_t), intent(in) :: cmd_opts
    integer, intent(in) :: cmd_idx
    type(string_t), intent(in) :: default_shell_argv_in(:)
    type(saved_env_t), allocatable, intent(out) :: saved_env_out(:)
    character(len=:), allocatable, intent(out) :: saved_iteration_out
    logical, intent(out) :: iteration_present_out
    type(prepared_command_t), intent(inout) :: prepared_main, prepared_prepare_cmd, &
         prepared_setup_cmd, prepared_conclude_cmd, prepared_cleanup_cmd
    logical, intent(out) :: has_prepare_out, has_setup_out, has_conclude_out, &
         has_cleanup_out
    type(string_t), allocatable :: shell_command_argv(:), prepare_argv(:)
    integer :: spawn_status
    character(len=:), allocatable :: message
    real(real64) :: step_wall

    call apply_command_environment(cmd_opts%commands(cmd_idx)%env, saved_env_out)
    if (.not. cmd_opts%debug_mode) then
       call get_process_environment('HYPERFINE_ITERATION', saved_iteration_out, &
                                    iteration_present_out)
    else
       saved_iteration_out = ''
       iteration_present_out = .false.
    end if
    if (.not. cmd_opts%debug_mode) then
       if (cmd_opts%shell_mode) then
          call build_shell_command(cmd_opts%shell_argv, &
               cmd_opts%commands(cmd_idx)%text, shell_command_argv)
          call prepare_child(shell_command_argv, prepared_main, spawn_status, message, &
                             cmd_opts%commands(cmd_idx)%output_policy, &
                             command_output_path(cmd_opts%commands(cmd_idx)))
       else
          call prepare_child(cmd_opts%commands(cmd_idx)%argv, prepared_main, &
                             spawn_status, message, &
                             cmd_opts%commands(cmd_idx)%output_policy, &
                             command_output_path(cmd_opts%commands(cmd_idx)))
       end if
       if (spawn_status /= 0) then
          call exit_with_error("Failed to run command '" // &
               cmd_opts%commands(cmd_idx)%text // "': " // message, 1)
       end if
    end if

    has_prepare_out = cmd_opts%commands(cmd_idx)%has_prepare
    if (has_prepare_out .and. .not. cmd_opts%debug_mode) then
       if (cmd_opts%shell_mode) then
          call build_shell_command(cmd_opts%shell_argv, &
               cmd_opts%commands(cmd_idx)%prepare_text, prepare_argv)
       else
          call build_shell_command(default_shell_argv_in, &
               cmd_opts%commands(cmd_idx)%prepare_text, prepare_argv)
       end if
       call prepare_child(prepare_argv, prepared_prepare_cmd, spawn_status, message, &
                          cmd_opts%commands(cmd_idx)%output_policy, &
                          command_output_path(cmd_opts%commands(cmd_idx)))
       if (spawn_status /= 0) then
          call exit_with_error('The preparation command failed: Failed to run command ''' // &
               cmd_opts%commands(cmd_idx)%prepare_text // ''': ' // message // &
               " Append ' || true' to the command if this failure can be ignored.", 1)
       end if
    end if

    has_setup_out = cmd_opts%commands(cmd_idx)%has_setup
    has_conclude_out = cmd_opts%commands(cmd_idx)%has_conclude
    has_cleanup_out = cmd_opts%commands(cmd_idx)%has_cleanup
    if (.not. cmd_opts%debug_mode) then
       if (has_setup_out) then
          call prepare_lifecycle_command('setup', cmd_opts%commands(cmd_idx)%setup_text, &
                                         prepared_setup_cmd)
       end if
       if (has_conclude_out) then
          call prepare_lifecycle_command('conclusion', &
               cmd_opts%commands(cmd_idx)%conclude_text, prepared_conclude_cmd)
       end if
       if (has_cleanup_out) then
          call prepare_lifecycle_command('cleanup', &
               cmd_opts%commands(cmd_idx)%cleanup_text, prepared_cleanup_cmd)
       end if
    end if

    if (has_setup_out) then
       if (cmd_opts%debug_mode) then
          call run_mock_command(cmd_opts%commands(cmd_idx)%setup_text, step_wall)
       else
          call run_lifecycle_command('setup', cmd_opts%commands(cmd_idx)%setup_text, &
                                     prepared_setup_cmd, when_phase_non_benchmark, 0)
       end if
    end if
  end subroutine prepare_command_run

  subroutine run_warmup_phase(cmd_opts, cmd_idx, has_prepare_in, has_conclude_in, &
       prepared_main, prepared_prepare_cmd, prepared_conclude_cmd)
    type(cli_options_t), intent(in) :: cmd_opts
    integer, intent(in) :: cmd_idx
    logical, intent(in) :: has_prepare_in, has_conclude_in
    type(prepared_command_t), intent(in) :: prepared_main, prepared_prepare_cmd, &
         prepared_conclude_cmd
    integer :: run_index, spawn_status, child_exit_code, stored_code
    logical :: child_valid, child_signaled, accepted_failure
    character(len=:), allocatable :: message
    real(real64) :: step_wall

    if (cmd_opts%warmup > 0) then
       call progress_start_bar(int(cmd_opts%warmup, int64), 'Performing warmup runs')
       call progress_set_header(cmd_idx, cmd_opts%commands(cmd_idx)%display_text)
    end if
    do run_index = 1, cmd_opts%warmup
       if (.not. cmd_opts%debug_mode) call set_iteration(run_index - 1, .true.)
       if (has_prepare_in) then
          if (cmd_opts%debug_mode) then
             call run_mock_command(cmd_opts%commands(cmd_idx)%prepare_text, step_wall)
          else
             call run_preparation_timed(prepared_prepare_cmd, &
                  cmd_opts%commands(cmd_idx)%prepare_text, when_phase_warmup, &
                  run_index - 1, step_wall)
          end if
       end if
       if (cmd_opts%debug_mode) then
          call run_mock_command(cmd_opts%commands(cmd_idx)%text, step_wall)
       else
          call run_prepared_command(prepared_main, spawn_status, message, &
                                    child_exit_code, child_valid, &
                                    child_signaled=child_signaled)
          call handle_child_result(cmd_opts%commands(cmd_idx)%text, spawn_status, &
                                   message, child_valid, child_exit_code, &
                                   child_signaled, when_phase_warmup, run_index - 1, &
                                   accepted_failure, stored_code)
       end if
       if (has_conclude_in) then
          if (cmd_opts%debug_mode) then
             call run_mock_command(cmd_opts%commands(cmd_idx)%conclude_text, step_wall)
          else
             call run_lifecycle_command('conclusion', &
                  cmd_opts%commands(cmd_idx)%conclude_text, prepared_conclude_cmd, &
                  when_phase_warmup, run_index - 1)
          end if
       end if
       call progress_inc(1_int64)
    end do
    if (cmd_opts%warmup > 0) call progress_finish_clear()
  end subroutine run_warmup_phase

  subroutine measure_initial_run(cmd_opts, cmd_idx, has_prepare_in, has_conclude_in, &
       prepared_main, prepared_prepare_cmd, prepared_conclude_cmd, shell_startup, &
       shell_startup_user, shell_startup_system, executor_overhead, collect_counters_in, &
       prep_overhead_out, conclusion_overhead_out, initial_wall_out, initial_user_out, &
       initial_system_out, initial_rss_out, initial_counters_out, &
       initial_counter_present_out, initial_stored_code_out, ignored_failures_out)
    type(cli_options_t), intent(in) :: cmd_opts
    integer, intent(in) :: cmd_idx
    logical, intent(in) :: has_prepare_in, has_conclude_in
    type(prepared_command_t), intent(in) :: prepared_main, prepared_prepare_cmd, &
         prepared_conclude_cmd
    real(real64), intent(in) :: shell_startup, shell_startup_user, shell_startup_system, &
         executor_overhead
    logical, intent(in) :: collect_counters_in
    real(real64), intent(out) :: prep_overhead_out, conclusion_overhead_out, &
         initial_wall_out, initial_user_out, initial_system_out, initial_rss_out
    integer(int64), intent(out) :: initial_counters_out(5)
    logical, intent(out) :: initial_counter_present_out(5)
    integer, intent(out) :: initial_stored_code_out, ignored_failures_out
    real(real64) :: prep_wall, conclusion_wall, t_start, t_end, primary_value
    integer :: spawn_status, child_exit_code, counter_slot
    logical :: clock_ok, child_valid, child_signaled, initial_accepted_failure, check_ok
    character(len=:), allocatable :: message, check_message, estimate_text
    logical :: initial_present(metric_count)

    if (has_prepare_in) then
       call progress_start_bar(int(cmd_opts%min_runs, int64), &
            'Running preparation command')
    else
       call progress_start_bar(int(cmd_opts%min_runs, int64), 'Initial run')
    end if
    call progress_set_header(cmd_idx, cmd_opts%commands(cmd_idx)%display_text)
    if (.not. cmd_opts%debug_mode) call set_iteration(0, .false.)
    if (has_prepare_in) then
       if (cmd_opts%debug_mode) then
          call run_mock_command(cmd_opts%commands(cmd_idx)%prepare_text, prep_wall)
       else
          call run_preparation_timed(prepared_prepare_cmd, &
               cmd_opts%commands(cmd_idx)%prepare_text, when_phase_benchmark, &
               0, prep_wall)
       end if
       if (cmd_opts%shell_mode) prep_wall = clamp_adjusted_time(prep_wall, shell_startup)
       prep_overhead_out = prep_wall + executor_overhead
    else
       prep_overhead_out = 0.0_real64
    end if

    call progress_set_initial_template()
    initial_counters_out = 0_int64
    initial_counter_present_out = .false.
    if (cmd_opts%debug_mode) then
       call run_mock_command(cmd_opts%commands(cmd_idx)%text, initial_wall_out)
       initial_user_out = 0.0_real64
       initial_system_out = 0.0_real64
       initial_rss_out = 0.0_real64
       spawn_status = 0
       message = ''
       child_valid = .true.
       child_exit_code = 0
       child_signaled = .false.
    else
       t_start = monotonic_seconds(clock_ok)
       if (.not. clock_ok) then
          call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
       end if
       call run_prepared_command(prepared_main, spawn_status, message, &
                                 child_exit_code, child_valid, initial_user_out, &
                                 initial_system_out, initial_rss_out, child_signaled, &
                                 collect_counters=collect_counters_in, &
                                 counter_values=initial_counters_out, &
                                 counter_present=initial_counter_present_out)
       t_end = monotonic_seconds(clock_ok)
       if (.not. clock_ok) then
          call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
       end if
       initial_wall_out = t_end - t_start
       if (cmd_opts%shell_mode) then
          initial_wall_out = clamp_adjusted_time(initial_wall_out, shell_startup)
          initial_user_out = clamp_adjusted_time(initial_user_out, shell_startup_user)
          initial_system_out = clamp_adjusted_time(initial_system_out, shell_startup_system)
       end if
    end if
    call handle_child_result(cmd_opts%commands(cmd_idx)%text, spawn_status, message, &
                             child_valid, child_exit_code, child_signaled, &
                             when_phase_benchmark, 0, initial_accepted_failure, &
                             initial_stored_code_out)
    ignored_failures_out = 0
    if (initial_accepted_failure) ignored_failures_out = 1
    initial_present = .false.
    initial_present(1:metric_memory_peak_resident) = .true.
    initial_present(metric_cpu_cycles:metric_branch_misses) = &
         initial_counter_present_out(1:5)
    call check_metric_availability(cmd_opts%metric_selection, initial_present, &
         cmd_opts%commands(cmd_idx)%text, cmd_opts%skip_unavailable_metrics, &
         check_ok, check_message)
    if (.not. check_ok) call exit_with_error(check_message, 1)
    if (progress_is_active()) then
       select case (cmd_opts%metric_selection(1)%metric)
       case (metric_wall_clock)
          primary_value = initial_wall_out
       case (metric_cpu)
          primary_value = initial_user_out + initial_system_out
       case (metric_user)
          primary_value = initial_user_out
       case (metric_system)
          primary_value = initial_system_out
       case (metric_memory_peak_resident)
          primary_value = initial_rss_out
       case default
          counter_slot = cmd_opts%metric_selection(1)%metric - metric_cpu_cycles + 1
          if (counter_slot >= 1 .and. counter_slot <= 5) then
             if (initial_counter_present_out(counter_slot)) then
                primary_value = real(initial_counters_out(counter_slot), real64)
             else
                primary_value = 0.0_real64
             end if
          else
             primary_value = 0.0_real64
          end if
       end select
       estimate_text = format_display_value(cmd_opts%metric_selection(1), primary_value)
       call progress_finish_initial(estimate_text)
    end if

    if (has_conclude_in) then
       if (cmd_opts%debug_mode) then
          call run_mock_command(cmd_opts%commands(cmd_idx)%conclude_text, &
                                conclusion_wall)
       else
          call run_lifecycle_command('conclusion', &
               cmd_opts%commands(cmd_idx)%conclude_text, prepared_conclude_cmd, &
               when_phase_benchmark, 0, wall_out=conclusion_wall)
       end if
       if (cmd_opts%shell_mode) &
            conclusion_wall = clamp_adjusted_time(conclusion_wall, shell_startup)
       conclusion_overhead_out = conclusion_wall + executor_overhead
    else
       conclusion_overhead_out = 0.0_real64
    end if
  end subroutine measure_initial_run

  subroutine collect_run_samples(cmd_opts, cmd_idx, has_prepare_in, has_conclude_in, &
       prepared_main, prepared_prepare_cmd, prepared_conclude_cmd, executor_overhead, &
       prep_overhead, conclusion_overhead, collect_counters_in, shell_startup, &
       shell_startup_user, shell_startup_system, initial_wall, initial_user, &
       initial_system, initial_rss, initial_counters, initial_counter_present, &
       initial_stored_code, saved_iteration, iteration_present, ignored_failures_io, &
       selected_count_out, run_metric_samples_out, run_counter_samples_out, &
       run_metric_present_out, run_exit_codes_out)
    type(cli_options_t), intent(in) :: cmd_opts
    integer, intent(in) :: cmd_idx
    logical, intent(in) :: has_prepare_in, has_conclude_in
    type(prepared_command_t), intent(in) :: prepared_main, prepared_prepare_cmd, &
         prepared_conclude_cmd
    real(real64), intent(in) :: executor_overhead, prep_overhead, conclusion_overhead, &
         shell_startup, shell_startup_user, shell_startup_system, initial_wall, &
         initial_user, initial_system, initial_rss
    logical, intent(in) :: collect_counters_in
    integer(int64), intent(in) :: initial_counters(5)
    logical, intent(in) :: initial_counter_present(5)
    integer, intent(in) :: initial_stored_code
    character(len=*), intent(in) :: saved_iteration
    logical, intent(in) :: iteration_present
    integer, intent(inout) :: ignored_failures_io
    integer, intent(out) :: selected_count_out
    real(real64), allocatable, intent(inout) :: run_metric_samples_out(:,:)
    integer(int64), allocatable, intent(inout) :: run_counter_samples_out(:,:)
    logical, allocatable, intent(inout) :: run_metric_present_out(:,:)
    integer, allocatable, intent(inout) :: run_exit_codes_out(:)
    integer(int64) :: run_counters(5), runs_in_min_time, selected_count_i64
    logical :: run_counter_present(5), run_present(metric_count), clock_ok, check_ok
    character(len=:), allocatable :: check_message, message, estimate_text
    real(real64) :: min_time_ratio, t_start, t_end, step_wall
    real(real64) :: run_wall, run_user, run_system, run_cpu, run_rss
    real(real64) :: primary_total, primary_mean
    integer :: counter_index, run_index, spawn_status, child_exit_code, stored_code
    integer :: primary_metric_local
    logical :: child_valid, child_signaled, accepted_failure

    min_time_ratio = cmd_opts%min_benchmarking_time / &
         (initial_wall + executor_overhead + prep_overhead + conclusion_overhead)
    runs_in_min_time = ratio_to_count(min_time_ratio)
    selected_count_i64 = max(runs_in_min_time, cmd_opts%min_runs)
    if (cmd_opts%max_runs_set) selected_count_i64 = min(selected_count_i64, cmd_opts%max_runs)
    selected_count_out = int(selected_count_i64)
    call progress_set_length(int(selected_count_out, int64))

    allocate(run_metric_samples_out(max(selected_count_out, 1), metric_count))
    allocate(run_counter_samples_out(max(selected_count_out, 1), 5))
    allocate(run_metric_present_out(max(selected_count_out, 1), metric_count))
    allocate(run_exit_codes_out(max(selected_count_out, 1)))
    run_metric_samples_out = 0.0_real64
    run_counter_samples_out = 0_int64
    run_metric_present_out = .false.
    run_exit_codes_out = 0

    run_exit_codes_out(1) = initial_stored_code
    run_cpu = initial_user + initial_system
    run_metric_samples_out(1, metric_wall_clock) = initial_wall
    run_metric_samples_out(1, metric_cpu) = run_cpu
    run_metric_samples_out(1, metric_user) = initial_user
    run_metric_samples_out(1, metric_system) = initial_system
    run_metric_samples_out(1, metric_memory_peak_resident) = initial_rss
    run_counter_samples_out(1, 1:5) = initial_counters
    do counter_index = 1, 5
       if (initial_counter_present(counter_index)) then
          run_metric_samples_out(1, metric_cpu_cycles + counter_index - 1) = &
               real(initial_counters(counter_index), real64)
       else
          run_metric_samples_out(1, metric_cpu_cycles + counter_index - 1) = 0.0_real64
       end if
    end do
    run_metric_present_out(1, 1:metric_memory_peak_resident) = .true.
    run_metric_present_out(1, metric_cpu_cycles:metric_branch_misses) = &
         initial_counter_present(1:5)
    primary_metric_local = cmd_opts%metric_selection(1)%metric
    primary_total = run_metric_samples_out(1, primary_metric_local)
    call progress_inc(1_int64)

    do run_index = 2, selected_count_out
       if (progress_is_active()) then
          primary_mean = primary_total / real(run_index - 1, real64)
          estimate_text = format_display_value(cmd_opts%metric_selection(1), primary_mean)
          call progress_set_estimate(estimate_text)
       end if
       if (.not. cmd_opts%debug_mode) call set_iteration(run_index - 1, .false.)
       if (has_prepare_in) then
          if (cmd_opts%debug_mode) then
             call run_mock_command(cmd_opts%commands(cmd_idx)%prepare_text, step_wall)
          else
             call run_preparation_timed(prepared_prepare_cmd, &
                  cmd_opts%commands(cmd_idx)%prepare_text, when_phase_benchmark, &
                  run_index - 1, step_wall)
          end if
       end if
       run_counters = 0_int64
       run_counter_present = .false.
       if (cmd_opts%debug_mode) then
          call run_mock_command(cmd_opts%commands(cmd_idx)%text, run_wall)
          run_user = 0.0_real64
          run_system = 0.0_real64
          run_rss = 0.0_real64
          spawn_status = 0
          message = ''
          child_valid = .true.
          child_exit_code = 0
          child_signaled = .false.
       else
          t_start = monotonic_seconds(clock_ok)
          if (.not. clock_ok) then
             call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
          end if
          call run_prepared_command(prepared_main, spawn_status, message, &
                                    child_exit_code, child_valid, run_user, run_system, &
                                    run_rss, child_signaled, &
                                    collect_counters=collect_counters_in, &
                                    counter_values=run_counters, &
                                    counter_present=run_counter_present)
          t_end = monotonic_seconds(clock_ok)
          if (.not. clock_ok) then
             call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
          end if
          run_wall = t_end - t_start
          if (cmd_opts%shell_mode) then
             run_wall = clamp_adjusted_time(run_wall, shell_startup)
             run_user = clamp_adjusted_time(run_user, shell_startup_user)
             run_system = clamp_adjusted_time(run_system, shell_startup_system)
          end if
       end if
       call handle_child_result(cmd_opts%commands(cmd_idx)%text, spawn_status, message, &
                                child_valid, child_exit_code, child_signaled, &
                                when_phase_benchmark, run_index - 1, accepted_failure, &
                                stored_code)
       if (accepted_failure) ignored_failures_io = ignored_failures_io + 1
       run_exit_codes_out(run_index) = stored_code
       run_cpu = run_user + run_system
       run_metric_samples_out(run_index, metric_wall_clock) = run_wall
       run_metric_samples_out(run_index, metric_cpu) = run_cpu
       run_metric_samples_out(run_index, metric_user) = run_user
       run_metric_samples_out(run_index, metric_system) = run_system
       run_metric_samples_out(run_index, metric_memory_peak_resident) = run_rss
       run_counter_samples_out(run_index, 1:5) = run_counters
       do counter_index = 1, 5
          if (run_counter_present(counter_index)) then
             run_metric_samples_out(run_index, metric_cpu_cycles + counter_index - 1) = &
                  real(run_counters(counter_index), real64)
          else
             run_metric_samples_out(run_index, metric_cpu_cycles + counter_index - 1) = &
                  0.0_real64
          end if
       end do
       run_metric_present_out(run_index, 1:metric_memory_peak_resident) = .true.
       run_metric_present_out(run_index, metric_cpu_cycles:metric_branch_misses) = &
            run_counter_present(1:5)
       run_present = run_metric_present_out(run_index, :)
       call check_metric_availability(cmd_opts%metric_selection, run_present, &
            cmd_opts%commands(cmd_idx)%text, cmd_opts%skip_unavailable_metrics, &
            check_ok, check_message)
       if (.not. check_ok) call exit_with_error(check_message, 1)
       primary_total = primary_total + run_metric_samples_out(run_index, primary_metric_local)
       call progress_inc(1_int64)
       if (has_conclude_in) then
          if (cmd_opts%debug_mode) then
             call run_mock_command(cmd_opts%commands(cmd_idx)%conclude_text, step_wall)
          else
             call run_lifecycle_command('conclusion', &
                  cmd_opts%commands(cmd_idx)%conclude_text, prepared_conclude_cmd, &
                  when_phase_benchmark, run_index - 1)
          end if
       end if
    end do
    call progress_finish_clear()
    if (.not. cmd_opts%debug_mode) call restore_iteration(saved_iteration, iteration_present)
  end subroutine collect_run_samples

  subroutine render_command_report(cmd_opts, cmd_idx, results, style_enabled_in, &
       color_enabled_in, compact_report_in, warning_color_enabled_in, &
       primary_metric_in, ignored_failures_in)
    type(cli_options_t), intent(in) :: cmd_opts
    integer, intent(in) :: cmd_idx, primary_metric_in, ignored_failures_in
    type(command_result_t), intent(in) :: results(:)
    logical, intent(in) :: style_enabled_in, color_enabled_in, compact_report_in, &
         warning_color_enabled_in
    character(len=:), allocatable :: report_text, report_message
    integer :: report_status, metric_index, run_index
    real(real64) :: min_wall
    logical :: wall_selected, warn_fast, warn_ignored, warn_outlier, initial_outlier

    if (style_enabled_in) then
       if (cmd_idx > 1) then
          call render_report(results(cmd_idx), report_text, &
               selection=cmd_opts%metric_selection, index=cmd_idx, &
               reference=results(1), skip_unavailable=cmd_opts%skip_unavailable_metrics, &
               color_enabled=color_enabled_in, compact=compact_report_in, &
               include_separator=.false., status=report_status, &
               message=report_message)
       else
          call render_report(results(cmd_idx), report_text, &
               selection=cmd_opts%metric_selection, index=cmd_idx, &
               skip_unavailable=cmd_opts%skip_unavailable_metrics, &
               color_enabled=color_enabled_in, compact=compact_report_in, &
               include_separator=.false., status=report_status, &
               message=report_message)
       end if
       if (report_status /= 0) call exit_with_error(report_message, 1)
       call write_report_text(output_unit, report_text)
       flush(output_unit)
    end if

    min_wall = huge(1.0_real64)
    do run_index = 1, size(results(cmd_idx)%metrics(metric_wall_clock)%samples)
       min_wall = min(min_wall, &
            results(cmd_idx)%metrics(metric_wall_clock)%samples(run_index))
    end do
    wall_selected = .false.
    do metric_index = 1, size(cmd_opts%metric_selection)
       if (cmd_opts%metric_selection(metric_index)%metric == metric_wall_clock) &
            wall_selected = .true.
    end do
    warn_fast = should_warn_fast_shell(wall_selected, cmd_opts%shell_mode, &
         cmd_opts%debug_mode, min_wall)
    warn_ignored = should_warn_ignored_failure(ignored_failures_in)
    initial_outlier = is_initial_outlier( &
         results(cmd_idx)%metrics(primary_metric_in)%samples, &
         results(cmd_idx)%metrics(primary_metric_in)%median)
    warn_outlier = initial_outlier
    if (warn_fast .or. warn_ignored .or. warn_outlier) then
       write(error_unit, '(A)') ' '
       if (warn_fast) then
          write(error_unit, '(A)') format_warning_line( &
               warning_fast_shell_message(), warning_color_enabled_in)
       end if
       if (warn_ignored) then
          write(error_unit, '(A)') format_warning_line( &
               warning_ignored_failure_message(), warning_color_enabled_in)
       end if
       if (warn_outlier) then
          write(error_unit, '(A)') format_warning_line( &
               warning_initial_outlier_message(cmd_opts%metric_selection(1), &
                    results(cmd_idx)%metrics(primary_metric_in)%samples(1), &
                    cmd_opts%warmup > 0, cmd_opts%commands(cmd_idx)%has_prepare), &
               warning_color_enabled_in)
       end if
       flush(error_unit)
    end if
  end subroutine render_command_report

  subroutine finish_command_cycle(cmd_opts, cmd_idx, has_prepare_in, has_setup_in, &
       has_conclude_in, has_cleanup_in, prepared_main, prepared_prepare_cmd, &
       prepared_setup_cmd, prepared_conclude_cmd, prepared_cleanup_cmd, saved_env_in, &
       style_enabled_in)
    type(cli_options_t), intent(in) :: cmd_opts
    integer, intent(in) :: cmd_idx
    logical, intent(in) :: has_prepare_in, has_setup_in, has_conclude_in, &
         has_cleanup_in, style_enabled_in
    type(prepared_command_t), intent(inout) :: prepared_main, prepared_prepare_cmd, &
         prepared_setup_cmd, prepared_conclude_cmd, prepared_cleanup_cmd
    type(saved_env_t), intent(in) :: saved_env_in(:)
    real(real64) :: step_wall

    if (style_enabled_in) then
       write(output_unit, '(A)') ' '
       flush(output_unit)
    end if

    if (has_cleanup_in) then
       if (cmd_opts%debug_mode) then
          call run_mock_command(cmd_opts%commands(cmd_idx)%cleanup_text, step_wall)
       else
          call run_lifecycle_command('cleanup', cmd_opts%commands(cmd_idx)%cleanup_text, &
                                     prepared_cleanup_cmd, when_phase_non_benchmark, 0)
       end if
    end if
    if (.not. cmd_opts%debug_mode) then
       call release_command(prepared_main)
       if (has_prepare_in) call release_command(prepared_prepare_cmd)
       if (has_setup_in) call release_command(prepared_setup_cmd)
       if (has_conclude_in) call release_command(prepared_conclude_cmd)
       if (has_cleanup_in) call release_command(prepared_cleanup_cmd)
    end if
    call restore_command_environment(saved_env_in)
    call write_export_set(cmd_idx, .false.)
  end subroutine finish_command_cycle

  subroutine write_export_set(upto, to_stdout)
    integer, intent(in) :: upto
    logical, intent(in) :: to_stdout
    integer :: write_status
    character(len=:), allocatable :: write_message

    if (allocated(opts%export_asciidoc)) then
       if ((opts%export_asciidoc == '-') .eqv. to_stdout) then
          call write_markup_results(results(1:upto), 2, opts%export_asciidoc, &
                                    write_status, write_message)
          if (write_status /= 0) call exit_with_error(write_message, 1)
       end if
    end if
    if (allocated(opts%export_json)) then
       if ((opts%export_json == '-') .eqv. to_stdout) then
          call write_json_export(results(1:upto), start_epoch, opts%export_json, &
                                 write_status, write_message, primary_metric)
          if (write_status /= 0) call exit_with_error(write_message, 1)
       end if
    end if
    if (allocated(opts%export_csv)) then
       if ((opts%export_csv == '-') .eqv. to_stdout) then
          call write_csv_export(results(1:upto), opts%export_csv, write_status, &
                                write_message, opts%metric_selection)
          if (write_status /= 0) call exit_with_error(write_message, 1)
       end if
    end if
    if (allocated(opts%export_markdown)) then
       if ((opts%export_markdown == '-') .eqv. to_stdout) then
          call write_markup_results(results(1:upto), 1, opts%export_markdown, &
                                    write_status, write_message)
          if (write_status /= 0) call exit_with_error(write_message, 1)
       end if
    end if
    if (allocated(opts%export_orgmode)) then
       if ((opts%export_orgmode == '-') .eqv. to_stdout) then
          call write_markup_results(results(1:upto), 3, opts%export_orgmode, &
                                    write_status, write_message)
          if (write_status /= 0) call exit_with_error(write_message, 1)
       end if
    end if
  end subroutine write_export_set

  subroutine write_markup_results(target_results, kind, path, write_status, write_message)
    type(command_result_t), intent(in) :: target_results(:)
    integer, intent(in) :: kind
    character(len=*), intent(in) :: path
    integer, intent(out) :: write_status
    character(len=:), allocatable, intent(out) :: write_message

    if (allocated(opts%metric_selection(1)%unit_symbol)) then
       select case (kind)
       case (1)
          call write_markdown_export(target_results, path, write_status, write_message, &
               primary_metric, opts%metric_selection(1)%unit_symbol)
       case (2)
          call write_asciidoc_export(target_results, path, write_status, write_message, &
               primary_metric, opts%metric_selection(1)%unit_symbol)
       case default
          call write_orgmode_export(target_results, path, write_status, write_message, &
               primary_metric, opts%metric_selection(1)%unit_symbol)
       end select
    else
       select case (kind)
       case (1)
          call write_markdown_export(target_results, path, write_status, write_message, &
               primary_metric)
       case (2)
          call write_asciidoc_export(target_results, path, write_status, write_message, &
               primary_metric)
       case default
          call write_orgmode_export(target_results, path, write_status, write_message, &
               primary_metric)
       end select
    end if
  end subroutine write_markup_results

  subroutine prepare_child(argv, prepared_command, prep_status, prep_message, &
                           out_kind, out_path)
    type(string_t), intent(in) :: argv(:)
    type(prepared_command_t), intent(inout) :: prepared_command
    integer, intent(out) :: prep_status
    character(len=:), allocatable, intent(out) :: prep_message
    integer, intent(in) :: out_kind
    character(len=*), intent(in) :: out_path
    character(len=:), allocatable :: in_path

    if (allocated(opts%input_path)) then
       in_path = opts%input_path
    else
       in_path = ''
    end if
    call prepare_command(argv, prepared_command, prep_status, prep_message, &
                         opts%input_policy, in_path, out_kind, out_path)
  end subroutine prepare_child

  function command_output_path(command) result(path)
    type(command_t), intent(in) :: command
    character(len=:), allocatable :: path

    if (allocated(command%output_path)) then
       path = command%output_path
    else
       path = ''
    end if
  end function command_output_path

  subroutine set_iteration(index, warmup)
    integer, intent(in) :: index
    logical, intent(in) :: warmup
    character(len=:), allocatable :: value
    integer :: set_status

    value = decimal_text(index)
    if (warmup) value = 'warmup-' // value
    call set_process_environment('HYPERFINE_ITERATION', value, set_status)
    if (set_status /= 0) call exit_with_error("cannot set environment variable 'HYPERFINE_ITERATION'", 1)
  end subroutine set_iteration

  pure function decimal_text(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text
    character(len=16) :: digits
    integer(int64) :: magnitude
    integer :: count, digit, target, source

    if (value == 0) then
       text = '0'
       return
    end if
    magnitude = int(value, int64)
    if (magnitude < 0_int64) magnitude = -magnitude
    count = 0
    do while (magnitude > 0_int64)
       digit = int(mod(magnitude, 10_int64))
       count = count + 1
       digits(count:count) = achar(iachar('0') + digit)
       magnitude = magnitude / 10_int64
    end do
    if (value < 0) then
       allocate(character(len=count + 1) :: text)
       text(1:1) = '-'
       target = 2
    else
       allocate(character(len=count) :: text)
       target = 1
    end if
    do source = count, 1, -1
       text(target:target) = digits(source:source)
       target = target + 1
    end do
  end function decimal_text

  subroutine restore_iteration(value, present)
    character(len=*), intent(in) :: value
    logical, intent(in) :: present
    integer :: restore_status

    if (present) then
       call set_process_environment('HYPERFINE_ITERATION', value, restore_status)
    else
       call unset_process_environment('HYPERFINE_ITERATION', restore_status)
    end if
    if (restore_status /= 0) call exit_with_error("cannot restore environment variable 'HYPERFINE_ITERATION'", 1)
  end subroutine restore_iteration

  subroutine prepare_lifecycle_command(kind, command_text, prepared_command)
    character(len=*), intent(in) :: kind, command_text
    type(prepared_command_t), intent(inout) :: prepared_command
    integer :: prep_status
    character(len=:), allocatable :: prep_message

    if (opts%shell_mode) then
       call build_shell_command(opts%shell_argv, command_text, lifecycle_argv)
    else
       call build_shell_command(default_shell_argv, command_text, lifecycle_argv)
    end if
    call prepare_child(lifecycle_argv, prepared_command, prep_status, prep_message, &
                       opts%commands(cmd_index)%output_policy, &
                       command_output_path(opts%commands(cmd_index)))
    if (prep_status /= 0) then
       call exit_with_error('The ' // kind // ' command failed: Failed to run command ''' // &
            command_text // ''': ' // prep_message // &
            " Append ' || true' to the command if this failure can be ignored.", 1)
    end if
  end subroutine prepare_lifecycle_command

  subroutine run_lifecycle_command(kind, command_text, prepared_command, when_phase, &
                                   when_index, wall_out)
    character(len=*), intent(in) :: kind, command_text
    type(prepared_command_t), intent(in) :: prepared_command
    integer, intent(in) :: when_phase, when_index
    real(real64), intent(out), optional :: wall_out
    integer :: lifecycle_status, lc_exit_code
    logical :: lc_child_valid, lc_signaled, clock_ok_inner
    character(len=:), allocatable :: lifecycle_message
    real(real64) :: lc_start, lc_end

    if (present(wall_out)) then
       lc_start = monotonic_seconds(clock_ok_inner)
       if (.not. clock_ok_inner) then
          call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
       end if
    end if
    call run_prepared_command(prepared_command, lifecycle_status, lifecycle_message, &
                              lc_exit_code, lc_child_valid, child_signaled=lc_signaled)
    if (present(wall_out)) then
       lc_end = monotonic_seconds(clock_ok_inner)
       if (.not. clock_ok_inner) then
          call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
       end if
       wall_out = lc_end - lc_start
    end if
    if (lifecycle_status /= 0) then
       call fail_intermediate(kind, command_text, lifecycle_message, &
            lc_child_valid, lc_exit_code, lc_signaled, when_phase, when_index, &
            lifecycle_status == 2)
    end if
  end subroutine run_lifecycle_command

  subroutine run_preparation_timed(prepared_command, command_text, when_phase, &
                                   when_index, wall_out)
    type(prepared_command_t), intent(in) :: prepared_command
    character(len=*), intent(in) :: command_text
    integer, intent(in) :: when_phase, when_index
    real(real64), intent(out) :: wall_out
    integer :: prep_status, prep_code
    logical :: prep_valid, prep_signaled, clock_ok_inner
    character(len=:), allocatable :: prep_message
    real(real64) :: prep_start, prep_end

    prep_start = monotonic_seconds(clock_ok_inner)
    if (.not. clock_ok_inner) then
       call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
    end if
    call run_prepared_command(prepared_command, prep_status, prep_message, prep_code, &
                              prep_valid, child_signaled=prep_signaled)
    prep_end = monotonic_seconds(clock_ok_inner)
    if (.not. clock_ok_inner) then
       call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
    end if
    wall_out = prep_end - prep_start
    if (prep_status /= 0) then
       call fail_intermediate('preparation', command_text, prep_message, &
            prep_valid, prep_code, prep_signaled, when_phase, when_index, prep_status == 2)
    end if
  end subroutine run_preparation_timed

  subroutine parse_mock_sleep(command_text, value, ok, reason)
    character(len=*), intent(in) :: command_text
    real(real64), intent(out) :: value
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(out) :: reason
    character(len=:), allocatable :: rest
    logical :: had_prefix

    value = 0.0_real64
    ok = .false.
    reason = ''
    rest = command_text
    had_prefix = .false.
    do while (len(rest) >= 6)
       if (rest(1:6) /= 'sleep ') exit
       had_prefix = .true.
       if (len(rest) == 6) then
          rest = ''
       else
          rest = rest(7:)
       end if
    end do
    if (.not. had_prefix) then
       reason = "expected 'sleep <seconds>'"
       return
    end if
    call parse_float_value(rest, value, ok, reason)
  end subroutine parse_mock_sleep

  subroutine run_mock_command(command_text, wall_out)
    character(len=*), intent(in) :: command_text
    real(real64), intent(out) :: wall_out
    logical :: mock_ok_inner
    character(len=:), allocatable :: mock_reason_inner

    call parse_mock_sleep(command_text, wall_out, mock_ok_inner, mock_reason_inner)
    if (.not. mock_ok_inner) then
       call exit_with_error("Invalid --debug-mode command '" // command_text // &
            "': " // mock_reason_inner, 1)
    end if
  end subroutine run_mock_command

  pure function ratio_to_count(ratio) result(count)
    real(real64), intent(in) :: ratio
    integer(int64) :: count

    if (ieee_is_nan(ratio)) then
       count = 0_int64
    else if (ratio <= 0.0_real64) then
       count = 0_int64
    else if (.not. ieee_is_finite(ratio)) then
       count = huge(count)
    else if (ratio >= real(huge(count), real64)) then
       count = huge(count)
    else
       count = int(ratio, int64)
    end if
  end function ratio_to_count

  subroutine fail_intermediate(kind, command_text, run_message, &
                               child_valid_in, child_code, child_signaled_in, &
                               when_phase, when_index, io_error)
    character(len=*), intent(in) :: kind, command_text, run_message
    integer, intent(in) :: child_code, when_phase, when_index
    logical, intent(in) :: child_valid_in, child_signaled_in
    logical, intent(in), optional :: io_error
    character(len=:), allocatable :: cause, inner

    if (present(io_error)) then
       if (io_error) then
          call exit_with_error('The ' // kind // ' command failed: ' // &
               run_message // &
               " Append ' || true' to the command if this failure can be ignored.", 1)
       end if
    end if
    if (.not. child_valid_in) then
       call exit_with_error('The ' // kind // ' command failed: Failed to run command ''' // &
            command_text // ''': ' // run_message // &
            " Append ' || true' to the command if this failure can be ignored.", 1)
    end if
    if (child_signaled_in) then
       cause = 'was terminated by a signal'
    else
       cause = 'terminated with non-zero exit code ' // integer_to_text(child_code)
    end if
    inner = "Command '" // command_text // "' " // cause // ' in ' // &
         when_text(when_phase, when_index) // &
         ". Use the '--show-output' option to debug what went wrong. Append ' || true' " // &
         'to the command if this failure can be ignored.'
    call exit_with_error('The ' // kind // ' command failed: ' // inner, 1)
  end subroutine fail_intermediate

  subroutine apply_command_environment(assignments, saved)
    type(env_assignment_t), intent(in) :: assignments(:)
    type(saved_env_t), allocatable, intent(out) :: saved(:)
    character(len=:), allocatable :: original_value
    logical :: present
    integer :: j, set_status

    allocate(saved(size(assignments)))
    do j = 1, size(assignments)
       saved(j)%name = assignments(j)%name
       call get_process_environment(assignments(j)%name, original_value, present)
       saved(j)%present = present
       saved(j)%value = original_value
       call set_process_environment(assignments(j)%name, assignments(j)%value, set_status)
       if (set_status /= 0) then
          call exit_with_error("cannot set environment variable '" // &
               assignments(j)%name // "'", 1)
       end if
    end do
  end subroutine apply_command_environment

  subroutine restore_command_environment(saved)
    type(saved_env_t), intent(in) :: saved(:)
    integer :: j, restore_status

    do j = size(saved), 1, -1
       if (saved(j)%present) then
          call set_process_environment(saved(j)%name, saved(j)%value, restore_status)
       else
          call unset_process_environment(saved(j)%name, restore_status)
       end if
       if (restore_status /= 0) then
          write(error_unit, '(A)') "hyperfart: warning: cannot restore environment " // &
               "variable '" // saved(j)%name // "'"
          flush(error_unit)
       end if
    end do
  end subroutine restore_command_environment

  subroutine handle_child_result(command_text, run_status, run_message, child_valid_in, &
                                 child_code, child_signaled_in, when_phase, when_index, &
                                 accepted_failure_out, stored_exit_code)
    character(len=*), intent(in) :: command_text, run_message
    integer, intent(in) :: run_status, child_code, when_phase, when_index
    logical, intent(in) :: child_valid_in, child_signaled_in
    logical, intent(out) :: accepted_failure_out
    integer, intent(out) :: stored_exit_code
    character(len=:), allocatable :: cause

    accepted_failure_out = .false.
    stored_exit_code = 0
    if (run_status == 0) return
    if (run_status == 2) then
       call exit_with_error(run_message, 1)
    end if
    if (.not. child_valid_in) then
       call exit_with_error("Failed to run command '" // command_text // "': " // &
            run_message, 1)
    end if
    if (child_code == 0) then
       call exit_with_error("Failed to run command '" // command_text // "': " // &
            run_message, 1)
    end if
    if (child_signaled_in) then
       cause = 'was terminated by a signal'
    else
       cause = 'terminated with non-zero exit code ' // integer_to_text(child_code)
    end if
    select case (opts%failure_mode)
    case (failure_mode_all_nonzero)
       accepted_failure_out = .true.
       stored_exit_code = child_code
    case (failure_mode_codes)
       if (failure_code_listed(child_code, opts%failure_codes)) then
          accepted_failure_out = .true.
          stored_exit_code = child_code
       else
          call fail_benchmark(command_text, cause, when_phase, when_index)
       end if
    case default
       call fail_benchmark(command_text, cause, when_phase, when_index)
    end select
  end subroutine handle_child_result

  subroutine fail_benchmark(command_text, cause, when_phase, when_index)
    character(len=*), intent(in) :: command_text, cause
    integer, intent(in) :: when_phase, when_index
    character(len=:), allocatable :: msg

    msg = "Command '" // command_text // "' " // cause // ' in ' // &
         when_text(when_phase, when_index) // &
         ". Use the '-i'/'--ignore-failure' option if you want to ignore this. " // &
         "Alternatively, use the '--show-output' option to debug what went wrong."
    call exit_with_error(msg, 1)
  end subroutine fail_benchmark

  pure function when_text(phase, index) result(text)
    integer, intent(in) :: phase, index
    character(len=:), allocatable :: text
    select case (phase)
    case (when_phase_warmup)
       if (index == 0) then
          text = 'the first warmup run'
       else
          text = 'warmup iteration ' // integer_to_text(index)
       end if
    case (when_phase_benchmark)
       if (index == 0) then
          text = 'the first benchmark run'
       else
          text = 'benchmark iteration ' // integer_to_text(index)
       end if
    case default
       text = 'a non-benchmark run'
    end select
  end function when_text

  pure function failure_code_listed(code, codes) result(listed)
    integer, intent(in) :: code, codes(:)
    logical :: listed
    integer :: j

    listed = .false.
    do j = 1, size(codes)
       if (codes(j) == code) then
          listed = .true.
          return
       end if
    end do
  end function failure_code_listed

  subroutine calibrate_shell(shell_argv, startup, startup_user, startup_system)
    type(string_t), intent(in) :: shell_argv(:)
    real(real64), intent(out) :: startup, startup_user, startup_system
    type(string_t), allocatable :: argv(:)
    type(prepared_command_t) :: calibration_command
    real(real64) :: sum_time, sum_user, sum_system, t0, t1, cal_user, cal_system
    logical :: ok
    integer :: k, calibration_status
    character(len=:), allocatable :: calibration_message

    allocate(argv(0))
    call build_shell_command(shell_argv, '', argv)
    call prepare_child(argv, calibration_command, calibration_status, &
                       calibration_message, output_null, '')
    if (calibration_status /= 0) then
       call fail_calibration(shell_argv)
    end if
    call progress_start_bar(int(calibration_runs, int64), &
         'Measuring shell spawning time')
    sum_time = 0.0_real64
    sum_user = 0.0_real64
    sum_system = 0.0_real64
    cal_user = 0.0_real64
    cal_system = 0.0_real64
    do k = 1, calibration_runs
       t0 = monotonic_seconds(ok)
       if (.not. ok) then
          call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
       end if
       call run_prepared_command(calibration_command, calibration_status, &
                                 calibration_message, user_seconds=cal_user, &
                                 system_seconds=cal_system)
       t1 = monotonic_seconds(ok)
       if (.not. ok) then
          call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
       end if
       if (calibration_status /= 0) then
          call fail_calibration(shell_argv)
       end if
       sum_time = sum_time + (t1 - t0)
       sum_user = sum_user + cal_user
       sum_system = sum_system + cal_system
       call progress_inc(1_int64)
    end do
    call progress_finish_clear()
    call release_command(calibration_command)
    startup = sum_time / real(calibration_runs, real64)
    startup_user = sum_user / real(calibration_runs, real64)
    startup_system = sum_system / real(calibration_runs, real64)
  end subroutine calibrate_shell

  subroutine fail_calibration(shell_argv)
    type(string_t), intent(in) :: shell_argv(:)
    character(len=:), allocatable :: display
    integer :: k

    display = ''
    do k = 1, size(shell_argv)
       if (k > 1) display = display // ' '
       display = display // shell_quote(shell_argv(k)%s)
    end do
    call exit_with_error("Could not measure shell execution time. Make sure you can run '" // &
         display // ' -c ""''.', 1)
  end subroutine fail_calibration

  subroutine build_shell_command(shell_argv, command_text, argv)
    type(string_t), intent(in) :: shell_argv(:)
    character(len=*), intent(in) :: command_text
    type(string_t), allocatable, intent(out) :: argv(:)
    integer :: k, n

    n = size(shell_argv)
    allocate(argv(n + 2))
    do k = 1, n
       argv(k)%s = shell_argv(k)%s
    end do
    argv(n + 1)%s = '-c'
    argv(n + 2)%s = command_text
  end subroutine build_shell_command

  function get_argument(index) result(arg)
    integer, intent(in) :: index
    character(len=:), allocatable :: arg
    integer :: length, arg_status

    call get_command_argument(index, length=length, status=arg_status)
    if (arg_status /= 0) then
       allocate(character(len=0) :: arg)
       return
    end if
    allocate(character(len=length) :: arg)
    call get_command_argument(index, arg)
  end function get_argument

  subroutine exit_with_error(err_message, code)
    character(len=*), intent(in) :: err_message
    integer, intent(in) :: code

    call progress_abort()
    if (diagnostic_color_enabled) then
       write(error_unit, '(A)') achar(27) // '[31mError:' // achar(27) // &
            '[0m ' // err_message
    else
       write(error_unit, '(A)') 'Error: ' // err_message
    end if
    flush(error_unit)
    flush(output_unit)
    call terminate_process(code)
  end subroutine exit_with_error

  subroutine exit_with_parse_error(err_message)
    character(len=*), intent(in) :: err_message

    call progress_abort()
    write(error_unit, '(A)') err_message
    flush(error_unit)
    flush(output_unit)
    call terminate_process(2)
  end subroutine exit_with_parse_error

end program hyperfart
