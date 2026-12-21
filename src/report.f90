module report_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  use parameters_mod, only: parameter_value_t
  use metrics_mod, only: metric_count, metric_wall_clock, metric_memory_peak_resident, &
                         metric_cpu_cycles, metric_label, metric_name, &
                         metric_selection_t, metric_is_memory, metric_is_counter, &
                         metric_selection_symbol, select_metric_unit, &
                         metric_unit_scale_for, format_fixed, format_metric_value, &
                         format_change_value, format_factor_value, integer_to_text
  implicit none
  private
  public :: command_result_t, env_pair_t, print_result, print_results, &
            render_report, result_metric_present, result_metric_complete, &
            result_metric_run_count, result_counter_value, &
            format_effect, warning_fast_shell_message, &
            warning_ignored_failure_message, warning_initial_outlier_message, &
            format_warning_line, format_display_value, format_retained_ci_value, &
            should_warn_fast_shell, should_warn_ignored_failure, &
            compact_width_threshold, write_report_text

  integer, parameter :: min_value_width = 7
  integer, parameter :: min_unit_width = 3
  integer, parameter :: min_change_width = 14
  integer, parameter :: compact_width_threshold = 110

  type :: metric_statistics_t
    real(real64) :: mean = 0.0_real64
    real(real64) :: stddev = 0.0_real64
    real(real64) :: median = 0.0_real64
    real(real64) :: minimum = 0.0_real64
    real(real64) :: maximum = 0.0_real64
    integer :: outliers = 0
    real(real64), allocatable :: samples(:)
  end type metric_statistics_t

  type :: env_pair_t
    character(len=:), allocatable :: name
    character(len=:), allocatable :: value
  end type env_pair_t

  type :: command_result_t
    character(len=:), allocatable :: command_text
    character(len=:), allocatable :: name
    character(len=:), allocatable :: display_text
    type(parameter_value_t), allocatable :: parameters(:)
    type(env_pair_t), allocatable :: environment(:)
    type(metric_statistics_t) :: metrics(metric_count)
    integer(int64), allocatable :: counter_samples(:,:)
    logical, allocatable :: metric_present(:,:)
    integer, allocatable :: exit_codes(:)
    real(real64) :: ci_lower = 0.0_real64
    real(real64) :: ci_upper = 0.0_real64
    logical :: ci_valid = .false.
    real(real64) :: effect_size = 0.0_real64
    logical :: effect_valid = .false.
  end type command_result_t

  type :: cell_t
    character(len=:), allocatable :: text
  end type cell_t

  type :: row_t
    type(cell_t), allocatable :: cells(:)
    character(len=:), allocatable :: unit
  end type row_t

