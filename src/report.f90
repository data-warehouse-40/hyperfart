module report_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  use parameters_mod, only: parameter_value_t
  use metrics_mod, only: metric_count, metric_wall_clock, metric_memory_peak_resident, &
                         metric_label, metric_unit_symbol, metric_is_memory
  implicit none
  private
  public :: command_result_t, print_results

  type :: metric_statistics_t
    real(real64) :: mean = 0.0_real64
    real(real64) :: stddev = 0.0_real64
    real(real64) :: median = 0.0_real64
    real(real64) :: minimum = 0.0_real64
    real(real64) :: maximum = 0.0_real64
    integer :: outliers = 0
    real(real64), allocatable :: samples(:)
  end type metric_statistics_t

  type :: command_result_t
    character(len=:), allocatable :: command_text
    character(len=:), allocatable :: display_text
    type(parameter_value_t), allocatable :: parameters(:)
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
    integer, intent(in), optional :: selection(:)
    integer, allocatable :: metrics(:)
    character(len=:), allocatable :: command_label, unit_symbol
    integer :: i, k, metric

    if (present(selection)) then
       allocate(metrics(size(selection)))
       metrics = selection
    else
       allocate(metrics(2))
       metrics = [metric_wall_clock, metric_memory_peak_resident]
    end if

    do i = 1, size(results)
       if (i > 1) write(unit, '(A)') ''
       if (allocated(results(i)%display_text)) then
          command_label = results(i)%display_text
       else
          command_label = results(i)%command_text
       end if
       write(unit, '(A)') 'Command: ' // command_label
       do k = 1, size(metrics)
          if (k > 1) write(unit, '(A)') ''
          metric = metrics(k)
          unit_symbol = metric_unit_symbol(metric)
          write(unit, '(A)') metric_label(metric) // ' [' // unit_symbol // ']:'
          write(unit, '(A)') 'Mean [' // unit_symbol // ']: ' // &
               format_metric_value(metric, results(i)%metrics(metric)%mean)
          write(unit, '(A)') 'Std. Dev. [' // unit_symbol // ']: ' // &
               format_metric_value(metric, results(i)%metrics(metric)%stddev)
          write(unit, '(A)') 'Median [' // unit_symbol // ']: ' // &
               format_metric_value(metric, results(i)%metrics(metric)%median)
          write(unit, '(A)') 'Min [' // unit_symbol // ']: ' // &
               format_metric_value(metric, results(i)%metrics(metric)%minimum)
          write(unit, '(A)') 'Max [' // unit_symbol // ']: ' // &
               format_metric_value(metric, results(i)%metrics(metric)%maximum)
          write(unit, '(A,I0)') 'Outliers: ', results(i)%metrics(metric)%outliers
          if (k == 1) then
             if (results(i)%ci_valid) then
                write(unit, '(A)') '95% CI [' // unit_symbol // ']: ' // &
                     format_metric_value(metric, results(i)%ci_lower) // &
                     ' .. ' // format_metric_value(metric, results(i)%ci_upper)
             else
                write(unit, '(A)') '95% CI [' // unit_symbol // ']: N/A'
             end if
             if (i > 1) then
                if (results(i)%effect_valid) then
                   write(unit, '(A)') "Effect size vs first (Cohen's d): " // &
                                      format_effect(results(i)%effect_size)
                else
                   write(unit, '(A)') "Effect size vs first (Cohen's d): N/A"
                end if
             end if
          end if
       end do
    end do
  end subroutine print_results

  function format_metric_value(metric, value) result(text)
    integer, intent(in) :: metric
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text

    if (metric_is_memory(metric)) then
       text = format_memory_bytes(value)
    else
       text = format_seconds(value)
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
