program hyperfart_plot
  use, intrinsic :: iso_fortran_env, only: real64, output_unit, error_unit
  use, intrinsic :: iso_c_binding, only: c_int, c_ptr, c_char, c_size_t, &
       c_associated, c_null_char
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite, &
       ieee_set_flag, ieee_overflow
  use plot_json_mod, only: plot_document_t, parse_export_json, read_text_file, &
                           result_display_name
  use plot_stats_mod, only: summary_stats_t, welch_result_t, compute_summary, &
                            welch_t_test, cohens_d_effect, &
                            is_time_metric, convert_time_value, &
                            moving_average_width_min, moving_average_width_max, &
                            default_moving_average_width, compute_moving_average, &
                            percentiles_t, compute_percentiles, &
                            whisker_t, compute_whisker, stable_median_order, &
                            histogram_lower_bound_valid, &
                            histogram_upper_bound_valid, &
                            histogram_range_valid, &
                            comparison_data_t, comparison_label_t, &
                            parametrized_data_t, &
                            split_label_list, label_item_t, label_list_ok, &
                            label_list_empty, label_list_empty_element, &
                            label_list_duplicate, parametrized_file_label, &
                            file_basename, &
                            reference_metric_info, &
                            reference_metric_axis_label, &
                            reference_metric_scale_values
  use plot_render_mod, only: histogram_t, command_histogram_t, &
                             compute_histogram, render_terminal_histogram, &
                             render_svg_histogram, progression_t, &
                             command_progression_t, &
                             render_terminal_progression, &
                             render_svg_progression, command_whisker_t, &
                             render_terminal_whisker, render_svg_whisker, &
                             render_terminal_comparison, &
                             render_svg_comparison, &
                             render_terminal_parametrized, &
                             render_svg_parametrized, &
                             render_html_document, &
                             json_command_record, json_file_record, &
                             json_comparison_member, &
                             json_parametrized_member, &
                             json_summary_document
  implicit none

  interface
    subroutine c_exit(status) bind(c, name='exit')
      import :: c_int
      integer(c_int), value :: status
    end subroutine c_exit

    function c_fopen(path, mode) bind(c, name='fopen') result(stream)
      import :: c_char, c_ptr
      character(kind=c_char), intent(in) :: path(*)
      character(kind=c_char), intent(in) :: mode(*)
      type(c_ptr) :: stream
    end function c_fopen

    function c_fwrite(ptr, size, nmemb, stream) bind(c, name='fwrite') result(written)
      import :: c_char, c_ptr, c_size_t
      character(kind=c_char), intent(in) :: ptr(*)
      integer(c_size_t), value :: size, nmemb
      type(c_ptr), value :: stream
      integer(c_size_t) :: written
    end function c_fwrite

    function c_fflush(stream) bind(c, name='fflush') result(rc)
      import :: c_int, c_ptr
      type(c_ptr), value :: stream
      integer(c_int) :: rc
    end function c_fflush

    function c_fclose(stream) bind(c, name='fclose') result(rc)
      import :: c_int, c_ptr
      type(c_ptr), value :: stream
      integer(c_int) :: rc
    end function c_fclose
  end interface

  type :: path_arg_t
    character(len=:), allocatable :: value
  end type path_arg_t

  type :: command_analysis_t
    type(summary_stats_t) :: stats
    type(welch_result_t) :: welch
    real(real64) :: cohens_d_value = 0.0_real64
    logical :: cohens_d_valid = .false.
  end type command_analysis_t

  type :: file_analysis_t
    character(len=:), allocatable :: path
    type(plot_document_t) :: doc
    type(command_analysis_t), allocatable :: commands(:)
  end type file_analysis_t

  integer :: argc, i, nfiles, file_index, cmd_index, rcount
  integer :: metric_count, metric_index, selection_count, analysis_index
  character(len=:), allocatable :: arg, errmsg, text
  logical :: arg_ok, ok, d_valid
  logical :: histogram_requested, bins_set, min_value_set, max_value_set
  logical :: log_count_requested
  logical :: labels_set, benchmark_names_set, titles_set
  logical :: log_x_requested
  logical :: log_y_requested
  logical :: svg_set, html_set, title_set, summary_set
  logical :: progression_requested, moving_average_width_set, no_moving_average
  logical :: whisker_requested, comparison_requested, parametrized_requested
  logical :: sort_by_median
  logical :: percentiles_requested
  logical :: time_unit_set, time_unit_milliseconds
  logical :: reference_metrics_requested
  logical :: chart_output_set
  logical :: metric_found
  integer :: svg_selector_count
  integer :: bins_count, moving_average_width
  character(len=:), allocatable :: svg_path, html_path, chart_option, title
  character(len=:), allocatable :: chart_path, summary_path, summary_text
  type(path_arg_t), allocatable :: files(:), metric_names(:)
  type(path_arg_t), allocatable :: labels(:), benchmark_names(:), titles(:)
  character(len=:), allocatable :: duplicate_value
  type(file_analysis_t), allocatable :: analyses(:)
  type(comparison_data_t) :: comparison
  type(parametrized_data_t) :: parametrized
  real(real64) :: d_value, min_value, max_value

  allocate(character(len=0) :: arg, errmsg, text, svg_path, &
           html_path, chart_option, title, chart_path, duplicate_value, &
           summary_path, summary_text)
  argc = command_argument_count()
  allocate(files(max(0, argc)))
  allocate(metric_names(max(0, argc)))
  nfiles = 0
  metric_count = 0
  histogram_requested = .false.
  log_count_requested = .false.
  labels_set = .false.
  benchmark_names_set = .false.
  titles_set = .false.
  log_x_requested = .false.
  log_y_requested = .false.
  bins_set = .false.
  bins_count = 10
  min_value_set = .false.
  min_value = 0.0_real64
  max_value_set = .false.
  max_value = 0.0_real64
  progression_requested = .false.
  whisker_requested = .false.
  sort_by_median = .false.
  comparison_requested = .false.
  parametrized_requested = .false.
  percentiles_requested = .false.
  time_unit_set = .false.
  time_unit_milliseconds = .false.
  reference_metrics_requested = .false.
  moving_average_width_set = .false.
  moving_average_width = 0
  no_moving_average = .false.
  svg_set = .false.
  svg_path = ''
  html_set = .false.
  html_path = ''
  title_set = .false.
  title = ''
  summary_set = .false.
  summary_path = ''

  i = 1
  do while (i <= argc)
     call get_argument(i, arg, arg_ok)
     if (.not. arg_ok) call fail_cli('could not read command-line argument')
     if (arg == '--help') then
        call print_help()
        call exit_with_code(0)
     else if (arg == '--version') then
        write(output_unit, '(A)') 'hyperfart-plot 0.1.0'
        flush(output_unit)
        call exit_with_code(0)
     else if (arg == '--metric') then
        if (i == argc) call fail_cli("option '--metric' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        call add_metric(arg)
     else if (len(arg) >= 9 .and. arg(1:9) == '--metric=') then
        if (len(arg) > 9) then
           call add_metric(arg(10:))
        else
           call add_metric('')
        end if
     else if (arg == '--time-unit') then
        if (time_unit_set) then
           call fail_cli("option '--time-unit' specified more than once")
        end if
        if (i == argc) call fail_cli("option '--time-unit' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        call parse_time_unit_value(arg, time_unit_milliseconds)
        time_unit_set = .true.
     else if (len(arg) >= 12 .and. arg(1:12) == '--time-unit=') then
        if (time_unit_set) then
           call fail_cli("option '--time-unit' specified more than once")
        end if
        if (len(arg) > 12) then
           call parse_time_unit_value(arg(13:), time_unit_milliseconds)
        else
           call parse_time_unit_value('', time_unit_milliseconds)
        end if
        time_unit_set = .true.
     else if (arg == '--histogram') then
        if (histogram_requested) then
           call fail_cli("option '--histogram' specified more than once")
        end if
        histogram_requested = .true.
     else if (arg == '--progression') then
        if (progression_requested) then
           call fail_cli("option '--progression' specified more than once")
        end if
        progression_requested = .true.
     else if (arg == '--whisker') then
        if (whisker_requested) then
           call fail_cli("option '--whisker' specified more than once")
        end if
        whisker_requested = .true.
     else if (arg == '--sort-by') then
        if (sort_by_median) then
           call fail_cli("option '--sort-by' specified more than once")
        end if
        if (i == argc) call fail_cli("option '--sort-by' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        call parse_sort_by_value(arg)
        sort_by_median = .true.
     else if (len(arg) >= 10 .and. arg(1:10) == '--sort-by=') then
        if (sort_by_median) then
           call fail_cli("option '--sort-by' specified more than once")
        end if
        if (len(arg) > 10) then
           call parse_sort_by_value(arg(11:))
        else
           call parse_sort_by_value('')
        end if
        sort_by_median = .true.
     else if (arg == '--comparison') then
        if (comparison_requested) then
           call fail_cli("option '--comparison' specified more than once")
        end if
        comparison_requested = .true.
     else if (arg == '--parametrized') then
        if (parametrized_requested) then
           call fail_cli("option '--parametrized' specified more than once")
        end if
        parametrized_requested = .true.
     else if (arg == '--percentiles') then
        if (percentiles_requested) then
           call fail_cli("option '--percentiles' specified more than once")
        end if
        percentiles_requested = .true.
     else if (arg == '--log-count') then
        if (log_count_requested) then
           call fail_cli("option '--log-count' specified more than once")
        end if
        log_count_requested = .true.
     else if (arg == '--log-x') then
        if (log_x_requested) then
           call fail_cli("option '--log-x' specified more than once")
        end if
        log_x_requested = .true.
     else if (arg == '--log-y' .or. arg == '--log-time') then
        if (log_y_requested) then
           call fail_cli( &
                "option '--log-y' or '--log-time' specified more than once")
        end if
        log_y_requested = .true.
     else if (arg == '--labels') then
        if (labels_set) call fail_cli("option '--labels' specified more than once")
        if (i == argc) call fail_cli("option '--labels' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        call parse_labels_value(arg)
        labels_set = .true.
     else if (len(arg) >= 9 .and. arg(1:9) == '--labels=') then
        if (labels_set) call fail_cli("option '--labels' specified more than once")
        if (len(arg) > 9) then
           call parse_labels_value(arg(10:))
        else
           call parse_labels_value('')
        end if
        labels_set = .true.
     else if (arg == '--benchmark-names') then
        if (benchmark_names_set) then
           call fail_cli( &
                "option '--benchmark-names' specified more than once")
        end if
        if (i == argc) call fail_cli("option '--benchmark-names' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        call parse_benchmark_names_value(arg)
        benchmark_names_set = .true.
     else if (len(arg) >= 18 .and. &
              arg(1:18) == '--benchmark-names=') then
        if (benchmark_names_set) then
           call fail_cli( &
                "option '--benchmark-names' specified more than once")
        end if
        if (len(arg) > 18) then
           call parse_benchmark_names_value(arg(19:))
        else
           call parse_benchmark_names_value('')
        end if
        benchmark_names_set = .true.
     else if (arg == '--titles') then
        if (titles_set) call fail_cli("option '--titles' specified more than once")
        if (i == argc) call fail_cli("option '--titles' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        call parse_titles_value(arg)
        titles_set = .true.
     else if (len(arg) >= 9 .and. arg(1:9) == '--titles=') then
        if (titles_set) call fail_cli("option '--titles' specified more than once")
        if (len(arg) > 9) then
           call parse_titles_value(arg(10:))
        else
           call parse_titles_value('')
        end if
        titles_set = .true.
     else if (arg == '--reference-metrics') then
        if (reference_metrics_requested) then
           call fail_cli( &
                "option '--reference-metrics' specified more than once")
        end if
        reference_metrics_requested = .true.
     else if (arg == '--moving-average-width' .or. arg == '-w') then
        if (moving_average_width_set) then
           call fail_cli( &
                "option '--moving-average-width' specified more than once")
        end if
        if (i == argc) then
           call fail_cli( &
                "option '--moving-average-width' requires a value")
        end if
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        call parse_moving_average_width_value(arg, moving_average_width)
        moving_average_width_set = .true.
     else if (len(arg) >= 23 .and. &
              arg(1:23) == '--moving-average-width=') then
        if (moving_average_width_set) then
           call fail_cli( &
                "option '--moving-average-width' specified more than once")
        end if
        if (len(arg) > 23) then
           call parse_moving_average_width_value(arg(24:), &
                                                 moving_average_width)
        else
           call parse_moving_average_width_value('', moving_average_width)
        end if
        moving_average_width_set = .true.
     else if (len(arg) >= 3 .and. arg(1:2) == '-w') then
        if (moving_average_width_set) then
           call fail_cli( &
                "option '--moving-average-width' specified more than once")
        end if
        if (arg(3:3) == '=') then
           if (len(arg) > 3) then
              call parse_moving_average_width_value(arg(4:), &
                                                    moving_average_width)
           else
              call parse_moving_average_width_value('', moving_average_width)
           end if
        else
           call parse_moving_average_width_value(arg(3:), &
                                                 moving_average_width)
        end if
        moving_average_width_set = .true.
     else if (arg == '--no-moving-average') then
        if (no_moving_average) then
           call fail_cli("option '--no-moving-average' specified more than once")
        end if
        no_moving_average = .true.
     else if (arg == '--bins') then
        if (bins_set) call fail_cli("option '--bins' specified more than once")
        if (i == argc) call fail_cli("option '--bins' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        call parse_bins_value(arg, bins_count)
        bins_set = .true.
     else if (len(arg) >= 7 .and. arg(1:7) == '--bins=') then
        if (bins_set) call fail_cli("option '--bins' specified more than once")
        call parse_bins_value(arg(8:), bins_count)
        bins_set = .true.
     else if (arg == '--min' .or. arg == '--t-min') then
        if (min_value_set) then
           call fail_cli( &
                "option '--min' or '--t-min' specified more than once")
        end if
        if (i == argc) call fail_cli("option '--min' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        call parse_min_value(arg, min_value)
        min_value_set = .true.
     else if (len(arg) >= 6 .and. arg(1:6) == '--min=') then
        if (min_value_set) then
           call fail_cli( &
                "option '--min' or '--t-min' specified more than once")
        end if
        if (len(arg) > 6) then
           call parse_min_value(arg(7:), min_value)
        else
           call parse_min_value('', min_value)
        end if
        min_value_set = .true.
     else if (len(arg) >= 8 .and. arg(1:8) == '--t-min=') then
        if (min_value_set) then
           call fail_cli( &
                "option '--min' or '--t-min' specified more than once")
        end if
        if (len(arg) > 8) then
           call parse_min_value(arg(9:), min_value)
        else
           call parse_min_value('', min_value)
        end if
        min_value_set = .true.
     else if (arg == '--max' .or. arg == '--t-max') then
        if (max_value_set) then
           call fail_cli( &
                "option '--max' or '--t-max' specified more than once")
        end if
        if (i == argc) call fail_cli("option '--max' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        call parse_max_value(arg, max_value)
        max_value_set = .true.
     else if (len(arg) >= 6 .and. arg(1:6) == '--max=') then
        if (max_value_set) then
           call fail_cli( &
                "option '--max' or '--t-max' specified more than once")
        end if
        if (len(arg) > 6) then
           call parse_max_value(arg(7:), max_value)
        else
           call parse_max_value('', max_value)
        end if
        max_value_set = .true.
     else if (len(arg) >= 8 .and. arg(1:8) == '--t-max=') then
        if (max_value_set) then
           call fail_cli( &
                "option '--max' or '--t-max' specified more than once")
        end if
        if (len(arg) > 8) then
           call parse_max_value(arg(9:), max_value)
        else
           call parse_max_value('', max_value)
        end if
        max_value_set = .true.
     else if (arg == '--svg') then
        if (svg_set) call fail_cli("option '--svg' specified more than once")
        if (i == argc) call fail_cli("option '--svg' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        if (len(arg) == 0) then
           call fail_cli("option '--svg' requires a non-empty value")
        end if
        if (arg == '-') then
           call fail_cli("option '--svg' does not accept '-' as a file path")
        end if
        svg_path = arg
        svg_set = .true.
     else if (len(arg) >= 6 .and. arg(1:6) == '--svg=') then
        if (svg_set) call fail_cli("option '--svg' specified more than once")
        if (len(arg) > 6) then
           svg_path = arg(7:)
        else
           svg_path = ''
        end if
        if (len(svg_path) == 0) then
           call fail_cli("option '--svg' requires a non-empty value")
        end if
        if (svg_path == '-') then
           call fail_cli("option '--svg' does not accept '-' as a file path")
        end if
        svg_set = .true.
     else if (arg == '--html') then
        if (html_set) call fail_cli("option '--html' specified more than once")
        if (i == argc) call fail_cli("option '--html' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        if (len(arg) == 0) then
           call fail_cli("option '--html' requires a non-empty value")
        end if
        if (arg == '-') then
           call fail_cli("option '--html' does not accept '-' as a file path")
        end if
        html_path = arg
        html_set = .true.
     else if (len(arg) >= 7 .and. arg(1:7) == '--html=') then
        if (html_set) call fail_cli("option '--html' specified more than once")
        if (len(arg) > 7) then
           html_path = arg(8:)
        else
           html_path = ''
        end if
        if (len(html_path) == 0) then
           call fail_cli("option '--html' requires a non-empty value")
        end if
        if (html_path == '-') then
           call fail_cli("option '--html' does not accept '-' as a file path")
        end if
        html_set = .true.
     else if (arg == '--title') then
        if (title_set) call fail_cli("option '--title' specified more than once")
        if (i == argc) call fail_cli("option '--title' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        title = arg
        title_set = .true.
        if (len(title) == 0) then
           call fail_cli("option '--title' requires a non-empty value")
        end if
     else if (len(arg) >= 8 .and. arg(1:8) == '--title=') then
        if (title_set) call fail_cli("option '--title' specified more than once")
        if (len(arg) > 8) then
           title = arg(9:)
        else
           title = ''
        end if
        title_set = .true.
        if (len(title) == 0) then
           call fail_cli("option '--title' requires a non-empty value")
        end if
     else if (arg == '--summary-json') then
        if (summary_set) then
           call fail_cli( &
                "option '--summary-json' specified more than once")
        end if
        if (i == argc) call fail_cli("option '--summary-json' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        if (len(arg) == 0) then
           call fail_cli( &
                "option '--summary-json' requires a non-empty value")
        end if
        if (arg == '-') then
           call fail_cli( &
                "option '--summary-json' does not accept '-' as a file path")
        end if
        summary_path = arg
        summary_set = .true.
     else if (len(arg) >= 15 .and. &
              arg(1:15) == '--summary-json=') then
        if (summary_set) then
           call fail_cli( &
                "option '--summary-json' specified more than once")
        end if
        if (len(arg) > 15) then
           summary_path = arg(16:)
        else
           summary_path = ''
        end if
        if (len(summary_path) == 0) then
           call fail_cli( &
                "option '--summary-json' requires a non-empty value")
        end if
        if (summary_path == '-') then
           call fail_cli( &
                "option '--summary-json' does not accept '-' as a file path")
        end if
        summary_set = .true.
     else if (len(arg) > 0 .and. arg(1:1) == '-') then
        call fail_cli("unknown option '" // arg // "'")
     else
        nfiles = nfiles + 1
        files(nfiles)%value = arg
     end if
     i = i + 1
  end do

  if (metric_count > 1) call reject_multi_metric_chart()
  if (svg_set .and. html_set) then
     call fail_cli("options '--svg' and '--html' cannot be combined")
  end if
  chart_output_set = svg_set .or. html_set
  if (svg_set) then
     chart_option = '--svg'
  else if (html_set) then
     chart_option = '--html'
  else
     chart_option = ''
  end if
  if (benchmark_names_set .and. .not. comparison_requested) then
     call fail_cli("option '--benchmark-names' requires '--comparison'")
  end if
  if (titles_set) then
     if (.not. parametrized_requested) then
        call fail_cli("option '--titles' requires '--parametrized'")
     end if
     if (size(titles) /= nfiles) then
        call fail_cli( &
             "option '--titles' count does not match input file count")
     end if
  end if
  if (title_set .and. parametrized_requested) then
     call fail_cli("option '--title' cannot be combined with '--parametrized'")
  end if
  if (title_set .and. .not. chart_output_set) then
     call fail_cli("option '--title' requires '--svg' or '--html'")
  end if
  if (log_x_requested .and. .not. parametrized_requested) then
     call fail_cli("option '--log-x' requires '--parametrized'")
  end if
  if (log_y_requested .and. .not. parametrized_requested) then
     call fail_cli( &
          "option '--log-y' or '--log-time' requires '--parametrized'")
  end if
  if (moving_average_width_set .and. .not. progression_requested) then
     call fail_cli( &
          "option '--moving-average-width' requires '--progression'")
  end if
  if (no_moving_average .and. .not. progression_requested) then
     call fail_cli("option '--no-moving-average' requires '--progression'")
  end if
  svg_selector_count = 0
  if (histogram_requested) svg_selector_count = svg_selector_count + 1
  if (progression_requested) svg_selector_count = svg_selector_count + 1
  if (whisker_requested) svg_selector_count = svg_selector_count + 1
  if (comparison_requested) svg_selector_count = svg_selector_count + 1
  if (parametrized_requested) svg_selector_count = svg_selector_count + 1
  if (chart_output_set .and. svg_selector_count >= 2) then
     call fail_cli( &
          "options '--histogram', '--progression', '--whisker', " // &
          "'--comparison', and '--parametrized' cannot be combined " // &
          "with '" // chart_option // "'")
  end if
  if (bins_set .and. .not. (histogram_requested .or. &
      (chart_output_set .and. .not. progression_requested .and. &
       .not. whisker_requested .and. .not. comparison_requested .and. &
       .not. parametrized_requested))) then
     if (chart_output_set) then
        call fail_cli( &
             "option '--bins' requires '--histogram' or a histogram '" // &
             chart_option // "'")
     end if
     call fail_cli( &
          "option '--bins' requires '--histogram' or a histogram " // &
          "'--svg' or '--html' output")
  end if
  if (min_value_set .and. .not. (histogram_requested .or. &
      (chart_output_set .and. .not. progression_requested .and. &
       .not. whisker_requested .and. .not. comparison_requested .and. &
       .not. parametrized_requested))) then
     if (chart_output_set) then
        call fail_cli( &
             "option '--min' requires '--histogram' or a histogram '" // &
             chart_option // "'")
     end if
     call fail_cli( &
          "option '--min' requires '--histogram' or a histogram " // &
          "'--svg' or '--html' output")
  end if
  if (max_value_set .and. .not. (histogram_requested .or. &
      (chart_output_set .and. .not. progression_requested .and. &
       .not. whisker_requested .and. .not. comparison_requested .and. &
       .not. parametrized_requested))) then
     if (chart_output_set) then
        call fail_cli( &
             "option '--max' requires '--histogram' or a histogram '" // &
             chart_option // "'")
     end if
     call fail_cli( &
          "option '--max' requires '--histogram' or a histogram " // &
          "'--svg' or '--html' output")
  end if
  if (log_count_requested .and. .not. (histogram_requested .or. &
      (chart_output_set .and. .not. progression_requested .and. &
       .not. whisker_requested .and. .not. comparison_requested .and. &
       .not. parametrized_requested))) then
     if (chart_output_set) then
        call fail_cli( &
             "option '--log-count' requires '--histogram' or a histogram '" // &
             chart_option // "'")
     end if
     call fail_cli( &
          "option '--log-count' requires '--histogram' or a histogram " // &
          "'--svg' or '--html' output")
  end if
  if (labels_set) then
     if (.not. (histogram_requested .or. whisker_requested .or. &
         (chart_output_set .and. .not. progression_requested .and. &
          .not. comparison_requested .and. .not. parametrized_requested))) then
        call fail_cli( &
             "option '--labels' requires '--histogram' or '--whisker' output")
     end if
     if (nfiles /= 1) then
        call fail_cli( &
             "option '--labels' requires exactly one input file")
     end if
  end if
  if (benchmark_names_set) then
     if (size(benchmark_names) /= nfiles) then
        call fail_cli( &
             "option '--benchmark-names' count does not match input file count")
     end if
  end if
  if (nfiles == 0) then
     if (chart_output_set) then
        if (comparison_requested .or. parametrized_requested) then
           call fail_cli( &
                "option '" // chart_option // &
                "' requires at least one input file")
        end if
        call fail_cli("option '" // chart_option // &
             "' requires exactly one input file")
     end if
     call fail_cli('no input files')
  end if
  if (chart_output_set .and. .not. comparison_requested .and. &
      .not. parametrized_requested .and. nfiles /= 1) then
     call fail_cli("option '" // chart_option // &
          "' requires exactly one input file")
  end if
  if (sort_by_median .and. .not. whisker_requested) then
     call fail_cli("option '--sort-by' requires '--whisker'")
  end if

  if (reference_metrics_requested .and. metric_count > 0) then
     do metric_index = 1, metric_count
        call require_reference_metric(metric_names(metric_index)%value)
     end do
  end if

  selection_count = max(1, metric_count)
  allocate(analyses(nfiles * selection_count))
  do file_index = 1, nfiles
     call read_text_file(files(file_index)%value, text, ok, errmsg)
     if (.not. ok) call fail_runtime('Error: ' // errmsg)
     do metric_index = 1, selection_count
        analysis_index = (file_index - 1) * selection_count + metric_index
        if (metric_count == 0) then
           call parse_export_json(text, '', analyses(analysis_index)%doc, ok, &
                                  errmsg, &
                                  require_parameters=parametrized_requested)
        else
           call parse_export_json(text, &
                                  metric_names(metric_index)%value, &
                                  analyses(analysis_index)%doc, ok, errmsg, &
                                  require_parameters=parametrized_requested)
        end if
        if (.not. ok) then
           call fail_runtime('Error: ' // files(file_index)%value // ': ' // &
                             errmsg)
        end if
        analyses(analysis_index)%path = files(file_index)%value
        rcount = size(analyses(analysis_index)%doc%results)
        if (reference_metrics_requested) then
           call require_reference_metric(analyses(analysis_index)%doc%metric)
           do cmd_index = 1, rcount
              call reference_metric_scale_values( &
                   analyses(analysis_index)%doc%metric, metric_found, &
                   analyses(analysis_index)%doc%results(cmd_index)%values)
           end do
        end if
        allocate(analyses(analysis_index)%commands(rcount))
        do cmd_index = 1, rcount
           call compute_summary( &
                analyses(analysis_index)%doc%results(cmd_index)%values, &
                analyses(analysis_index)%commands(cmd_index)%stats)
           if (cmd_index > 1) then
              call welch_t_test( &
                   analyses(analysis_index)%doc%results(cmd_index)%values, &
                   analyses(analysis_index)%doc%results(1)%values, &
                   analyses(analysis_index)%commands(cmd_index)%welch)
              call cohens_d_effect( &
                   analyses(analysis_index)%doc%results(cmd_index)%values, &
                   analyses(analysis_index)%doc%results(1)%values, &
                   d_value, d_valid)
              analyses(analysis_index)%commands(cmd_index)%cohens_d_value = &
                   d_value
              analyses(analysis_index)%commands(cmd_index)%cohens_d_valid = &
                   d_valid
           end if
        end do
     end do
  end do

  if (labels_set) then
     if (size(labels) /= size(analyses(1)%doc%results)) then
        call fail_cli( &
             "option '--labels' count does not match input result count")
     end if
  end if

  if (time_unit_set) then
     do analysis_index = 1, size(analyses)
        if (.not. is_time_metric(analyses(analysis_index)%doc%metric)) then
           call fail_cli( &
                "option '--time-unit' can only be used with a time_ " // &
                "metric; selected metric is '" // &
                analyses(analysis_index)%doc%metric // "'")
        end if
     end do
  end if

  if (min_value_set .or. max_value_set) then
     do file_index = 1, nfiles
        do cmd_index = 1, size(analyses(file_index)%doc%results)
           if (min_value_set .and. max_value_set) then
              if (.not. histogram_range_valid(min_value, max_value)) then
                 call fail_cli( &
                      "option '--min' must be less than '--max' for command " // &
                      int_to_text(cmd_index) // " in '" // &
                      analyses(file_index)%path // "'")
              end if
           else if (min_value_set) then
              if (.not. histogram_lower_bound_valid(min_value, &
                   analyses(file_index)%commands(cmd_index)%stats%maximum)) then
                 call fail_cli( &
                      "option '--min' must be less than the maximum sample " // &
                      "of command " // int_to_text(cmd_index) // " in '" // &
                      analyses(file_index)%path // "'")
              end if
           else if (max_value_set) then
              if (.not. histogram_upper_bound_valid(max_value, &
                   analyses(file_index)%commands(cmd_index)%stats%minimum)) then
                 call fail_cli( &
                      "option '--max' must be greater than the minimum " // &
                      "sample of command " // int_to_text(cmd_index) // &
                      " in '" // analyses(file_index)%path // "'")
              end if
           end if
        end do
     end do
  end if

  if (comparison_requested) then
     do file_index = 2, nfiles
        if (analyses(file_index)%doc%metric /= analyses(1)%doc%metric) then
           call fail_runtime( &
                "Error: input files select different metrics: '" // &
                analyses(1)%doc%metric // "' and '" // &
                analyses(file_index)%doc%metric // "'")
        end if
        if (size(analyses(file_index)%doc%results) /= &
            size(analyses(1)%doc%results)) then
           call fail_runtime( &
                "Error: command list mismatch in '" // &
                analyses(file_index)%path // "'")
        end if
        do cmd_index = 1, size(analyses(1)%doc%results)
           if (result_display_name(analyses(file_index)%doc%results(cmd_index)) /= &
               result_display_name(analyses(1)%doc%results(cmd_index))) then
              call fail_runtime( &
                   "Error: command list mismatch in '" // &
                   analyses(file_index)%path // "': command " // &
                   int_to_text(cmd_index))
           end if
        end do
     end do
     call build_comparison(analyses, comparison)
  end if

  if (parametrized_requested) then
     do file_index = 2, nfiles
        if (analyses(file_index)%doc%metric /= analyses(1)%doc%metric) then
           call fail_runtime( &
                "Error: input files select different metrics: '" // &
                analyses(1)%doc%metric // "' and '" // &
                analyses(file_index)%doc%metric // "'")
        end if
     end do
     call validate_parametrized(analyses)
     call build_parametrized(analyses, parametrized)
  end if

  if (chart_output_set) then
     if (html_set) then
        chart_path = html_path
     else
        chart_path = svg_path
     end if
     if (comparison_requested) then
        call write_comparison_output(comparison, chart_path, html_set)
     else if (parametrized_requested) then
        call write_parametrized_output(parametrized, chart_path, html_set, &
                                       log_y_requested)
     else if (progression_requested) then
        call write_progression_output(analyses(1), chart_path, html_set)
     else if (whisker_requested) then
        call write_whisker_output(analyses(1), chart_path, html_set)
     else
        call write_histogram_output(analyses(1), bins_count, chart_path, &
                                    html_set)
     end if
  end if

  if (summary_set) then
     call render_summary_json(summary_text, analyses, comparison, &
                              parametrized)
     call write_chart_file(summary_path, summary_text, 'summary JSON')
  end if

  do analysis_index = 1, size(analyses)
     if (analysis_index > 1) write(output_unit, '(A)') ''
     call write_file_analysis(analyses(analysis_index))
  end do
  if (comparison_requested) then
     write(output_unit, '(A)') ''
     write(output_unit, '(A)') render_terminal_comparison(comparison)
  end if
  if (parametrized_requested) then
     write(output_unit, '(A)') ''
     write(output_unit, '(A)') &
          render_terminal_parametrized(parametrized, &
                                       log_y=log_y_requested)
  end if
  flush(output_unit)
  call release_state()

contains

  subroutine add_metric(name)
    character(len=*), intent(in) :: name
    integer :: k

    if (len(name) == 0) then
       call fail_cli("option '--metric' requires a non-empty value")
    end if
    do k = 1, metric_count
       if (metric_names(k)%value == name) then
          call fail_cli("option '--metric' contains duplicate metric '" // &
                        name // "'")
       end if
    end do
    metric_count = metric_count + 1
    metric_names(metric_count)%value = name
  end subroutine add_metric

  subroutine reject_multi_metric_chart()
    character(len=:), allocatable :: option_name

    if (histogram_requested) then
       option_name = '--histogram'
    else if (progression_requested) then
       option_name = '--progression'
    else if (whisker_requested) then
       option_name = '--whisker'
    else if (comparison_requested) then
       option_name = '--comparison'
    else if (parametrized_requested) then
       option_name = '--parametrized'
    else if (svg_set) then
       option_name = '--svg'
    else if (html_set) then
       option_name = '--html'
    else
       return
    end if
    call fail_cli("option '" // option_name // &
         "' cannot be combined with multiple metrics")
  end subroutine reject_multi_metric_chart

  subroutine require_reference_metric(name)
    character(len=*), intent(in) :: name
    logical :: found
    character(len=:), allocatable :: label, unit
    real(real64) :: scale

    call reference_metric_info(name, found, label, unit, scale)
    if (.not. found) then
       call fail_cli("unknown metric '" // name // "' for --reference-metrics")
    end if
  end subroutine require_reference_metric

  function chart_metric_label(raw) result(label)
    character(len=*), intent(in) :: raw
    character(len=:), allocatable :: label
    logical :: found

    if (.not. reference_metrics_requested) then
       label = raw
       return
    end if
    call reference_metric_axis_label(raw, found, label)
    if (.not. found) label = raw
  end function chart_metric_label

  function summary_metric_label(raw) result(label)
    character(len=*), intent(in) :: raw
    character(len=:), allocatable :: label
    logical :: found
    character(len=:), allocatable :: base_label, unit
    real(real64) :: scale

    if (.not. reference_metrics_requested) then
       label = raw
       return
    end if
    call reference_metric_info(raw, found, base_label, unit, scale)
    if (.not. found) then
       label = raw
       return
    end if
    if (is_time_metric(raw) .and. time_unit_set .and. &
        time_unit_milliseconds) then
       label = base_label // ' [ms]'
    else
       call reference_metric_axis_label(raw, found, label)
    end if
  end function summary_metric_label

  subroutine parse_labels_value(token)
    character(len=*), intent(in) :: token
    type(label_item_t), allocatable :: split_values(:)
    integer :: status, duplicate_index, k

    call split_label_list(token, split_values, status, duplicate_index, &
                          duplicate_value)
    call report_label_list_error(status, '--labels', duplicate_value)
    allocate(labels(size(split_values)))
    do k = 1, size(split_values)
       labels(k)%value = split_values(k)%value
    end do
  end subroutine parse_labels_value

  subroutine parse_benchmark_names_value(token)
    character(len=*), intent(in) :: token
    type(label_item_t), allocatable :: split_values(:)
    integer :: status, duplicate_index, k

    call split_label_list(token, split_values, status, duplicate_index, &
                          duplicate_value)
    call report_label_list_error(status, '--benchmark-names', duplicate_value)
    allocate(benchmark_names(size(split_values)))
    do k = 1, size(split_values)
       benchmark_names(k)%value = split_values(k)%value
    end do
  end subroutine parse_benchmark_names_value

  subroutine parse_titles_value(token)
    character(len=*), intent(in) :: token
    type(label_item_t), allocatable :: split_values(:)
    integer :: status, duplicate_index, k

    call split_label_list(token, split_values, status, duplicate_index, &
                          duplicate_value)
    call report_label_list_error(status, '--titles', duplicate_value)
    allocate(titles(size(split_values)))
    do k = 1, size(split_values)
       titles(k)%value = split_values(k)%value
    end do
  end subroutine parse_titles_value

  subroutine report_label_list_error(status, option_name, duplicate_value_arg)
    integer, intent(in) :: status
    character(len=*), intent(in) :: option_name, duplicate_value_arg

    select case (status)
    case (label_list_ok)
       return
    case (label_list_empty)
       call fail_cli("option '" // option_name // &
            "' requires a non-empty value")
    case (label_list_empty_element)
       call fail_cli("option '" // option_name // &
            "' requires non-empty comma-separated labels")
    case (label_list_duplicate)
       call fail_cli("option '" // option_name // &
            "' contains duplicate label '" // duplicate_value_arg // "'")
    case default
       call fail_cli("option '" // option_name // "' requires a value")
    end select
  end subroutine report_label_list_error

  subroutine parse_time_unit_value(token, milliseconds)
    character(len=*), intent(in) :: token
    logical, intent(out) :: milliseconds

    if (len(token) == 0) then
       call fail_cli("option '--time-unit' requires a non-empty value")
    end if
    if (token == 'second') then
       milliseconds = .false.
    else if (token == 'millisecond') then
       milliseconds = .true.
    else
       call fail_cli( &
            "option '--time-unit' requires the value 'second' or 'millisecond'")
    end if
  end subroutine parse_time_unit_value

  subroutine parse_sort_by_value(token)
    character(len=*), intent(in) :: token

    if (len(token) == 0) then
       call fail_cli("option '--sort-by' requires a non-empty value")
    end if
    if (token /= 'median') then
       call fail_cli("option '--sort-by' requires the value 'median'")
    end if
  end subroutine parse_sort_by_value

  subroutine parse_bins_value(token, value)
    character(len=*), intent(in) :: token
    integer, intent(out) :: value
    integer :: j

    if (len(token) == 0) then
       call fail_cli("option '--bins' requires a non-empty value")
    end if
    value = 0
    do j = 1, len(token)
       if (token(j:j) < '0' .or. token(j:j) > '9') then
          call fail_cli("option '--bins' requires an integer between 1 and 100")
       end if
       value = value * 10 + ichar(token(j:j)) - ichar('0')
       if (value > 100) then
          call fail_cli("option '--bins' must be between 1 and 100")
       end if
    end do
    if (value < 1) then
       call fail_cli("option '--bins' must be between 1 and 100")
    end if
  end subroutine parse_bins_value

  subroutine parse_bound_value(token, option_name, value)
    character(len=*), intent(in) :: token, option_name
    real(real64), intent(out) :: value
    integer :: pos, n, digits, ios
    character(len=1) :: ch

    value = 0.0_real64
    n = len(token)
    if (n == 0) then
       call fail_cli("option '" // option_name // "' requires a non-empty value")
    end if
    pos = 1
    if (token(pos:pos) == '+' .or. token(pos:pos) == '-') then
       pos = pos + 1
       if (pos > n) then
          call fail_cli("option '" // option_name // &
               "' requires a finite decimal value")
       end if
    end if
    digits = 0
    do while (pos <= n)
       ch = token(pos:pos)
       if (ch < '0' .or. ch > '9') exit
       digits = digits + 1
       pos = pos + 1
    end do
    if (digits == 0) then
       call fail_cli("option '" // option_name // &
            "' requires a finite decimal value")
    end if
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
          if (digits == 0) then
             call fail_cli("option '" // option_name // &
                  "' requires a finite decimal value")
          end if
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
          if (digits == 0) then
             call fail_cli("option '" // option_name // &
                  "' requires a finite decimal value")
          end if
       end if
    end if
    if (pos <= n) then
       call fail_cli("option '" // option_name // &
            "' requires a finite decimal value")
    end if
    read(token, *, iostat=ios) value
    if (ios /= 0) then
       call fail_cli("option '" // option_name // &
            "' requires a finite decimal value")
    end if
    if (.not. ieee_is_finite(value)) then
       call ieee_set_flag(ieee_overflow, .false.)
       call fail_cli("option '" // option_name // &
            "' requires a finite decimal value")
    end if
  end subroutine parse_bound_value

  subroutine parse_min_value(token, value)
    character(len=*), intent(in) :: token
    real(real64), intent(out) :: value

    call parse_bound_value(token, '--min', value)
  end subroutine parse_min_value

  subroutine parse_max_value(token, value)
    character(len=*), intent(in) :: token
    real(real64), intent(out) :: value

    call parse_bound_value(token, '--max', value)
  end subroutine parse_max_value

  subroutine parse_moving_average_width_value(token, value)
    character(len=*), intent(in) :: token
    integer, intent(out) :: value
    integer :: j

    if (len(token) == 0) then
       call fail_cli( &
            "option '--moving-average-width' requires a non-empty value")
    end if
    value = 0
    do j = 1, len(token)
       if (token(j:j) < '0' .or. token(j:j) > '9') then
          call fail_cli( &
               "option '--moving-average-width' requires an integer " // &
               "between 1 and 10000")
       end if
       value = value * 10 + ichar(token(j:j)) - ichar('0')
       if (value > moving_average_width_max) then
          call fail_cli( &
               "option '--moving-average-width' must be between 1 and 10000")
       end if
    end do
    if (value < moving_average_width_min) then
       call fail_cli( &
            "option '--moving-average-width' must be between 1 and 10000")
    end if
  end subroutine parse_moving_average_width_value

  subroutine fill_progression(values, prog)
    real(real64), intent(in) :: values(:)
    type(progression_t), intent(out) :: prog
    integer :: width

    prog = progression_t()
    prog%sample_count = size(values)
    allocate(prog%values(size(values)))
    prog%values = values
    if (size(values) > 0) then
       prog%minimum = minval(values)
       prog%maximum = maxval(values)
    end if
    prog%moving_average_enabled = progression_requested .and. &
                                  .not. no_moving_average
    if (prog%moving_average_enabled) then
       if (moving_average_width_set) then
          width = moving_average_width
       else
          width = default_moving_average_width(size(values))
       end if
       prog%moving_average_width = width
       call compute_moving_average(values, width, prog%average)
    else
       prog%moving_average_width = 0
    end if
  end subroutine fill_progression

  subroutine write_chart_file(path, content, kind)
    character(len=*), intent(in) :: path, content, kind
    character(kind=c_char), allocatable :: c_path(:), c_mode(:), c_content(:)
    type(c_ptr) :: stream
    integer(c_size_t) :: count, written
    integer(c_int) :: rc
    integer :: i

    allocate(c_path(len(path) + 1))
    do i = 1, len(path)
       c_path(i) = path(i:i)
    end do
    c_path(len(path) + 1) = c_null_char
    allocate(c_mode(2))
    c_mode(1) = 'w'
    c_mode(2) = c_null_char
    allocate(c_content(len(content) + 1))
    do i = 1, len(content)
       c_content(i) = content(i:i)
    end do
    c_content(len(content) + 1) = c_null_char

    stream = c_fopen(c_path, c_mode)
    if (.not. c_associated(stream)) then
       call fail_runtime("Error: could not open file '" // path // "' for writing")
    end if
    count = int(len(content), c_size_t)
    written = c_fwrite(c_content, 1_c_size_t, count, stream)
    if (written /= count) then
       rc = c_fclose(stream)
       call fail_runtime("Error: could not write " // kind // &
            " file '" // path // "'")
    end if
    rc = c_fflush(stream)
    if (rc /= 0) then
       rc = c_fclose(stream)
       call fail_runtime("Error: could not write " // kind // &
            " file '" // path // "'")
    end if
    rc = c_fclose(stream)
    if (rc /= 0) then
       call fail_runtime("Error: could not close " // kind // &
            " file '" // path // "'")
    end if
  end subroutine write_chart_file

  subroutine write_svg_file(path, svg)
    character(len=*), intent(in) :: path, svg

    call write_chart_file(path, svg, 'SVG')
  end subroutine write_svg_file

  subroutine write_html_file(path, html)
    character(len=*), intent(in) :: path, html

    call write_chart_file(path, html, 'HTML')
  end subroutine write_html_file

  subroutine write_chart_output(path, svg, title, html_mode)
    character(len=*), intent(in) :: path, svg, title
    logical, intent(in) :: html_mode
    character(len=:), allocatable :: html

    if (html_mode) then
       html = render_html_document(title, svg)
       call write_html_file(path, html)
    else
       call write_svg_file(path, svg)
    end if
  end subroutine write_chart_output

  subroutine build_comparison(analyses, data)
    type(file_analysis_t), intent(in) :: analyses(:)
    type(comparison_data_t), intent(out) :: data
    integer :: f, c

    data%metric = chart_metric_label(analyses(1)%doc%metric)
    data%command_count = size(analyses(1)%doc%results)
    data%file_count = size(analyses)
    allocate(data%commands(data%command_count))
    allocate(data%paths(data%file_count))
    allocate(data%svg_paths(data%file_count))
    allocate(data%means(data%command_count, data%file_count))
    do c = 1, data%command_count
       data%commands(c)%text = result_display_name(analyses(1)%doc%results(c))
    end do
    do f = 1, data%file_count
       if (benchmark_names_set) then
          data%paths(f)%text = benchmark_names(f)%value
          data%svg_paths(f)%text = benchmark_names(f)%value
       else
          data%paths(f)%text = analyses(f)%path
          data%svg_paths(f)%text = file_basename(analyses(f)%path)
       end if
       do c = 1, data%command_count
          data%means(c, f) = analyses(f)%commands(c)%stats%mean
       end do
    end do
    data%global_min_mean = data%means(1, 1)
    data%global_max_mean = data%means(1, 1)
    do f = 1, data%file_count
       do c = 1, data%command_count
          if (data%means(c, f) < data%global_min_mean) then
             data%global_min_mean = data%means(c, f)
          end if
          if (data%means(c, f) > data%global_max_mean) then
             data%global_max_mean = data%means(c, f)
          end if
       end do
    end do
  end subroutine build_comparison

  subroutine write_comparison_output(data, path, html_mode)
    type(comparison_data_t), intent(in) :: data
    character(len=*), intent(in) :: path
    logical, intent(in) :: html_mode
    character(len=:), allocatable :: svg

    if (title_set) then
       svg = render_svg_comparison(data, title)
       call write_chart_output(path, svg, title, html_mode)
    else
       svg = render_svg_comparison(data)
       call write_chart_output(path, svg, &
            'hyperfart-plot comparison: ' // data%metric, html_mode)
    end if
  end subroutine write_comparison_output

  subroutine write_progression_output(analysis, path, html_mode)
    type(file_analysis_t), intent(in) :: analysis
    character(len=*), intent(in) :: path
    logical, intent(in) :: html_mode
    type(command_progression_t), allocatable :: items(:)
    character(len=:), allocatable :: svg, metric_label
    integer :: idx

    allocate(items(size(analysis%doc%results)))
    do idx = 1, size(analysis%doc%results)
       items(idx)%command = result_display_name(analysis%doc%results(idx))
       call fill_progression(analysis%doc%results(idx)%values, items(idx)%prog)
    end do
    metric_label = chart_metric_label(analysis%doc%metric)
    if (title_set) then
       svg = render_svg_progression(metric_label, items, title)
       call write_chart_output(path, svg, title, html_mode)
    else
       svg = render_svg_progression(metric_label, items)
       call write_chart_output(path, svg, &
            'hyperfart-plot progression: ' // metric_label, html_mode)
    end if
  end subroutine write_progression_output

  subroutine write_whisker_output(analysis, path, html_mode)
    type(file_analysis_t), intent(in) :: analysis
    character(len=*), intent(in) :: path
    logical, intent(in) :: html_mode
    type(command_whisker_t), allocatable :: items(:)
    type(whisker_t) :: whisk
    real(real64), allocatable :: medians(:)
    integer, allocatable :: order(:)
    character(len=:), allocatable :: svg, metric_label
    integer :: idx

    allocate(items(size(analysis%doc%results)))
    if (sort_by_median) then
       allocate(medians(size(analysis%doc%results)))
       do idx = 1, size(analysis%doc%results)
          call compute_whisker(analysis%doc%results(idx)%values, whisk)
          medians(idx) = whisk%median
       end do
       call stable_median_order(medians, order)
       do idx = 1, size(order)
          if (labels_set) then
             items(idx)%command = labels(order(idx))%value
          else
             items(idx)%command = &
                  result_display_name(analysis%doc%results(order(idx)))
          end if
          call compute_whisker( &
               analysis%doc%results(order(idx))%values, items(idx)%whisk)
       end do
    else
       do idx = 1, size(analysis%doc%results)
          if (labels_set) then
             items(idx)%command = labels(idx)%value
          else
             items(idx)%command = &
                  result_display_name(analysis%doc%results(idx))
          end if
          call compute_whisker(analysis%doc%results(idx)%values, &
                               items(idx)%whisk)
       end do
    end if
    metric_label = chart_metric_label(analysis%doc%metric)
    if (title_set) then
       svg = render_svg_whisker(metric_label, items, title)
       call write_chart_output(path, svg, title, html_mode)
    else
       svg = render_svg_whisker(metric_label, items)
       call write_chart_output(path, svg, &
            'hyperfart-plot whisker: ' // metric_label, html_mode)
    end if
  end subroutine write_whisker_output

  subroutine write_histogram_output(analysis, n_bins, path, html_mode)
    type(file_analysis_t), intent(in) :: analysis
    integer, intent(in) :: n_bins
    character(len=*), intent(in) :: path
    logical, intent(in) :: html_mode
    type(command_histogram_t), allocatable :: items(:)
    character(len=:), allocatable :: svg, metric_label
    integer :: idx

    allocate(items(size(analysis%doc%results)))
    do idx = 1, size(analysis%doc%results)
       if (labels_set) then
          items(idx)%command = labels(idx)%value
       else
          items(idx)%command = result_display_name(analysis%doc%results(idx))
       end if
       if (min_value_set .and. max_value_set) then
          call compute_histogram(analysis%doc%results(idx)%values, n_bins, &
                                 items(idx)%hist, min_value, max_value)
       else if (min_value_set) then
          call compute_histogram(analysis%doc%results(idx)%values, n_bins, &
                                 items(idx)%hist, min_value)
       else if (max_value_set) then
          call compute_histogram(analysis%doc%results(idx)%values, n_bins, &
                                 items(idx)%hist, upper_bound=max_value)
       else
          call compute_histogram(analysis%doc%results(idx)%values, n_bins, &
                                 items(idx)%hist)
       end if
    end do
    metric_label = chart_metric_label(analysis%doc%metric)
    if (title_set) then
       if (log_count_requested) then
          svg = render_svg_histogram(metric_label, items, title, &
                                     .true.)
       else
          svg = render_svg_histogram(metric_label, items, title)
       end if
       call write_chart_output(path, svg, title, html_mode)
    else
       if (log_count_requested) then
          svg = render_svg_histogram(metric_label, items, &
                                     log_count=.true.)
       else
          svg = render_svg_histogram(metric_label, items)
       end if
       call write_chart_output(path, svg, &
            'hyperfart-plot histogram: ' // metric_label, html_mode)
    end if
  end subroutine write_histogram_output

  subroutine write_parametrized_output(data, path, html_mode, log_y)
    type(parametrized_data_t), intent(in) :: data
    character(len=*), intent(in) :: path
    logical, intent(in) :: html_mode
    logical, intent(in), optional :: log_y
    character(len=:), allocatable :: svg
    logical :: use_log_y

    use_log_y = .false.
    if (present(log_y)) use_log_y = log_y
    svg = render_svg_parametrized(data, log_x_requested, log_y=use_log_y)
    call write_chart_output(path, svg, &
         'hyperfart-plot parametrized: ' // data%parameter_name // &
         ' vs ' // data%metric, html_mode)
  end subroutine write_parametrized_output

  subroutine validate_parametrized(analyses)
    type(file_analysis_t), intent(in) :: analyses(:)
    integer :: f, c, rcount
    character(len=:), allocatable :: first_name
    logical :: have_name
    real(real64) :: low_y, high_y

    have_name = .false.
    first_name = ''
    do f = 1, size(analyses)
       rcount = size(analyses(f)%doc%results)
       do c = 1, rcount
          if (.not. analyses(f)%doc%results(c)%has_parameter .or. &
              .not. analyses(f)%doc%results(c)%parameter_valid) then
             call fail_runtime("Error: result " // int_to_text(c) // &
                  " in '" // analyses(f)%path // &
                  "' has no valid parameter")
          end if
          if (log_x_requested) then
             if (.not. ieee_is_finite( &
                  analyses(f)%doc%results(c)%parameter_value) .or. &
                 .not. (analyses(f)%doc%results(c)%parameter_value > &
                        0.0_real64)) then
                call fail_runtime("Error: result " // int_to_text(c) // &
                     " in '" // analyses(f)%path // &
                     "' has non-positive parameter '" // &
                     analyses(f)%doc%results(c)%parameter_name // &
                     "' for --log-x")
             end if
          end if
          if (log_y_requested) then
             low_y = analyses(f)%commands(c)%stats%mean - &
                     analyses(f)%commands(c)%stats%stddev
             high_y = analyses(f)%commands(c)%stats%mean + &
                      analyses(f)%commands(c)%stats%stddev
             if (.not. ieee_is_finite(low_y) .or. &
                 .not. ieee_is_finite(high_y) .or. &
                 .not. (low_y > 0.0_real64) .or. &
                 .not. (high_y > 0.0_real64)) then
                call fail_runtime("Error: result " // int_to_text(c) // &
                     " in '" // analyses(f)%path // &
                     "' has non-positive or non-finite y bounds for " // &
                     "parameter '" // &
                     analyses(f)%doc%results(c)%parameter_name // &
                     "' and metric '" // analyses(f)%doc%metric // &
                     "' for --log-y/--log-time")
             end if
          end if
          if (.not. have_name) then
             first_name = analyses(f)%doc%results(c)%parameter_name
             have_name = .true.
          else if (analyses(f)%doc%results(c)%parameter_name /= first_name) then
             call fail_runtime( &
                  "Error: benchmarks must all have the same parameter " // &
                  "name: '" // first_name // "' and '" // &
                  analyses(f)%doc%results(c)%parameter_name // "'")
          end if
       end do
    end do
  end subroutine validate_parametrized

  subroutine build_parametrized(analyses, data)
    type(file_analysis_t), intent(in) :: analyses(:)
    type(parametrized_data_t), intent(out) :: data
    integer :: f, c, rcount
    real(real64) :: low_value, high_value
    logical :: have_point

    data%metric = chart_metric_label(analyses(1)%doc%metric)
    data%parameter_name = analyses(1)%doc%results(1)%parameter_name
    data%file_count = size(analyses)
    allocate(data%files(data%file_count))
    data%point_count = 0
    have_point = .false.
    do f = 1, data%file_count
       if (titles_set) then
          data%files(f)%path = parametrized_file_label( &
               analyses(f)%path, titles(f)%value)
          data%files(f)%svg_label = titles(f)%value
       else
          data%files(f)%path = parametrized_file_label(analyses(f)%path)
          data%files(f)%svg_label = file_basename(analyses(f)%path)
       end if
       rcount = size(analyses(f)%doc%results)
       allocate(data%files(f)%points(rcount))
       do c = 1, rcount
          data%files(f)%points(c)%command = &
               result_display_name(analyses(f)%doc%results(c))
          data%files(f)%points(c)%parameter = &
               analyses(f)%doc%results(c)%parameter_value
          data%files(f)%points(c)%mean = analyses(f)%commands(c)%stats%mean
          data%files(f)%points(c)%stddev = &
               analyses(f)%commands(c)%stats%stddev
          low_value = data%files(f)%points(c)%mean - &
                      data%files(f)%points(c)%stddev
          high_value = data%files(f)%points(c)%mean + &
                       data%files(f)%points(c)%stddev
          if (.not. have_point) then
             data%x_min = data%files(f)%points(c)%parameter
             data%x_max = data%files(f)%points(c)%parameter
             data%y_min = low_value
             data%y_max = high_value
             have_point = .true.
          else
             if (data%files(f)%points(c)%parameter < data%x_min) then
                data%x_min = data%files(f)%points(c)%parameter
             end if
             if (data%files(f)%points(c)%parameter > data%x_max) then
                data%x_max = data%files(f)%points(c)%parameter
             end if
             if (low_value < data%y_min) data%y_min = low_value
             if (high_value > data%y_max) data%y_max = high_value
          end if
       end do
       data%point_count = data%point_count + rcount
    end do
  end subroutine build_parametrized

  subroutine render_summary_json(output_text, analyses, comparison, &
       parametrized)
    character(len=:), allocatable, intent(out) :: output_text
    type(file_analysis_t), intent(in) :: analyses(:)
    type(comparison_data_t), intent(in) :: comparison
    type(parametrized_data_t), intent(in) :: parametrized
    type(comparison_label_t), allocatable :: raw_paths(:)
    character(len=:), allocatable :: files_text, commands_text, record
    character(len=:), allocatable :: comparison_member, parametrized_member
    type(percentiles_t) :: percentiles
    integer :: f, c

    files_text = ''
    do f = 1, size(analyses)
       commands_text = ''
       do c = 1, size(analyses(f)%doc%results)
          call compute_percentiles( &
               analyses(f)%doc%results(c)%values, percentiles)
          record = json_command_record(c, &
               result_display_name(analyses(f)%doc%results(c)), &
               analyses(f)%commands(c)%stats, percentiles, &
               analyses(f)%commands(c)%welch, &
               analyses(f)%commands(c)%cohens_d_value, &
               analyses(f)%commands(c)%cohens_d_valid, 8)
          if (c > 1) commands_text = commands_text // ',' // achar(10)
          commands_text = commands_text // record
       end do
       record = json_file_record(analyses(f)%path, &
            analyses(f)%doc%schema_version, &
            version_provider(analyses(f)%doc%version_key), &
            analyses(f)%doc%version_value, analyses(f)%doc%metric, &
            chart_metric_label(analyses(f)%doc%metric), commands_text, 4)
       if (f > 1) files_text = files_text // ',' // achar(10)
       files_text = files_text // record
    end do

    comparison_member = ''
    if (comparison_requested) then
       allocate(raw_paths(size(analyses)))
       do f = 1, size(analyses)
          raw_paths(f)%text = analyses(f)%path
       end do
       comparison_member = json_comparison_member( &
            analyses(1)%doc%metric, &
            chart_metric_label(analyses(1)%doc%metric), &
            comparison, raw_paths, 2)
       deallocate(raw_paths)
    end if

    parametrized_member = ''
    if (parametrized_requested) then
       allocate(raw_paths(size(analyses)))
       do f = 1, size(analyses)
          raw_paths(f)%text = analyses(f)%path
       end do
       parametrized_member = json_parametrized_member( &
            analyses(1)%doc%metric, &
            chart_metric_label(analyses(1)%doc%metric), &
            parametrized, raw_paths, 2)
       deallocate(raw_paths)
    end if

    output_text = json_summary_document(files_text, comparison_member, &
         parametrized_member, comparison_requested, parametrized_requested)
  end subroutine render_summary_json

  subroutine write_file_analysis(analysis)
    type(file_analysis_t), intent(in) :: analysis
    type(histogram_t) :: hist
    type(progression_t) :: prog
    type(percentiles_t) :: percentiles
    type(whisker_t) :: whisk
    real(real64), allocatable :: medians(:)
    integer, allocatable :: order(:)
    integer :: idx
    character(len=:), allocatable :: provider

    provider = version_provider(analysis%doc%version_key)
    write(output_unit, '(A)') 'File: ' // analysis%path
    write(output_unit, '(A,I0)') 'Schema: ', analysis%doc%schema_version
    write(output_unit, '(A)') 'Version: ' // provider // ' ' // &
                              analysis%doc%version_value
    write(output_unit, '(A)') 'Metric: ' // &
                              summary_metric_label(analysis%doc%metric)
    do idx = 1, size(analysis%doc%results)
       write(output_unit, '(A,I0,A)') 'Command ', idx, ': ' // &
            result_display_name(analysis%doc%results(idx))
       write(output_unit, '(A,I0)') '  Count: ', analysis%commands(idx)%stats%count
       call write_time_line('  Mean: ', analysis%commands(idx)%stats%mean)
       call write_time_line('  StdDev: ', analysis%commands(idx)%stats%stddev)
       call write_time_line('  Median: ', analysis%commands(idx)%stats%median)
       call write_time_line('  Min: ', analysis%commands(idx)%stats%minimum)
       call write_time_line('  Max: ', analysis%commands(idx)%stats%maximum)
       call write_optional_time_line('  Ci95Lower: ', &
            analysis%commands(idx)%stats%ci_lower, &
            analysis%commands(idx)%stats%ci_valid)
       call write_optional_time_line('  Ci95Upper: ', &
            analysis%commands(idx)%stats%ci_upper, &
            analysis%commands(idx)%stats%ci_valid)
       write(output_unit, '(A,I0)') '  Outliers: ', &
            analysis%commands(idx)%stats%outliers
       if (percentiles_requested) then
          call compute_percentiles(analysis%doc%results(idx)%values, &
                                   percentiles)
          call write_time_line('  P_05: ', percentiles%p05)
          call write_time_line('  P_25: ', percentiles%p25)
          call write_time_line('  P_75: ', percentiles%p75)
          call write_time_line('  P_95: ', percentiles%p95)
          call write_time_line('  IQR: ', percentiles%iqr)
       end if
       if (idx > 1) then
          call write_optional_real_line('  WelchT: ', &
               analysis%commands(idx)%welch%t, &
               analysis%commands(idx)%welch%valid)
          call write_optional_real_line('  WelchDf: ', &
               analysis%commands(idx)%welch%df, &
               analysis%commands(idx)%welch%valid)
          call write_optional_real_line('  WelchP: ', &
               analysis%commands(idx)%welch%p, &
               analysis%commands(idx)%welch%valid)
          call write_optional_real_line("  CohensD: ", &
               analysis%commands(idx)%cohens_d_value, &
               analysis%commands(idx)%cohens_d_valid)
       end if
       if (histogram_requested) then
          if (min_value_set .and. max_value_set) then
             call compute_histogram(analysis%doc%results(idx)%values, &
                                    bins_count, hist, min_value, max_value)
          else if (min_value_set) then
             call compute_histogram(analysis%doc%results(idx)%values, &
                                    bins_count, hist, min_value)
          else if (max_value_set) then
             call compute_histogram(analysis%doc%results(idx)%values, &
                                    bins_count, hist, &
                                    upper_bound=max_value)
          else
             call compute_histogram(analysis%doc%results(idx)%values, &
                                    bins_count, hist)
          end if
          if (labels_set) then
             if (log_count_requested) then
                write(output_unit, '(A)') &
                     render_terminal_histogram(idx, hist, .true., &
                                               label=labels(idx)%value)
             else
                write(output_unit, '(A)') &
                     render_terminal_histogram(idx, hist, &
                                               label=labels(idx)%value)
             end if
          else
             if (log_count_requested) then
                write(output_unit, '(A)') &
                     render_terminal_histogram(idx, hist, .true.)
             else
                write(output_unit, '(A)') render_terminal_histogram(idx, hist)
             end if
          end if
       end if
       if (progression_requested) then
          call fill_progression(analysis%doc%results(idx)%values, prog)
          write(output_unit, '(A)') render_terminal_progression(idx, prog)
       end if
       if (whisker_requested .and. .not. sort_by_median) then
          call compute_whisker(analysis%doc%results(idx)%values, whisk)
          if (labels_set) then
             write(output_unit, '(A)') &
                  render_terminal_whisker(idx, whisk, labels(idx)%value)
          else
             write(output_unit, '(A)') render_terminal_whisker(idx, whisk)
          end if
       end if
    end do
    if (whisker_requested .and. sort_by_median) then
       allocate(medians(size(analysis%doc%results)))
       do idx = 1, size(analysis%doc%results)
          call compute_whisker(analysis%doc%results(idx)%values, whisk)
          medians(idx) = whisk%median
       end do
       call stable_median_order(medians, order)
       do idx = 1, size(order)
          call compute_whisker(analysis%doc%results(order(idx))%values, &
                               whisk)
          if (labels_set) then
             write(output_unit, '(A)') &
                  render_terminal_whisker(order(idx), whisk, &
                                          labels(order(idx))%value)
          else
             write(output_unit, '(A)') &
                  render_terminal_whisker(order(idx), whisk)
          end if
       end do
    end if
  end subroutine write_file_analysis

  subroutine write_real_line(label, value)
    character(len=*), intent(in) :: label
    real(real64), intent(in) :: value

    write(output_unit, '(A)') label // format_real(value)
  end subroutine write_real_line

  subroutine write_time_line(label, value)
    character(len=*), intent(in) :: label
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text, suffix

    if (.not. time_unit_set) then
       call write_real_line(label, value)
       return
    end if
    if (time_unit_milliseconds) then
       suffix = ' ms'
    else
       suffix = ' s'
    end if
    text = format_real(convert_time_value(value, time_unit_milliseconds)) // &
         suffix
    write(output_unit, '(A)') label // text
  end subroutine write_time_line

  subroutine write_optional_time_line(label, value, valid)
    character(len=*), intent(in) :: label
    real(real64), intent(in) :: value
    logical, intent(in) :: valid

    if (valid) then
       call write_time_line(label, value)
    else
       write(output_unit, '(A)') label // 'N/A'
    end if
  end subroutine write_optional_time_line

  subroutine write_optional_real_line(label, value, valid)
    character(len=*), intent(in) :: label
    real(real64), intent(in) :: value
    logical, intent(in) :: valid

    if (valid) then
       call write_real_line(label, value)
    else
       write(output_unit, '(A)') label // 'N/A'
    end if
  end subroutine write_optional_real_line

  pure function format_real(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(ES24.16E3)') value
    text = trim(adjustl(buffer))
  end function format_real

  pure function int_to_text(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int_to_text

  pure function version_provider(key) result(provider)
    character(len=*), intent(in) :: key
    character(len=:), allocatable :: provider

    select case (key)
    case ('hyperfine_version')
       provider = 'hyperfine'
    case ('hyperfart_version')
       provider = 'hyperfart'
    case default
       provider = key
    end select
  end function version_provider

  subroutine get_argument(index, value, ok)
    integer, intent(in) :: index
    character(len=:), allocatable, intent(out) :: value
    logical, intent(out) :: ok
    integer :: length, status

    ok = .false.
    call get_command_argument(index, length=length, status=status)
    if (status /= 0) return
    allocate(character(len=length) :: value)
    if (length > 0) then
       call get_command_argument(index, value, status=status)
       if (status /= 0) return
    end if
    ok = .true.
  end subroutine get_argument

  subroutine print_help()
    write(output_unit, '(A)') &
         'Usage: hyperfart-plot [--metric NAME] ' // &
         '[--time-unit second|millisecond] [--bins N] [--min VALUE] ' // &
         '[--max VALUE] [--histogram] [--log-count] [--progression] [-w N] ' // &
         '[--moving-average-width N] ' // &
         '[--no-moving-average] ' // &
         '[--whisker] [--sort-by median] [--comparison] [--parametrized] ' // &
         '[--log-x] [--log-y|--log-time] [--labels TEXT] ' // &
         '[--benchmark-names TEXT] [--titles TEXT] [--reference-metrics] ' // &
         '[--percentiles] ' // &
         '[--title TEXT] ' // &
         '[--summary-json FILE] ' // &
         '[--svg FILE] [--html FILE] [--help] [--version] FILE...'
    write(output_unit, '(A)') ''
    write(output_unit, '(A)') &
         'Read hyperfine 2.0 or hyperfart schema-version-2 JSON exports and print'
    write(output_unit, '(A)') &
         'a deterministic terminal summary with per-command statistics, 95%'
    write(output_unit, '(A)') &
         'confidence intervals, outlier counts, Cohen''s d, and two-sided Welch'
    write(output_unit, '(A)') &
         't-tests against the first command in each file, with optional terminal'
    write(output_unit, '(A)') &
         'histograms, progression charts, box-and-whisker charts, comparison'
    write(output_unit, '(A)') &
         'charts, parametrized errorbar charts, and a self-contained SVG or HTML chart.'
    write(output_unit, '(A)') ''
    write(output_unit, '(A)') 'Options:'
    write(output_unit, '(A)') &
         '  --metric NAME  select NAME from every measurement; repeat for ' // &
         'multiple metrics in command-line order (default: primary_metric)'
    write(output_unit, '(A)') &
         '  --reference-metrics  use reference metric labels, units, and ' // &
         'MiB scaling (10 metrics)'
    write(output_unit, '(A)') &
         '  --time-unit second|millisecond  convert time_* summary fields to seconds or milliseconds'
    write(output_unit, '(A)') &
         '  --histogram    print a deterministic ASCII histogram per command'
    write(output_unit, '(A)') &
         '  --log-count    scale histogram bars by log(count + 1)'
    write(output_unit, '(A)') &
         '  --bins N       histogram bin count, 1..100 (default: 10)'
    write(output_unit, '(A)') &
         '  --min VALUE, --t-min VALUE  histogram lower bound; bins span ' // &
         '[VALUE, data maximum] and exclude samples below VALUE ' // &
         '(default: data minimum)'
    write(output_unit, '(A)') &
         '  --max VALUE, --t-max VALUE  histogram upper bound; bins span ' // &
         '[data minimum, VALUE] and exclude samples above VALUE ' // &
         '(default: data maximum)'
    write(output_unit, '(A)') &
         '  --progression  print a deterministic ASCII progression chart per command'
    write(output_unit, '(A)') &
         '  -w N           moving-average window width, 1..10000 (default: samples/5)'
    write(output_unit, '(A)') &
         '  --moving-average-width N  moving-average window width, 1..10000 (default: samples/5)'
    write(output_unit, '(A)') &
         '  --no-moving-average  omit the moving-average progression curve'
    write(output_unit, '(A)') &
         '  --whisker      print a deterministic ASCII box-and-whisker chart per command'
    write(output_unit, '(A)') &
         '  --sort-by median  sort whisker panels by median (requires --whisker)'
    write(output_unit, '(A)') &
         '  --comparison   print a deterministic ASCII comparison across input files'
    write(output_unit, '(A)') &
         '  --parametrized print a deterministic ASCII parametrized errorbar chart'
    write(output_unit, '(A)') &
         '  --log-x        use a logarithmic parameter x axis (requires --parametrized)'
    write(output_unit, '(A)') &
         '  --log-y, --log-time  use a logarithmic metric y axis (requires --parametrized)'
    write(output_unit, '(A)') &
         '  --labels TEXT  comma-separated histogram and whisker labels (one per result)'
    write(output_unit, '(A)') &
         '  --benchmark-names TEXT  comma-separated comparison file labels (one per file)'
    write(output_unit, '(A)') &
         '  --titles TEXT  comma-separated parametrized file titles (one per file)'
    write(output_unit, '(A)') &
         '  --percentiles  print deterministic ASCII percentiles per command'
    write(output_unit, '(A)') &
         '  --svg FILE     write a self-contained SVG chart to FILE'
    write(output_unit, '(A)') &
         '  --html FILE    write a self-contained HTML chart to FILE'
    write(output_unit, '(A)') &
         '  --title TEXT   set the SVG and HTML chart title ' // &
         '(requires --svg or --html)'
    write(output_unit, '(A)') &
         '  --summary-json FILE  write a deterministic summary JSON file to FILE'
    write(output_unit, '(A)') &
         '  --help         print this help and exit 0'
    write(output_unit, '(A)') &
         '  --version      print hyperfart-plot 0.1.0 and exit 0'
    flush(output_unit)
  end subroutine print_help

  subroutine fail_cli(message)
    character(len=*), intent(in) :: message

    write(error_unit, '(A)') 'error: ' // message
    write(error_unit, '(A)') &
         'Usage: hyperfart-plot [--metric NAME] ' // &
         '[--time-unit second|millisecond] [--bins N] [--min VALUE] ' // &
         '[--max VALUE] [--histogram] [--log-count] [--progression] [-w N] ' // &
         '[--moving-average-width N] ' // &
         '[--no-moving-average] ' // &
         '[--whisker] [--sort-by median] [--comparison] [--parametrized] ' // &
         '[--log-x] [--log-y|--log-time] [--labels TEXT] ' // &
         '[--benchmark-names TEXT] [--titles TEXT] [--reference-metrics] ' // &
         '[--percentiles] ' // &
         '[--title TEXT] ' // &
         '[--summary-json FILE] ' // &
         '[--svg FILE] [--html FILE] [--help] [--version] FILE...'
    flush(error_unit)
    flush(output_unit)
    call exit_with_code(2)
  end subroutine fail_cli

  subroutine fail_runtime(message)
    character(len=*), intent(in) :: message

    write(error_unit, '(A)') message
    flush(error_unit)
    flush(output_unit)
    call exit_with_code(1)
  end subroutine fail_runtime

  subroutine exit_with_code(code)
    integer, intent(in) :: code

    call release_state()
    if (code == 0) then
       call c_exit(0_c_int)
    else if (code == 2) then
       call c_exit(2_c_int)
    else
       call c_exit(1_c_int)
    end if
  end subroutine exit_with_code

  subroutine release_state()
    if (allocated(files)) deallocate(files)
    if (allocated(metric_names)) deallocate(metric_names)
    if (allocated(labels)) deallocate(labels)
    if (allocated(benchmark_names)) deallocate(benchmark_names)
    if (allocated(titles)) deallocate(titles)
    if (allocated(analyses)) deallocate(analyses)
    if (allocated(comparison%commands)) deallocate(comparison%commands)
    if (allocated(comparison%paths)) deallocate(comparison%paths)
    if (allocated(comparison%means)) deallocate(comparison%means)
    if (allocated(comparison%metric)) deallocate(comparison%metric)
    if (allocated(parametrized%files)) deallocate(parametrized%files)
    if (allocated(parametrized%metric)) deallocate(parametrized%metric)
    if (allocated(parametrized%parameter_name)) &
         deallocate(parametrized%parameter_name)
    if (allocated(arg)) deallocate(arg)
    if (allocated(errmsg)) deallocate(errmsg)
    if (allocated(text)) deallocate(text)
    if (allocated(svg_path)) deallocate(svg_path)
    if (allocated(html_path)) deallocate(html_path)
    if (allocated(chart_option)) deallocate(chart_option)
    if (allocated(title)) deallocate(title)
    if (allocated(chart_path)) deallocate(chart_path)
    if (allocated(duplicate_value)) deallocate(duplicate_value)
    if (allocated(summary_path)) deallocate(summary_path)
    if (allocated(summary_text)) deallocate(summary_text)
  end subroutine release_state

end program hyperfart_plot