contains

  pure function result_metric_run_count(result) result(count)
    type(command_result_t), intent(in) :: result
    integer :: count, k

    count = 0
    do k = 1, metric_count
       if (allocated(result%metrics(k)%samples)) then
          if (size(result%metrics(k)%samples) > count) &
               count = size(result%metrics(k)%samples)
       end if
    end do
  end function result_metric_run_count

  pure function result_metric_present(result, metric, run_index) result(present)
    type(command_result_t), intent(in) :: result
    integer, intent(in) :: metric, run_index
    logical :: present

    present = .false.
    if (allocated(result%metric_present)) then
       if (run_index >= 1 .and. run_index <= size(result%metric_present, 1) .and. &
           metric >= 1 .and. metric <= size(result%metric_present, 2)) then
          present = result%metric_present(run_index, metric)
          return
       end if
    end if
    if (metric >= metric_cpu_cycles) return
    if (metric >= 1 .and. metric <= metric_count) then
       if (allocated(result%metrics(metric)%samples)) then
          if (run_index >= 1 .and. run_index <= &
              size(result%metrics(metric)%samples)) present = .true.
       end if
    end if
  end function result_metric_present

  pure function result_metric_complete(result, metric) result(complete)
    type(command_result_t), intent(in) :: result
    integer, intent(in) :: metric
    logical :: complete
    integer :: run_index, count

    complete = .false.
    count = result_metric_run_count(result)
    if (count <= 0) return
    do run_index = 1, count
       if (.not. result_metric_present(result, metric, run_index)) return
    end do
    complete = .true.
  end function result_metric_complete

  pure function result_counter_value(result, metric, run_index) result(value)
    type(command_result_t), intent(in) :: result
    integer, intent(in) :: metric, run_index
    integer(int64) :: value
    integer :: column

    value = 0_int64
    if (.not. metric_is_counter(metric)) return
    column = metric - metric_memory_peak_resident
    if (allocated(result%counter_samples)) then
       if (run_index >= 1 .and. run_index <= size(result%counter_samples, 1) .and. &
           column >= 1 .and. column <= size(result%counter_samples, 2)) then
          value = result%counter_samples(run_index, column)
          return
       end if
    end if
    if (allocated(result%metrics(metric)%samples)) then
       if (run_index >= 1 .and. run_index <= size(result%metrics(metric)%samples)) &
            value = nint(result%metrics(metric)%samples(run_index), int64)
    end if
  end function result_counter_value

  subroutine print_results(results, unit, selection, skip_unavailable, &
                                color_enabled, compact, status, message)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in) :: unit
    type(metric_selection_t), intent(in), optional :: selection(:)
    logical, intent(in), optional :: skip_unavailable, color_enabled, compact
    integer, intent(out), optional :: status
    character(len=:), allocatable, intent(out), optional :: message
    character(len=:), allocatable :: text, err_message
    integer :: i, report_status

    if (present(status)) status = 0
    if (present(message)) message = ''
    do i = 1, size(results)
       if (present(selection)) then
          if (i > 1) then
             call render_report(results(i), text, selection=selection, index=i, &
                  reference=results(1), skip_unavailable=skip_unavailable, &
                  color_enabled=color_enabled, compact=compact, &
                  include_separator=.true., status=report_status, message=err_message)
          else
             call render_report(results(i), text, selection=selection, index=i, &
                  skip_unavailable=skip_unavailable, color_enabled=color_enabled, &
                  compact=compact, include_separator=.true., &
                  status=report_status, message=err_message)
          end if
       else
          if (i > 1) then
             call render_report(results(i), text, index=i, reference=results(1), &
                  skip_unavailable=skip_unavailable, color_enabled=color_enabled, &
                  compact=compact, include_separator=.true., &
                  status=report_status, message=err_message)
          else
             call render_report(results(i), text, index=i, &
                  skip_unavailable=skip_unavailable, color_enabled=color_enabled, &
                  compact=compact, include_separator=.true., &
                  status=report_status, message=err_message)
          end if
       end if
       if (report_status /= 0) then
          if (present(status)) status = report_status
          if (present(message)) message = err_message
          return
       end if
       call write_report_text(unit, text)
    end do
  end subroutine print_results

  subroutine print_result(result, unit, selection, index, skip_unavailable, &
                          reference, color_enabled, compact, status, message)
    type(command_result_t), intent(in) :: result
    integer, intent(in) :: unit
    type(metric_selection_t), intent(in), optional :: selection(:)
    integer, intent(in), optional :: index
    logical, intent(in), optional :: skip_unavailable, color_enabled, compact
    type(command_result_t), intent(in), optional :: reference
    integer, intent(out), optional :: status
    character(len=:), allocatable, intent(out), optional :: message
    character(len=:), allocatable :: text, err_message
    integer :: report_status

    if (present(reference)) then
       call render_report(result, text, selection=selection, index=index, &
            reference=reference, skip_unavailable=skip_unavailable, &
            color_enabled=color_enabled, compact=compact, include_separator=.true., &
            status=report_status, message=err_message)
    else
       call render_report(result, text, selection=selection, index=index, &
            skip_unavailable=skip_unavailable, color_enabled=color_enabled, &
            compact=compact, include_separator=.true., &
            status=report_status, message=err_message)
    end if
    if (present(status)) status = report_status
    if (present(message)) message = err_message
    if (report_status == 0) call write_report_text(unit, text)
  end subroutine print_result

  subroutine write_report_text(unit, text)
    integer, intent(in) :: unit
    character(len=*), intent(in) :: text
    integer :: pos, newline_pos

    pos = 1
    do while (pos <= len(text))
       newline_pos = index(text(pos:), achar(10))
       if (newline_pos == 0) then
          write(unit, '(A)') text(pos:)
          exit
       end if
       if (newline_pos == 1) then
          write(unit, '(A)') ''
       else
          write(unit, '(A)') text(pos:pos + newline_pos - 2)
       end if
       pos = pos + newline_pos
    end do
  end subroutine write_report_text

  pure subroutine render_report(result, text, selection, index, reference, &
                                skip_unavailable, color_enabled, compact, &
                                include_separator, status, message)
    type(command_result_t), intent(in) :: result
    character(len=:), allocatable, intent(out) :: text
    type(metric_selection_t), intent(in), optional :: selection(:)
    integer, intent(in), optional :: index
    type(command_result_t), intent(in), optional :: reference
    logical, intent(in), optional :: skip_unavailable, color_enabled, compact, &
                                     include_separator
    integer, intent(out), optional :: status
    character(len=:), allocatable, intent(out), optional :: message

    type(metric_selection_t), allocatable :: metrics(:)
    type(row_t), allocatable :: rows(:)
    character(len=:), allocatable :: display_name, err_message, primary_symbol
    integer, allocatable :: widths(:)
    integer :: result_index, run_count, ncols, nrows, printed, unit_width
    integer :: value_col_end, report_status
    real(real64) :: primary_scale
    logical :: skip_flag, color_flag, compact_flag, include_sep, comparison
    logical :: multiple_runs, primary_complete

    result_index = 1
    if (present(index)) result_index = index
    skip_flag = .false.
    if (present(skip_unavailable)) skip_flag = skip_unavailable
    color_flag = .false.
    if (present(color_enabled)) color_flag = color_enabled
    compact_flag = .false.
    if (present(compact)) compact_flag = compact
    include_sep = .true.
    if (present(include_separator)) include_sep = include_separator
    report_status = 0
    err_message = ''

    if (present(selection)) then
       allocate(metrics(size(selection)))
       metrics = selection
    else
       allocate(metrics(2))
       metrics(1)%metric = metric_wall_clock
       metrics(1)%scale = 1.0_real64
       metrics(2)%metric = metric_memory_peak_resident
       metrics(2)%scale = 1.0_real64
    end if

    if (allocated(result%display_text)) then
       display_name = result%display_text
    else
       display_name = result%command_text
    end if
    run_count = result_metric_run_count(result)
    comparison = present(reference)
    multiple_runs = run_count > 1

    ncols = merge(5, 2, multiple_runs)
    if (comparison) ncols = ncols + 2
    value_col_end = merge(5, 2, multiple_runs)

    allocate(rows(size(metrics) + 1))
    allocate(rows(1)%cells(ncols))
    rows(1)%unit = ''
    rows(1)%cells(1)%text = ''
    if (multiple_runs) then
       rows(1)%cells(2)%text = 'mean'
       rows(1)%cells(3)%text = char(207) // char(131)
       rows(1)%cells(4)%text = 'min'
       rows(1)%cells(5)%text = 'max'
    else
       rows(1)%cells(2)%text = 'Value'
    end if
    if (comparison) then
       rows(1)%cells(ncols - 1)%text = ''
       rows(1)%cells(ncols)%text = ''
    end if

    call build_report_rows(result, metrics, display_name, reference, rows, &
         ncols, multiple_runs, comparison, skip_flag, compact_flag, printed, &
         primary_complete, primary_symbol, primary_scale, report_status, &
         err_message)

    if (report_status /= 0) then
       text = ''
       if (present(status)) status = report_status
       if (present(message)) message = err_message
       return
    end if
    nrows = printed + 1

    call compute_report_widths(rows, nrows, metrics, ncols, value_col_end, &
         compact_flag, unit_width, widths)
    call render_report_table(result_index, run_count, display_name, color_flag, &
         compact_flag, multiple_runs, comparison, rows, nrows, widths, &
         unit_width, ncols, value_col_end, text)
    call append_retained_report(result, metrics, result_index, primary_complete, &
         primary_symbol, primary_scale, include_sep, text)

    if (present(status)) status = 0
    if (present(message)) message = ''
  end subroutine render_report

  pure subroutine build_report_rows(result, metrics, display_name, reference, &
                                    rows, ncols, multiple_runs, comparison, &
                                    skip_flag, compact_flag, printed, &
                                    primary_complete, primary_symbol, &
                                    primary_scale, report_status, err_message)
    type(command_result_t), intent(in) :: result
    type(metric_selection_t), intent(in) :: metrics(:)
    character(len=*), intent(in) :: display_name
    type(command_result_t), intent(in), optional :: reference
    type(row_t), intent(inout) :: rows(:)
    integer, intent(in) :: ncols
    logical, intent(in) :: multiple_runs, comparison, skip_flag, compact_flag
    integer, intent(out) :: printed, report_status
    logical, intent(out) :: primary_complete
    character(len=:), allocatable, intent(out) :: primary_symbol, err_message
    real(real64), intent(out) :: primary_scale

    character(len=:), allocatable :: symbol, change_text, factor_text
    integer :: k, metric
    logical :: complete, baseline_present
    real(real64) :: scale_mean, unit_scale, baseline_mean

    printed = 0
    primary_complete = .false.
    primary_symbol = ''
    primary_scale = 1.0_real64
    report_status = 0
    err_message = ''

    do k = 1, size(metrics)
       metric = metrics(k)%metric
       complete = result_metric_complete(result, metric)
       if (.not. complete) then
          if (.not. skip_flag) then
             report_status = 1
             err_message = "Metric '" // metric_name(metric) // &
                  "' is unavailable for '" // display_name // "'"
             exit
          end if
          cycle
       end if
       printed = printed + 1
       allocate(rows(1 + printed)%cells(ncols))
       rows(1 + printed)%cells(1)%text = metric_label(metric)
       baseline_present = .false.
       baseline_mean = 0.0_real64
       if (comparison) then
          if (result_metric_complete(reference, metric) .and. &
              result_metric_run_count(reference) > 0) then
             baseline_present = .true.
             baseline_mean = reference%metrics(metric)%mean
          end if
       end if
       if (comparison .and. baseline_present .and. &
           abs(baseline_mean) > 0.0_real64) then
          scale_mean = baseline_mean
       else
          scale_mean = result%metrics(metric)%mean
       end if
       call report_unit_for(metrics(k), scale_mean, symbol, unit_scale)
       if (compact_flag .and. symbol /= 'count') then
          rows(1 + printed)%cells(1)%text = metric_label(metric) // ' [' // symbol // ']'
       end if
       rows(1 + printed)%cells(2)%text = format_metric_value(metric, &
            result%metrics(metric)%mean, symbol)
       if (multiple_runs) then
          rows(1 + printed)%cells(3)%text = format_metric_value(metric, &
               result%metrics(metric)%stddev, symbol)
          rows(1 + printed)%cells(4)%text = format_metric_value(metric, &
               result%metrics(metric)%minimum, symbol)
          rows(1 + printed)%cells(5)%text = format_metric_value(metric, &
               result%metrics(metric)%maximum, symbol)
       end if
       if (comparison) then
          if (baseline_present) then
             change_text = format_change_value(result%metrics(metric)%mean, &
                                               baseline_mean)
             factor_text = format_factor_value(result%metrics(metric)%mean, &
                  baseline_mean, metric)
          else
             change_text = 'N/A'
             factor_text = ''
          end if
          rows(1 + printed)%cells(ncols - 1)%text = change_text
          rows(1 + printed)%cells(ncols)%text = factor_text
       end if
       if (symbol == 'count') then
          rows(1 + printed)%unit = ''
       else
          rows(1 + printed)%unit = symbol
       end if
       if (k == 1) then
          primary_complete = .true.
          primary_symbol = symbol
          primary_scale = unit_scale
       end if
    end do
  end subroutine build_report_rows

  pure subroutine compute_report_widths(rows, nrows, metrics, ncols, &
                                        value_col_end, compact_flag, &
                                        unit_width, widths)
    type(row_t), intent(in) :: rows(:)
    integer, intent(in) :: nrows, ncols, value_col_end
    type(metric_selection_t), intent(in) :: metrics(:)
    logical, intent(in) :: compact_flag
    integer, intent(out) :: unit_width
    integer, allocatable, intent(out) :: widths(:)

    integer :: r, k, column, width, metric_width

    unit_width = min_unit_width
    do r = 1, nrows
       width = utf8_length(rows(r)%unit)
       if (width > unit_width) unit_width = width
    end do
    metric_width = 0
    do k = 1, size(metrics)
       width = utf8_length(metric_label(metrics(k)%metric))
       if (width > metric_width) metric_width = width
    end do
    allocate(widths(ncols))
    do column = 1, ncols
       width = 0
       do r = 1, nrows
          width = max(width, utf8_length(rows(r)%cells(column)%text))
       end do
       if (column == 1) then
          width = max(width, metric_width)
       else if (column >= 2 .and. column <= value_col_end) then
          width = max(width, merge(5, min_value_width, compact_flag))
       else
          width = max(width, merge(7, min_change_width, compact_flag))
       end if
       widths(column) = width
    end do
  end subroutine compute_report_widths

  pure subroutine render_report_table(result_index, run_count, display_name, &
                                      color_flag, compact_flag, multiple_runs, &
                                      comparison, rows, nrows, widths, &
                                      unit_width, ncols, value_col_end, text)
    integer, intent(in) :: result_index, run_count, nrows, unit_width, ncols, &
                           value_col_end
    character(len=*), intent(in) :: display_name
    logical, intent(in) :: color_flag, compact_flag, multiple_runs, comparison
    type(row_t), intent(in) :: rows(:)
    integer, intent(in) :: widths(:)
    character(len=:), allocatable, intent(out) :: text

    character(len=:), allocatable :: line, cell_text, styled, padding, sep, change_text
    integer :: r, row_index, column, padding_len, row_unit_len, unit_padding
    logical :: is_factor, is_change, has_unit, alpha, empty_unit

    text = ''
    text = text // ansi_wrap('Benchmark ' // integer_to_text(result_index), '1', color_flag) // &
         ': ' // ansi_wrap(display_name, '1;37', color_flag) // ' ' // &
         ansi_wrap('(' // integer_to_text(run_count) // ' ' // &
              run_suffix(run_count) // ')', '2', color_flag) // &
         achar(10)

    do r = 1, nrows
       row_index = r - 1
       line = ''
       do column = 1, ncols
          cell_text = rows(r)%cells(column)%text
          is_factor = comparison .and. column == ncols
          is_change = comparison .and. column >= ncols - 1
          if (row_index == 0 .and. is_change) exit
          if (column > 1) then
             sep = '  '
             if (multiple_runs .and. column == 3) then
                sep = ' ' // char(194) // char(177) // ' '
             else if (multiple_runs .and. column == 5) then
                sep = ' ' // char(226) // char(128) // char(166) // ' '
             end if
             line = line // sep
          end if
          padding_len = widths(column) - utf8_length(cell_text)
          if (padding_len > 0) then
             padding = repeat(' ', padding_len)
          else
             padding = ''
          end if
          has_unit = (.not. compact_flag) .and. column >= 2 .and. &
               column <= value_col_end
          if (has_unit .and. len(rows(r)%unit) > 0) then
             cell_text = cell_text // ' ' // rows(r)%unit
          end if
          if (is_change) then
             alpha = .false.
             if (comparison) then
                change_text = rows(r)%cells(ncols - 1)%text
                if (len(change_text) > 0) then
                   if (change_text(1:1) == '-') then
                      styled = ansi_wrap(cell_text, '32', color_flag)
                      alpha = .true.
                   else if (change_text(1:1) == '+') then
                      styled = ansi_wrap(cell_text, '31', color_flag)
                      alpha = .true.
                   end if
                end if
             end if
             if (.not. alpha) styled = cell_text
          else if (column == 2 .or. column == 3) then
             styled = ansi_wrap(cell_text, '32', color_flag)
          else if (column == 4) then
             styled = ansi_wrap(cell_text, '36', color_flag)
          else if (column == 5) then
             styled = ansi_wrap(cell_text, '35', color_flag)
          else
             styled = cell_text
          end if
          if (column == 1 .or. is_factor) then
             line = line // styled // padding
          else
             line = line // padding // styled
          end if
          if (has_unit .and. unit_width > 0) then
             row_unit_len = utf8_length(rows(r)%unit)
             empty_unit = len(rows(r)%unit) == 0
             unit_padding = unit_width - row_unit_len + merge(1, 0, empty_unit)
             if (unit_padding > 0) line = line // repeat(' ', unit_padding)
          end if
       end do
       line = trim(line)
       if (row_index == 1) line = bold_wrap_line(line, color_flag)
       text = text // '  ' // line // achar(10)
    end do
  end subroutine render_report_table

  pure subroutine append_retained_report(result, metrics, result_index, &
                                         primary_complete, primary_symbol, &
                                         primary_scale, include_sep, text)
    type(command_result_t), intent(in) :: result
    type(metric_selection_t), intent(in) :: metrics(:)
    integer, intent(in) :: result_index
    logical, intent(in) :: primary_complete, include_sep
    character(len=*), intent(in) :: primary_symbol
    real(real64), intent(in) :: primary_scale
    character(len=:), allocatable, intent(inout) :: text

    character(len=:), allocatable :: list_text
    integer :: k, metric, primary_metric

    list_text = ''
    do k = 1, size(metrics)
       metric = metrics(k)%metric
       if (.not. result_metric_complete(result, metric)) cycle
       if (len(list_text) > 0) list_text = list_text // ', '
       list_text = list_text // metric_label(metric) // ' ' // &
            integer_to_text(result%metrics(metric)%outliers)
    end do
    text = text // 'Outliers: ' // list_text // achar(10)

    if (primary_complete .and. size(metrics) > 0) then
       primary_metric = metrics(1)%metric
       if (result%ci_valid) then
          text = text // '95% CI [' // primary_symbol // ']: ' // &
               format_retained_ci_value(primary_metric, primary_symbol, &
                    primary_scale, result%ci_lower) // ' .. ' // &
               format_retained_ci_value(primary_metric, primary_symbol, &
                    primary_scale, result%ci_upper) // achar(10)
       else
          text = text // '95% CI [' // primary_symbol // ']: N/A' // achar(10)
       end if
       if (result_index > 1) then
          if (result%effect_valid) then
             text = text // "Effect size vs first (Cohen's d): " // &
                  format_effect(result%effect_size) // achar(10)
          else
             text = text // "Effect size vs first (Cohen's d): N/A" // achar(10)
          end if
       end if
    end if

    if (include_sep) text = text // ' ' // achar(10)
  end subroutine append_retained_report

  pure subroutine report_unit_for(selection, scale_mean, symbol, scale)
    type(metric_selection_t), intent(in) :: selection
    real(real64), intent(in) :: scale_mean
    character(len=:), allocatable, intent(out) :: symbol
    real(real64), intent(out) :: scale

    if (allocated(selection%unit_symbol)) then
       symbol = selection%unit_symbol
       scale = selection%scale
    else
       call select_metric_unit(selection%metric, scale_mean, symbol)
       scale = metric_unit_scale_for(selection%metric, symbol)
    end if
  end subroutine report_unit_for

  pure function utf8_length(text) result(count)
    character(len=*), intent(in) :: text
    integer :: count, i, code

    count = 0
    do i = 1, len(text)
       code = iachar(text(i:i))
       if (code < 128 .or. code >= 192) count = count + 1
    end do
  end function utf8_length

  pure function ansi_wrap(text, code, enabled) result(styled)
    character(len=*), intent(in) :: text, code
    logical, intent(in) :: enabled
    character(len=:), allocatable :: styled
    character(len=1), parameter :: esc = achar(27)

    if (.not. enabled) then
       styled = text
    else
       styled = esc // '[' // code // 'm' // text // esc // '[0m'
    end if
  end function ansi_wrap

  pure function bold_wrap_line(line, enabled) result(styled)
    character(len=*), intent(in) :: line
    logical, intent(in) :: enabled
    character(len=:), allocatable :: styled, work, style_seq, reset_seq
    character(len=1), parameter :: esc = achar(27)
    integer :: pos, idx, end_pos

    if (.not. enabled) then
       styled = line
       return
    end if
    style_seq = esc // '[1m'
    reset_seq = esc // '[0m'
    work = ''
    pos = 1
    do while (pos <= len(line))
       idx = index(line(pos:), reset_seq)
       if (idx == 0) then
          work = work // line(pos:)
          exit
       end if
       end_pos = pos + idx - 1 + len(reset_seq) - 1
       work = work // line(pos:end_pos) // style_seq
       pos = end_pos + 1
    end do
    styled = style_seq // work // reset_seq
  end function bold_wrap_line

  pure function run_suffix(count) result(text)
    integer, intent(in) :: count
    character(len=:), allocatable :: text

    if (count == 1) then
       text = 'run'
    else
       text = 'runs'
    end if
  end function run_suffix

  pure function format_retained_ci_value(metric, symbol, scale, value) result(text)
    integer, intent(in) :: metric
    character(len=*), intent(in) :: symbol
    real(real64), intent(in) :: scale, value
    character(len=:), allocatable :: text
    character(len=64) :: buffer
    integer(int64) :: bytes

    if (metric_is_counter(metric)) then
       text = format_fixed(value / scale, 1)
    else if (metric_is_memory(metric)) then
       if (symbol == 'B') then
          bytes = nint(value / scale, int64)
          write(buffer, '(I0)') bytes
          text = trim(buffer)
       else
          text = format_fixed(value / scale, 3)
       end if
    else
       text = format_fixed(value / scale, 6)
    end if
  end function format_retained_ci_value

  pure function format_display_value(selection, value) result(text)
    type(metric_selection_t), intent(in) :: selection
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text, symbol
    real(real64) :: scale

    call report_unit_for(selection, value, symbol, scale)
    text = format_metric_value(selection%metric, value, symbol)
    if (symbol /= 'count') text = text // ' ' // symbol
  end function format_display_value

  pure function format_effect(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=512) :: buffer

    write(buffer, '(SP,F0.2)') value
    text = trim(buffer)
    if (len(text) >= 1) then
       if (text(1:1) == '+' .or. text(1:1) == '-') then
          if (len(text) >= 2) then
             if (text(2:2) == '.') text = text(1:1) // '0' // text(2:)
          end if
       else if (text(1:1) == '.') then
          text = '+0' // text
       end if
    end if
    if (text == '-0.00') text = '+0.00'
  end function format_effect

  pure function warning_fast_shell_message() result(text)
    character(len=:), allocatable :: text
    text = 'Command took less than 5 ms to complete. Note that the wall-clock ' // &
         'measurements might be inaccurate because hyperfine can not calibrate ' // &
         'the shell startup time much more precise than this limit. You can try ' // &
         'to use the `-N`/`--shell=none` option to disable the shell completely.'
  end function warning_fast_shell_message

  pure function warning_ignored_failure_message() result(text)
    character(len=:), allocatable :: text
    text = 'Ignoring non-zero exit code.'
  end function warning_ignored_failure_message

  pure function warning_initial_outlier_message(selection, value, warmup_in_use, &
                                                prepare_in_use) result(text)
    type(metric_selection_t), intent(in) :: selection
    real(real64), intent(in) :: value
    logical, intent(in) :: warmup_in_use, prepare_in_use
    character(len=:), allocatable :: text, formatted, hints

    formatted = format_display_value(selection, value)
    if (selection%metric /= metric_wall_clock) then
       text = "The first benchmarking run for this command had an unusually high " // &
            "value for the primary '" // metric_name(selection%metric) // &
            "' metric (" // formatted // ') compared with the rest.'
       return
    end if
    select case (warmup_in_use)
    case (.true.)
       if (prepare_in_use) then
          hints = "You are already using both the '--warmup' option as well as " // &
               "the '--prepare' option. Consider re-running the benchmark on a " // &
               'quiet system. Maybe it was a random outlier. Alternatively, ' // &
               'consider increasing the warmup count.'
       else
          hints = "You are already using the '--warmup' option which helps to fill " // &
               'these caches before the actual benchmark. You can either try to ' // &
               'increase the warmup count further or re-run this benchmark on a ' // &
               'quiet system in case it was a random outlier. Alternatively, ' // &
               "consider using the '--prepare' option to clear the caches before " // &
               'each timing run.'
       end if
    case default
       if (prepare_in_use) then
          hints = "You are already using the '--prepare' option which can be used " // &
               "to clear caches. If you did not use a cache-clearing command with " // &
               "'--prepare', you can either try that or consider using the " // &
               "'--warmup' option to fill those caches before the actual benchmark."
       else
          hints = "You should consider using the '--warmup' option to fill those " // &
               'caches before the actual benchmark. Alternatively, use the ' // &
               "'--prepare' option to clear the caches before each timing run."
       end if
    end select
    text = 'The first benchmarking run for this command was significantly slower ' // &
         'than the rest (' // formatted // '). This could be caused by ' // &
         '(filesystem) caches that were not filled until after the first run. ' // hints
  end function warning_initial_outlier_message

  pure function format_warning_line(message, color_enabled) result(text)
    character(len=*), intent(in) :: message
    logical, intent(in) :: color_enabled
    character(len=:), allocatable :: text

    if (color_enabled) then
       text = '  ' // ansi_wrap('Warning', '33', .true.) // ': ' // message
    else
       text = '  Warning: ' // message
    end if
  end function format_warning_line

  pure function should_warn_fast_shell(wall_selected, shell_mode, debug_mode, &
                                       minimum_wall) result(warn)
    logical, intent(in) :: wall_selected, shell_mode, debug_mode
    real(real64), intent(in) :: minimum_wall
    logical :: warn

    warn = wall_selected .and. shell_mode .and. (.not. debug_mode) .and. &
           minimum_wall < 0.005_real64
  end function should_warn_fast_shell

  pure function should_warn_ignored_failure(recorded_failures) result(warn)
    integer, intent(in) :: recorded_failures
    logical :: warn

    warn = recorded_failures > 0
  end function should_warn_ignored_failure

end module report_mod
