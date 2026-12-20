module report_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  use parameters_mod, only: parameter_value_t
  use metrics_mod, only: metric_count, metric_wall_clock, metric_memory_peak_resident, &
                         metric_cpu_cycles, metric_label, metric_selection_t, &
                         metric_is_memory, metric_is_counter, metric_selection_symbol, &
                         metric_scaled_value, select_metric_unit, metric_unit_scale_for, &
                         normalize_fixed
  implicit none
  private
  public :: command_result_t, env_pair_t, print_result, print_results, &
            result_metric_present, result_metric_complete, result_metric_run_count, &
            result_counter_value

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

  subroutine print_results(results, unit, selection, skip_unavailable)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in) :: unit
    type(metric_selection_t), intent(in), optional :: selection(:)
    logical, intent(in), optional :: skip_unavailable
    integer :: i

    do i = 1, size(results)
       if (present(selection)) then
          call print_result(results(i), unit, selection, i, skip_unavailable)
       else
          call print_result(results(i), unit, index=i, skip_unavailable=skip_unavailable)
       end if
    end do
  end subroutine print_results

  subroutine print_result(result, unit, selection, index, skip_unavailable)
    type(command_result_t), intent(in) :: result
    integer, intent(in) :: unit
    type(metric_selection_t), intent(in), optional :: selection(:)
    integer, intent(in), optional :: index
    logical, intent(in), optional :: skip_unavailable
    type(metric_selection_t), allocatable :: metrics(:)
    character(len=:), allocatable :: command_label, unit_symbol
    integer :: k, metric, result_index, printed
    logical :: skip_flag, complete

    result_index = 1
    if (present(index)) result_index = index
    skip_flag = .false.
    if (present(skip_unavailable)) skip_flag = skip_unavailable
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

    if (result_index > 1) write(unit, '(A)') ''
    if (allocated(result%display_text)) then
       command_label = result%display_text
    else
       command_label = result%command_text
    end if
    write(unit, '(A)') 'Command: ' // command_label
    printed = 0
    do k = 1, size(metrics)
       metric = metrics(k)%metric
       complete = result_metric_complete(result, metric)
       if (.not. complete .and. skip_flag) cycle
       printed = printed + 1
       if (printed > 1) write(unit, '(A)') ''
       if (metric_is_counter(metric) .and. &
           .not. allocated(metrics(k)%unit_symbol)) then
          call select_metric_unit(metric, result%metrics(metric)%mean, unit_symbol)
       else
          unit_symbol = metric_selection_symbol(metrics(k))
       end if
       write(unit, '(A)') metric_label(metric) // ' [' // unit_symbol // ']:'
       write(unit, '(A)') 'Mean [' // unit_symbol // ']: ' // &
            format_metric_value(metrics(k), unit_symbol, &
                                result%metrics(metric)%mean)
       write(unit, '(A)') 'Std. Dev. [' // unit_symbol // ']: ' // &
            format_metric_value(metrics(k), unit_symbol, &
                                result%metrics(metric)%stddev)
       write(unit, '(A)') 'Median [' // unit_symbol // ']: ' // &
            format_metric_value(metrics(k), unit_symbol, &
                                result%metrics(metric)%median)
       write(unit, '(A)') 'Min [' // unit_symbol // ']: ' // &
            format_metric_value(metrics(k), unit_symbol, &
                                result%metrics(metric)%minimum)
       write(unit, '(A)') 'Max [' // unit_symbol // ']: ' // &
            format_metric_value(metrics(k), unit_symbol, &
                                result%metrics(metric)%maximum)
       write(unit, '(A,I0)') 'Outliers: ', result%metrics(metric)%outliers
       if (printed == 1) then
          if (result%ci_valid) then
             write(unit, '(A)') '95% CI [' // unit_symbol // ']: ' // &
                  format_metric_value(metrics(k), unit_symbol, result%ci_lower) // &
                  ' .. ' // format_metric_value(metrics(k), unit_symbol, &
                                                result%ci_upper)
          else
             write(unit, '(A)') '95% CI [' // unit_symbol // ']: N/A'
          end if
          if (result_index > 1) then
             if (result%effect_valid) then
                write(unit, '(A)') "Effect size vs first (Cohen's d): " // &
                                   format_effect(result%effect_size)
             else
                write(unit, '(A)') "Effect size vs first (Cohen's d): N/A"
             end if
          end if
       end if
    end do
  end subroutine print_result

  function format_metric_value(selection, symbol, value) result(text)
    type(metric_selection_t), intent(in) :: selection
    character(len=*), intent(in) :: symbol
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    real(real64) :: scaled
    integer :: metric

    metric = selection%metric
    if (metric_is_counter(metric)) then
       scaled = value / metric_unit_scale_for(metric, symbol)
       text = format_counter_value(scaled)
       return
    end if
    scaled = metric_scaled_value(selection, value)
    if (metric_is_memory(metric)) then
       if (symbol == 'B') then
          text = format_memory_bytes(scaled)
       else
          text = format_memory_scaled(scaled)
       end if
    else
       text = format_seconds(scaled)
    end if
  end function format_metric_value

  function format_counter_value(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=64) :: buffer

    write(buffer, '(F0.1)') value
    text = normalize_fixed(trim(buffer))
  end function format_counter_value

  function format_memory_bytes(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=64) :: buffer
    integer(int64) :: bytes

    bytes = nint(value, int64)
    write(buffer, '(I0)') bytes
    text = trim(buffer)
  end function format_memory_bytes

  function format_memory_scaled(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=64) :: buffer

    write(buffer, '(F0.3)') value
    text = trim(buffer)
    if (len(text) >= 1) then
       if (text(1:1) == '.') then
          text = '0' // text
       else if (len(text) >= 2) then
          if (text(1:2) == '-.') text = '-0' // text(2:)
       end if
    end if
  end function format_memory_scaled

  ! F0.6 in gfortran omits the leading zero for magnitudes below one, so add
  ! it back to always print a digit before the decimal point.
  function format_seconds(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=64) :: buffer

    write(buffer, '(F0.6)') value
    text = trim(buffer)
    if (len(text) >= 1) then
       if (text(1:1) == '.') then
          text = '0' // text
       else if (len(text) >= 2) then
          if (text(1:2) == '-.') text = '-0' // text(2:)
       end if
    end if
  end function format_seconds

  function format_effect(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=64) :: buffer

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

end module report_mod
