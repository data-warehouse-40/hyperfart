program hyperfart
  use, intrinsic :: iso_fortran_env, only: real64, int64, output_unit, error_unit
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
                       stdout_is_tty, stdout_width
  use statistics_mod, only: mean, median, sample_stddev, minimum_value, maximum_value, &
                            mean_ci95, cohens_d
  use outliers_mod, only: count_outliers, is_initial_outlier
  use metrics_mod, only: metric_count, metric_wall_clock, metric_cpu, metric_user, &
                         metric_system, metric_memory_peak_resident, metric_cpu_cycles, &
                         metric_branch_misses, metric_selection_t, &
                         check_metric_availability
  use report_mod, only: command_result_t, env_pair_t, render_report, &
                        write_report_text, warning_fast_shell_message, &
                        warning_ignored_failure_message, &
                        warning_initial_outlier_message, format_warning_line, &
                        should_warn_fast_shell, should_warn_ignored_failure, &
                        compact_width_threshold
  use export_mod, only: write_json_export, write_csv_export, write_markdown_export, &
                        write_asciidoc_export, write_orgmode_export, &
                        create_export_file, current_epoch
  implicit none

  type :: saved_env_t
    character(len=:), allocatable :: name
    character(len=:), allocatable :: value
    logical :: present = .false.
  end type saved_env_t

  integer, parameter :: calibration_runs = 50

  type(cli_options_t) :: opts
  type(prepared_command_t) :: prepared
  type(prepared_command_t) :: prepared_prepare
  type(prepared_command_t) :: prepared_setup
  type(prepared_command_t) :: prepared_conclude
  type(prepared_command_t) :: prepared_cleanup
  type(string_t), allocatable :: raw_args(:)
  type(string_t), allocatable :: shell_command_argv(:)
  type(string_t), allocatable :: prepare_argv(:)
  type(string_t), allocatable :: lifecycle_argv(:)
  type(string_t), allocatable :: default_shell_argv(:)
  type(command_result_t), allocatable :: results(:)
  type(saved_env_t), allocatable :: saved_env(:)
  real(real64), allocatable :: run_metric_samples(:,:)
  integer(int64), allocatable :: run_counter_samples(:,:)
  logical, allocatable :: run_metric_present(:,:)
  integer(int64) :: run_counters(5)
  logical :: run_counter_present(5), run_present(metric_count)
  logical :: check_ok, collect_counters
  character(len=:), allocatable :: check_message
  integer :: counter_index
  integer, allocatable :: run_exit_codes(:)
  character(len=:), allocatable :: message
  character(len=:), allocatable :: shell_operator
  character(len=:), allocatable :: saved_iteration
  real(real64) :: t_start, t_end, shell_startup
  real(real64) :: shell_startup_user, shell_startup_system
  real(real64) :: run_wall, run_user, run_system, run_cpu, run_rss
  real(real64) :: initial_wall, initial_user, initial_system, initial_rss
  real(real64) :: prep_wall, conclusion_wall, prep_overhead, conclusion_overhead
  real(real64) :: executor_overhead, min_time_ratio, mock_shell_time
  real(real64) :: step_wall
  integer(int64) :: start_epoch
  integer(int64) :: runs_in_min_time, selected_count_i64
  integer(int64) :: initial_counters(5)
  logical :: initial_counter_present(5), initial_present(metric_count)
  integer :: initial_stored_code, selected_count
  logical :: initial_accepted_failure, mock_ok
  character(len=:), allocatable :: mock_reason
  logical :: clock_ok, has_prepare, has_setup, has_conclude, has_cleanup
  logical :: child_valid, accepted_failure
  logical :: iteration_present
  integer :: argc, i, cmd_index, run_index, status, spawn_status, metric_index
  integer :: env_index
  integer :: child_exit_code, stored_code, ignored_failures, primary_metric
  logical :: child_signaled
  integer :: style_option, report_status, width_value
  integer :: warmup_ignored_failures
  logical :: style_enabled, color_enabled, warning_color_enabled, compact_report
  logical :: stdout_tty, width_ok, any_inherit_output, term_present, no_color_present
  logical :: clicolor_present, clicolor_force_present
  logical :: wall_selected, warn_fast, warn_ignored, warn_outlier, initial_outlier
  character(len=:), allocatable :: style_raw, term_value, no_color_value
  character(len=:), allocatable :: clicolor_value, clicolor_force_value
  character(len=:), allocatable :: report_text, report_message
  real(real64) :: min_wall

  argc = command_argument_count()
  allocate(raw_args(argc))
  do i = 1, argc
     raw_args(i)%s = get_argument(i)
  end do

  call parse_cli(raw_args, opts, status, message, platform_kind)
  if (status == 1) then
     call exit_with_error(message, 1)
  else if (status == 2) then
     call exit_with_parse_error(message)
  end if

  if (opts%show_help) then
     write(output_unit, '(A)') usage_text()
     flush(output_unit)
     call terminate_process(0)
  end if

  if (opts%show_version) then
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
  any_inherit_output = .false.
  do cmd_index = 1, size(opts%commands)
     if (opts%commands(cmd_index)%output_policy == output_inherit) &
          any_inherit_output = .true.
  end do
  call get_process_environment('TERM', term_value, term_present)
  call get_process_environment('NO_COLOR', no_color_value, no_color_present)
  call get_process_environment('CLICOLOR', clicolor_value, clicolor_present)
  call get_process_environment('CLICOLOR_FORCE', clicolor_force_value, &
                               clicolor_force_present)
  if (allocated(opts%style)) then
     style_raw = opts%style
  else
     style_raw = ''
  end if
  style_option = resolve_output_style(style_raw, opts%style_given, stdout_tty, &
       any_inherit_output, term_present, term_value, no_color_present, &
       no_color_value)
  style_enabled = style_option /= output_style_none
  color_enabled = style_option == output_style_full .or. &
       style_option == output_style_color
  warning_color_enabled = warning_colors_enabled(style_option, stdout_tty, &
       clicolor_present, clicolor_value, clicolor_force_present, &
       clicolor_force_value, no_color_present)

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
     call apply_command_environment(opts%commands(cmd_index)%env, saved_env)
     call get_process_environment('HYPERFINE_ITERATION', saved_iteration, iteration_present)
     if (.not. opts%debug_mode) then
        if (opts%shell_mode) then
           call build_shell_command(opts%shell_argv, opts%commands(cmd_index)%text, &
                                    shell_command_argv)
           call prepare_child(shell_command_argv, prepared, spawn_status, message, &
                              opts%commands(cmd_index)%output_policy, &
                              command_output_path(opts%commands(cmd_index)))
        else
           call prepare_child(opts%commands(cmd_index)%argv, prepared, spawn_status, &
                              message, opts%commands(cmd_index)%output_policy, &
                              command_output_path(opts%commands(cmd_index)))
        end if
        if (spawn_status /= 0) then
           call exit_with_error("Failed to run command '" // &
                opts%commands(cmd_index)%text // "': " // message, 1)
        end if
     end if

     has_prepare = opts%commands(cmd_index)%has_prepare
     if (has_prepare .and. .not. opts%debug_mode) then
        if (opts%shell_mode) then
           call build_shell_command(opts%shell_argv, opts%commands(cmd_index)%prepare_text, &
                                    prepare_argv)
        else
           call build_shell_command(default_shell_argv, &
                                    opts%commands(cmd_index)%prepare_text, prepare_argv)
        end if
        call prepare_child(prepare_argv, prepared_prepare, spawn_status, message, &
                           opts%commands(cmd_index)%output_policy, &
                           command_output_path(opts%commands(cmd_index)))
        if (spawn_status /= 0) then
           call exit_with_error('The preparation command failed: Failed to run command ''' // &
                opts%commands(cmd_index)%prepare_text // ''': ' // message // &
                " Append ' || true' to the command if this failure can be ignored.", 1)
        end if
     end if

     has_setup = opts%commands(cmd_index)%has_setup
     has_conclude = opts%commands(cmd_index)%has_conclude
     has_cleanup = opts%commands(cmd_index)%has_cleanup
     if (.not. opts%debug_mode) then
        if (has_setup) then
           call prepare_lifecycle_command('setup', opts%commands(cmd_index)%setup_text, &
                                          prepared_setup)
        end if
        if (has_conclude) then
           call prepare_lifecycle_command('conclusion', opts%commands(cmd_index)%conclude_text, &
                                          prepared_conclude)
        end if
        if (has_cleanup) then
           call prepare_lifecycle_command('cleanup', opts%commands(cmd_index)%cleanup_text, &
                                          prepared_cleanup)
        end if
     end if

     if (has_setup) then
        if (opts%debug_mode) then
           call run_mock_command(opts%commands(cmd_index)%setup_text, step_wall)
        else
           call run_lifecycle_command('setup', opts%commands(cmd_index)%setup_text, &
                                      prepared_setup, 'a non-benchmark run')
        end if
     end if

     warmup_ignored_failures = 0
     do run_index = 1, opts%warmup
        call set_iteration(run_index - 1, .true.)
        if (has_prepare) then
           if (opts%debug_mode) then
              call run_mock_command(opts%commands(cmd_index)%prepare_text, step_wall)
           else
              call run_preparation_timed(prepared_prepare, &
                   opts%commands(cmd_index)%prepare_text, warmup_when(run_index - 1), &
                   step_wall)
           end if
        end if
        if (opts%debug_mode) then
           call run_mock_command(opts%commands(cmd_index)%text, step_wall)
        else
           call run_prepared_command(prepared, spawn_status, message, child_exit_code, &
                                     child_valid, child_signaled=child_signaled)
           call handle_child_result(opts%commands(cmd_index)%text, spawn_status, message, &
                                    child_valid, child_exit_code, child_signaled, &
                                    warmup_when(run_index - 1), accepted_failure, &
                                    stored_code)
           if (accepted_failure) warmup_ignored_failures = warmup_ignored_failures + 1
        end if
        if (has_conclude) then
           if (opts%debug_mode) then
              call run_mock_command(opts%commands(cmd_index)%conclude_text, step_wall)
           else
              call run_lifecycle_command('conclusion', &
                   opts%commands(cmd_index)%conclude_text, prepared_conclude, &
                   warmup_when(run_index - 1))
           end if
        end if
     end do

     ! Initial recorded run at iteration 0 with preparation and conclusion
     ! overheads measured around it.
     call set_iteration(0, .false.)
     if (has_prepare) then
        if (opts%debug_mode) then
           call run_mock_command(opts%commands(cmd_index)%prepare_text, prep_wall)
        else
           call run_preparation_timed(prepared_prepare, &
                opts%commands(cmd_index)%prepare_text, benchmark_when(0), prep_wall)
        end if
        if (opts%shell_mode) prep_wall = clamp_adjusted_time(prep_wall, shell_startup)
        prep_overhead = prep_wall + executor_overhead
     else
        prep_overhead = 0.0_real64
     end if

     initial_counters = 0_int64
     initial_counter_present = .false.
     if (opts%debug_mode) then
        call run_mock_command(opts%commands(cmd_index)%text, initial_wall)
        initial_user = 0.0_real64
        initial_system = 0.0_real64
        initial_rss = 0.0_real64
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
        call run_prepared_command(prepared, spawn_status, message, child_exit_code, &
                                  child_valid, initial_user, initial_system, initial_rss, &
                                  child_signaled, collect_counters=collect_counters, &
                                  counter_values=initial_counters, &
                                  counter_present=initial_counter_present)
        t_end = monotonic_seconds(clock_ok)
        if (.not. clock_ok) then
           call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
        end if
        initial_wall = t_end - t_start
        if (opts%shell_mode) then
           initial_wall = clamp_adjusted_time(initial_wall, shell_startup)
           initial_user = clamp_adjusted_time(initial_user, shell_startup_user)
           initial_system = clamp_adjusted_time(initial_system, shell_startup_system)
        end if
     end if
     call handle_child_result(opts%commands(cmd_index)%text, spawn_status, message, &
                              child_valid, child_exit_code, child_signaled, &
                              benchmark_when(0), initial_accepted_failure, &
                              initial_stored_code)
     ignored_failures = 0
     if (initial_accepted_failure) ignored_failures = 1
     initial_present = .false.
     initial_present(1:metric_memory_peak_resident) = .true.
     initial_present(metric_cpu_cycles:metric_branch_misses) = &
          initial_counter_present(1:5)
     call check_metric_availability(opts%metric_selection, initial_present, &
          opts%commands(cmd_index)%text, opts%skip_unavailable_metrics, &
          check_ok, check_message)
     if (.not. check_ok) call exit_with_error(check_message, 1)

     if (has_conclude) then
        if (opts%debug_mode) then
           call run_mock_command(opts%commands(cmd_index)%conclude_text, conclusion_wall)
        else
           call run_lifecycle_command('conclusion', &
                opts%commands(cmd_index)%conclude_text, prepared_conclude, &
                benchmark_when(0), wall_out=conclusion_wall)
        end if
        if (opts%shell_mode) &
             conclusion_wall = clamp_adjusted_time(conclusion_wall, shell_startup)
        conclusion_overhead = conclusion_wall + executor_overhead
     else
        conclusion_overhead = 0.0_real64
     end if

     min_time_ratio = opts%min_benchmarking_time / &
          (initial_wall + executor_overhead + prep_overhead + conclusion_overhead)
     runs_in_min_time = ratio_to_count(min_time_ratio)
     selected_count_i64 = max(runs_in_min_time, opts%min_runs)
     if (opts%max_runs_set) selected_count_i64 = min(selected_count_i64, opts%max_runs)
     selected_count = int(selected_count_i64)

     allocate(run_metric_samples(max(selected_count, 1), metric_count))
     allocate(run_counter_samples(max(selected_count, 1), 5))
     allocate(run_metric_present(max(selected_count, 1), metric_count))
     allocate(run_exit_codes(max(selected_count, 1)))
     run_metric_samples = 0.0_real64
     run_counter_samples = 0_int64
     run_metric_present = .false.
     run_exit_codes = 0

     run_exit_codes(1) = initial_stored_code
     run_cpu = initial_user + initial_system
     run_metric_samples(1, metric_wall_clock) = initial_wall
     run_metric_samples(1, metric_cpu) = run_cpu
     run_metric_samples(1, metric_user) = initial_user
     run_metric_samples(1, metric_system) = initial_system
     run_metric_samples(1, metric_memory_peak_resident) = initial_rss
     run_counter_samples(1, 1:5) = initial_counters
     do counter_index = 1, 5
        if (initial_counter_present(counter_index)) then
           run_metric_samples(1, metric_cpu_cycles + counter_index - 1) = &
                real(initial_counters(counter_index), real64)
        else
           run_metric_samples(1, metric_cpu_cycles + counter_index - 1) = 0.0_real64
        end if
     end do
     run_metric_present(1, 1:metric_memory_peak_resident) = .true.
     run_metric_present(1, metric_cpu_cycles:metric_branch_misses) = &
          initial_counter_present(1:5)

     do run_index = 2, selected_count
        call set_iteration(run_index - 1, .false.)
        if (has_prepare) then
           if (opts%debug_mode) then
              call run_mock_command(opts%commands(cmd_index)%prepare_text, step_wall)
           else
              call run_preparation_timed(prepared_prepare, &
                   opts%commands(cmd_index)%prepare_text, &
                   benchmark_when(run_index - 1), step_wall)
           end if
        end if
        run_counters = 0_int64
        run_counter_present = .false.
        if (opts%debug_mode) then
           call run_mock_command(opts%commands(cmd_index)%text, run_wall)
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
           call run_prepared_command(prepared, spawn_status, message, child_exit_code, &
                                     child_valid, run_user, run_system, run_rss, &
                                     child_signaled, collect_counters=collect_counters, &
                                     counter_values=run_counters, &
                                     counter_present=run_counter_present)
           t_end = monotonic_seconds(clock_ok)
           if (.not. clock_ok) then
              call exit_with_error('clock_gettime(CLOCK_MONOTONIC) failed', 1)
           end if
           run_wall = t_end - t_start
           if (opts%shell_mode) then
              run_wall = clamp_adjusted_time(run_wall, shell_startup)
              run_user = clamp_adjusted_time(run_user, shell_startup_user)
              run_system = clamp_adjusted_time(run_system, shell_startup_system)
           end if
        end if
        call handle_child_result(opts%commands(cmd_index)%text, spawn_status, message, &
                                 child_valid, child_exit_code, child_signaled, &
                                 benchmark_when(run_index - 1), accepted_failure, &
                                 stored_code)
        if (accepted_failure) ignored_failures = ignored_failures + 1
        run_exit_codes(run_index) = stored_code
        run_cpu = run_user + run_system
        run_metric_samples(run_index, metric_wall_clock) = run_wall
        run_metric_samples(run_index, metric_cpu) = run_cpu
        run_metric_samples(run_index, metric_user) = run_user
        run_metric_samples(run_index, metric_system) = run_system
        run_metric_samples(run_index, metric_memory_peak_resident) = run_rss
        run_counter_samples(run_index, 1:5) = run_counters
        do counter_index = 1, 5
           if (run_counter_present(counter_index)) then
              run_metric_samples(run_index, metric_cpu_cycles + counter_index - 1) = &
                   real(run_counters(counter_index), real64)
           else
              run_metric_samples(run_index, metric_cpu_cycles + counter_index - 1) = &
                   0.0_real64
           end if
        end do
        run_metric_present(run_index, 1:metric_memory_peak_resident) = .true.
        run_metric_present(run_index, metric_cpu_cycles:metric_branch_misses) = &
             run_counter_present(1:5)
        run_present = run_metric_present(run_index, :)
        call check_metric_availability(opts%metric_selection, run_present, &
             opts%commands(cmd_index)%text, opts%skip_unavailable_metrics, &
             check_ok, check_message)
        if (.not. check_ok) call exit_with_error(check_message, 1)
        if (has_conclude) then
           if (opts%debug_mode) then
              call run_mock_command(opts%commands(cmd_index)%conclude_text, step_wall)
           else
              call run_lifecycle_command('conclusion', &
                   opts%commands(cmd_index)%conclude_text, prepared_conclude, &
                   benchmark_when(run_index - 1))
           end if
        end if
     end do
     call restore_iteration(saved_iteration, iteration_present)

     results(cmd_index)%command_text = opts%commands(cmd_index)%text
     if (allocated(opts%commands(cmd_index)%base_name)) then
        if (opts%commands(cmd_index)%base_name /= &
            opts%commands(cmd_index)%text) then
           results(cmd_index)%name = opts%commands(cmd_index)%base_name
        end if
     end if
     results(cmd_index)%display_text = opts%commands(cmd_index)%display_text
     results(cmd_index)%parameters = opts%commands(cmd_index)%parameters
     allocate(results(cmd_index)%counter_samples(selected_count, 5))
     results(cmd_index)%counter_samples = run_counter_samples(1:selected_count, :)
     allocate(results(cmd_index)%metric_present(selected_count, metric_count))
     results(cmd_index)%metric_present = run_metric_present(1:selected_count, :)
     if (size(opts%commands(cmd_index)%env) > 0) then
        allocate(results(cmd_index)%environment(size(opts%commands(cmd_index)%env)))
        do env_index = 1, size(opts%commands(cmd_index)%env)
           results(cmd_index)%environment(env_index)%name = &
                opts%commands(cmd_index)%env(env_index)%name
           results(cmd_index)%environment(env_index)%value = &
                opts%commands(cmd_index)%env(env_index)%value
        end do
     end if
     do metric_index = 1, metric_count
        allocate(results(cmd_index)%metrics(metric_index)%samples(selected_count))
        results(cmd_index)%metrics(metric_index)%samples = &
             run_metric_samples(1:selected_count, metric_index)
        results(cmd_index)%metrics(metric_index)%mean = &
             mean(results(cmd_index)%metrics(metric_index)%samples)
        results(cmd_index)%metrics(metric_index)%stddev = &
             sample_stddev(results(cmd_index)%metrics(metric_index)%samples)
        results(cmd_index)%metrics(metric_index)%median = &
             median(results(cmd_index)%metrics(metric_index)%samples)
        results(cmd_index)%metrics(metric_index)%minimum = &
             minimum_value(results(cmd_index)%metrics(metric_index)%samples)
        results(cmd_index)%metrics(metric_index)%maximum = &
             maximum_value(results(cmd_index)%metrics(metric_index)%samples)
        results(cmd_index)%metrics(metric_index)%outliers = &
             count_outliers(results(cmd_index)%metrics(metric_index)%samples)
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
     if (style_enabled) then
        if (cmd_index > 1) then
           call render_report(results(cmd_index), report_text, &
                selection=opts%metric_selection, index=cmd_index, &
                reference=results(1), skip_unavailable=opts%skip_unavailable_metrics, &
                color_enabled=color_enabled, compact=compact_report, &
                include_separator=.false., status=report_status, &
                message=report_message)
        else
           call render_report(results(cmd_index), report_text, &
                selection=opts%metric_selection, index=cmd_index, &
                skip_unavailable=opts%skip_unavailable_metrics, &
                color_enabled=color_enabled, compact=compact_report, &
                include_separator=.false., status=report_status, &
                message=report_message)
        end if
        if (report_status /= 0) call exit_with_error(report_message, 1)
        call write_report_text(output_unit, report_text)
        flush(output_unit)
     end if

     min_wall = huge(1.0_real64)
     do run_index = 1, size(results(cmd_index)%metrics(metric_wall_clock)%samples)
        min_wall = min(min_wall, &
             results(cmd_index)%metrics(metric_wall_clock)%samples(run_index))
     end do
     wall_selected = .false.
     do metric_index = 1, size(opts%metric_selection)
        if (opts%metric_selection(metric_index)%metric == metric_wall_clock) &
             wall_selected = .true.
     end do
     warn_fast = should_warn_fast_shell(wall_selected, opts%shell_mode, &
          opts%debug_mode, min_wall)
     warn_ignored = should_warn_ignored_failure(ignored_failures, &
          warmup_ignored_failures)
     initial_outlier = is_initial_outlier( &
          results(cmd_index)%metrics(primary_metric)%samples)
     warn_outlier = initial_outlier
     if (warn_fast .or. warn_ignored .or. warn_outlier) then
        write(error_unit, '(A)') ' '
        if (warn_fast) then
           write(error_unit, '(A)') format_warning_line( &
                warning_fast_shell_message(), warning_color_enabled)
        end if
        if (warn_ignored) then
           write(error_unit, '(A)') format_warning_line( &
                warning_ignored_failure_message(), warning_color_enabled)
        end if
        if (warn_outlier) then
           write(error_unit, '(A)') format_warning_line( &
                warning_initial_outlier_message(opts%metric_selection(1), &
                     results(cmd_index)%metrics(primary_metric)%samples(1), &
                     opts%warmup > 0, opts%commands(cmd_index)%has_prepare), &
                warning_color_enabled)
        end if
        flush(error_unit)
     end if

     if (style_enabled) then
        write(output_unit, '(A)') ' '
        flush(output_unit)
     end if

     if (has_cleanup) then
        if (opts%debug_mode) then
           call run_mock_command(opts%commands(cmd_index)%cleanup_text, step_wall)
        else
           call run_lifecycle_command('cleanup', opts%commands(cmd_index)%cleanup_text, &
                                      prepared_cleanup, 'a non-benchmark run')
        end if
     end if
     if (.not. opts%debug_mode) then
        call release_command(prepared)
        if (has_prepare) call release_command(prepared_prepare)
        if (has_setup) call release_command(prepared_setup)
        if (has_conclude) call release_command(prepared_conclude)
        if (has_cleanup) call release_command(prepared_cleanup)
     end if
     call restore_command_environment(saved_env)
     call write_export_set(cmd_index, .false.)
  end do

  call write_export_set(size(opts%commands), .true.)

  call terminate_process(0)

contains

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
    character(len=32) :: number
    character(len=:), allocatable :: value
    integer :: set_status

    write(number, '(I0)') index
    value = trim(number)
    if (warmup) value = 'warmup-' // value
    call set_process_environment('HYPERFINE_ITERATION', value, set_status)
    if (set_status /= 0) call exit_with_error("cannot set environment variable 'HYPERFINE_ITERATION'", 1)
  end subroutine set_iteration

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

  subroutine run_lifecycle_command(kind, command_text, prepared_command, when_phrase, &
                                   wall_out)
    character(len=*), intent(in) :: kind, command_text, when_phrase
    type(prepared_command_t), intent(in) :: prepared_command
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
            lc_child_valid, lc_exit_code, lc_signaled, when_phrase, &
            lifecycle_status == 2)
    end if
  end subroutine run_lifecycle_command

  subroutine run_preparation_timed(prepared_command, command_text, when_phrase, wall_out)
    type(prepared_command_t), intent(in) :: prepared_command
    character(len=*), intent(in) :: command_text, when_phrase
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
            prep_valid, prep_code, prep_signaled, when_phrase, prep_status == 2)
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
                               when_phrase, io_error)
    character(len=*), intent(in) :: kind, command_text, run_message, when_phrase
    integer, intent(in) :: child_code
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
       cause = 'terminated with non-zero exit code ' // int_text(child_code)
    end if
    inner = "Command '" // command_text // "' " // cause // ' in ' // when_phrase // &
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
                                 child_code, child_signaled_in, when_phrase, &
                                 accepted_failure_out, stored_exit_code)
    character(len=*), intent(in) :: command_text, run_message, when_phrase
    integer, intent(in) :: run_status, child_code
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
       cause = 'terminated with non-zero exit code ' // int_text(child_code)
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
          call fail_benchmark(command_text, cause, when_phrase)
       end if
    case default
       call fail_benchmark(command_text, cause, when_phrase)
    end select
  end subroutine handle_child_result

  subroutine fail_benchmark(command_text, cause, when_phrase)
    character(len=*), intent(in) :: command_text, cause, when_phrase
    character(len=:), allocatable :: msg

    msg = "Command '" // command_text // "' " // cause // ' in ' // when_phrase // &
         ". Use the '-i'/'--ignore-failure' option if you want to ignore this. " // &
         "Alternatively, use the '--show-output' option to debug what went wrong."
    call exit_with_error(msg, 1)
  end subroutine fail_benchmark

  pure function warmup_when(index) result(text)
    integer, intent(in) :: index
    character(len=:), allocatable :: text
    if (index == 0) then
       text = 'the first warmup run'
    else
       text = 'warmup iteration ' // int_text(index)
    end if
  end function warmup_when

  pure function benchmark_when(index) result(text)
    integer, intent(in) :: index
    character(len=:), allocatable :: text
    if (index == 0) then
       text = 'the first benchmark run'
    else
       text = 'benchmark iteration ' // int_text(index)
    end if
  end function benchmark_when

  pure function int_text(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer
    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int_text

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
    end do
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

    write(error_unit, '(A)') 'Error: ' // err_message
    flush(error_unit)
    flush(output_unit)
    call terminate_process(code)
  end subroutine exit_with_error

  subroutine exit_with_parse_error(err_message)
    character(len=*), intent(in) :: err_message

    write(error_unit, '(A)') err_message
    flush(error_unit)
    flush(output_unit)
    call terminate_process(2)
  end subroutine exit_with_parse_error

end program hyperfart
