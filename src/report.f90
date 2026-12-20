module report_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  use parameters_mod, only: parameter_value_t
  use metrics_mod, only: metric_count, metric_wall_clock, metric_memory_peak_resident, &
                         metric_label, metric_selection_t, metric_is_memory, &
                         metric_selection_symbol, metric_scaled_value
  implicit none
  private
  public :: command_result_t, env_pair_t, print_result, print_results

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
    integer, allocatable :: exit_codes(:)
    real(real64) :: ci_lower = 0.0_real64
    real(real64) :: ci_upper = 0.0_real64
    logical :: ci_valid = .false.
    real(real64) :: effect_size = 0.0_real64
    logical :: effect_valid = .false.
  end type command_result_t

contains

  subroutine print_results(results, unit, selection)
    type(command_result_t), intent(in) :: results(:)
    integer, intent(in) :: unit
    type(metric_selection_t), intent(in), optional :: selection(:)
    integer :: i

    do i = 1, size(results)
       if (present(selection)) then
          call print_result(results(i), unit, selection, i)
       else
          call print_result(results(i), unit, index=i)
       end if
    end do
  end subroutine print_results

  subroutine print_result(result, unit, selection, index)
    type(command_result_t), intent(in) :: result
    integer, intent(in) :: unit
    type(metric_selection_t), intent(in), optional :: selection(:)
    integer, intent(in), optional :: index
    type(metric_selection_t), allocatable :: metrics(:)
    character(len=:), allocatable :: command_label, unit_symbol
    integer :: k, metric, result_index

    result_index = 1
    if (present(index)) result_index = index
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
    do k = 1, size(metrics)
       if (k > 1) write(unit, '(A)') ''
       metric = metrics(k)%metric
       unit_symbol = metric_selection_symbol(metrics(k))
       write(unit, '(A)') metric_label(metric) // ' [' // unit_symbol // ']:'
       write(unit, '(A)') 'Mean [' // unit_symbol // ']: ' // &
            format_metric_value(metrics(k), result%metrics(metric)%mean)
       write(unit, '(A)') 'Std. Dev. [' // unit_symbol // ']: ' // &
            format_metric_value(metrics(k), result%metrics(metric)%stddev)
       write(unit, '(A)') 'Median [' // unit_symbol // ']: ' // &
            format_metric_value(metrics(k), result%metrics(metric)%median)
       write(unit, '(A)') 'Min [' // unit_symbol // ']: ' // &
            format_metric_value(metrics(k), result%metrics(metric)%minimum)
       write(unit, '(A)') 'Max [' // unit_symbol // ']: ' // &
            format_metric_value(metrics(k), result%metrics(metric)%maximum)
       write(unit, '(A,I0)') 'Outliers: ', result%metrics(metric)%outliers
       if (k == 1) then
          if (result%ci_valid) then
             write(unit, '(A)') '95% CI [' // unit_symbol // ']: ' // &
                  format_metric_value(metrics(k), result%ci_lower) // &
                  ' .. ' // format_metric_value(metrics(k), result%ci_upper)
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

  function format_metric_value(selection, value) result(text)
    type(metric_selection_t), intent(in) :: selection
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    real(real64) :: scaled

    scaled = metric_scaled_value(selection, value)
    if (metric_is_memory(selection%metric)) then
       if (metric_selection_symbol(selection) == 'B') then
          text = format_memory_bytes(scaled)
       else
          text = format_memory_scaled(scaled)
       end if
    else
       text = format_seconds(scaled)
    end if
  end function format_metric_value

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
