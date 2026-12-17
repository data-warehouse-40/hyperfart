module metrics_mod
  use, intrinsic :: iso_fortran_env, only: real64
  implicit none
  private
  public :: metric_wall_clock, metric_cpu, metric_user, metric_system, &
            metric_memory_peak_resident, metric_count, &
            parse_metrics_selection, metric_name, metric_label, &
            metric_unit_symbol, metric_json_unit, metric_is_memory, &
            metric_direction, metric_unit_scale, select_metric_unit, &
            format_metric_markdown_value, normalize_fixed, metric_from_name, &
            metric_allowed_text

  integer, parameter :: metric_wall_clock = 1
  integer, parameter :: metric_cpu = 2
  integer, parameter :: metric_user = 3
  integer, parameter :: metric_system = 4
  integer, parameter :: metric_memory_peak_resident = 5
  integer, parameter :: metric_count = 5

  real(real64), parameter :: scale_kib = 1024.0_real64
  real(real64), parameter :: scale_mib = 1048576.0_real64
  real(real64), parameter :: scale_gib = 1073741824.0_real64
  real(real64), parameter :: scale_tib = 1099511627776.0_real64

contains

  pure function metric_allowed_text() result(text)
    character(len=:), allocatable :: text
    text = 'time_wall_clock, time_cpu, time_user, time_system, memory_peak_resident'
  end function metric_allowed_text

  pure function metric_from_name(name) result(metric)
    character(len=*), intent(in) :: name
    integer :: metric

    select case (name)
    case ('time_wall_clock')
       metric = metric_wall_clock
    case ('time_cpu')
       metric = metric_cpu
    case ('time_user')
       metric = metric_user
    case ('time_system')
       metric = metric_system
    case ('memory_peak_resident')
       metric = metric_memory_peak_resident
    case default
       metric = 0
    end select
  end function metric_from_name

  pure function metric_name(metric) result(name)
    integer, intent(in) :: metric
    character(len=:), allocatable :: name

    select case (metric)
    case (metric_wall_clock)
       name = 'time_wall_clock'
    case (metric_cpu)
       name = 'time_cpu'
    case (metric_user)
       name = 'time_user'
    case (metric_system)
       name = 'time_system'
    case (metric_memory_peak_resident)
       name = 'memory_peak_resident'
    case default
       name = 'unknown'
    end select
  end function metric_name

  pure function metric_label(metric) result(label)
    integer, intent(in) :: metric
    character(len=:), allocatable :: label

    select case (metric)
    case (metric_wall_clock)
       label = 'Wall Time'
    case (metric_cpu)
       label = 'CPU Time'
    case (metric_user)
       label = 'User Time'
    case (metric_system)
       label = 'System Time'
    case (metric_memory_peak_resident)
       label = 'Memory Peak Resident'
    case default
       label = 'Unknown'
    end select
  end function metric_label

  pure function metric_unit_symbol(metric) result(symbol)
    integer, intent(in) :: metric
    character(len=:), allocatable :: symbol

    if (metric == metric_memory_peak_resident) then
       symbol = 'B'
    else
       symbol = 's'
    end if
  end function metric_unit_symbol

  pure function metric_json_unit(metric) result(unit_name)
    integer, intent(in) :: metric
    character(len=:), allocatable :: unit_name

    if (metric == metric_memory_peak_resident) then
       unit_name = 'byte'
    else
       unit_name = 'second'
    end if
  end function metric_json_unit

  pure function metric_is_memory(metric) result(is_memory)
    integer, intent(in) :: metric
    logical :: is_memory

    is_memory = metric == metric_memory_peak_resident
  end function metric_is_memory

  pure function metric_direction(metric, decrease) result(direction)
    integer, intent(in) :: metric
    logical, intent(in) :: decrease
    character(len=:), allocatable :: direction

    if (metric_is_memory(metric)) then
       if (decrease) then
          direction = 'less'
       else
          direction = 'more'
       end if
    else
       if (decrease) then
          direction = 'faster'
       else
          direction = 'slower'
       end if
    end if
  end function metric_direction

  subroutine parse_metrics_selection(text, selection, status, message)
    character(len=*), intent(in) :: text
    integer, allocatable, intent(out) :: selection(:)
    integer, intent(out) :: status
    character(len=:), allocatable, intent(out) :: message

    character(len=len(text)) :: trimmed
    character(len=:), allocatable :: allowed, element
    integer, allocatable :: chosen(:)
    integer :: n, i, start, count, metric, j

    allocate(selection(0))
    status = 0
    message = ''
    allowed = metric_allowed_text()
    trimmed = adjustl(text)
    n = len_trim(trimmed)
    if (n == 0) then
       status = 1
       message = 'empty metric selection; allowed metrics: ' // allowed
       return
    end if

    if (trimmed(1:n) == 'default') then
       deallocate(selection)
       allocate(selection(2))
       selection = [metric_wall_clock, metric_memory_peak_resident]
       status = 0
       return
    else if (trimmed(1:n) == 'time') then
       deallocate(selection)
       allocate(selection(4))
       selection = [metric_wall_clock, metric_cpu, metric_user, metric_system]
       status = 0
       return
    else if (trimmed(1:n) == 'all') then
       deallocate(selection)
       allocate(selection(5))
       selection = [metric_wall_clock, metric_cpu, metric_user, metric_system, &
                    metric_memory_peak_resident]
       status = 0
       return
    end if

    allocate(chosen(max(n, 1)))
    count = 0
    start = 1
    do i = 1, n
       if (trimmed(i:i) == ',') then
          call consume_element(start, i - 1)
          if (status /= 0) return
          start = i + 1
       end if
    end do
    call consume_element(start, n)
    if (status /= 0) return

    deallocate(selection)
    allocate(selection(count))
    do j = 1, count
       selection(j) = chosen(j)
    end do
    status = 0

  contains

    subroutine consume_element(first, last)
      integer, intent(in) :: first, last
      integer :: k

      if (first > last) then
         status = 1
         message = 'empty metric name; allowed metrics: ' // allowed
         return
      end if
      element = trimmed(first:last)
      if (index(element, ':') > 0) then
         status = 1
         message = "metric unit suffixes are not supported ('" // element // &
                   "'); allowed metrics: " // allowed
         return
      end if
      if (element == 'default' .or. element == 'time' .or. element == 'all') then
         status = 1
         message = "preset '" // element // &
                   "' cannot be combined with other metrics or repeated; allowed metrics: " // allowed
         return
      end if
      metric = metric_from_name(element)
      if (metric == 0) then
         status = 1
         message = "unknown metric '" // element // "'; allowed metrics: " // allowed
         return
      end if
      do k = 1, count
         if (chosen(k) == metric) then
            status = 1
            message = "duplicate metric '" // element // "'; allowed metrics: " // allowed
            return
         end if
      end do
      count = count + 1
      chosen(count) = metric
    end subroutine consume_element

  end subroutine parse_metrics_selection

  pure function normalize_fixed(text) result(normalized)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: normalized
    character(len=:), allocatable :: trimmed

    trimmed = trim(adjustl(text))
    if (len(trimmed) >= 1) then
       if (trimmed(1:1) == '.') then
          normalized = '0' // trimmed
          return
       else if (len(trimmed) >= 2) then
          if (trimmed(1:2) == '-.') then
             normalized = '-0' // trimmed(2:)
             return
          else if (trimmed(1:2) == '+.') then
             normalized = '+0' // trimmed(2:)
             return
          end if
       end if
    end if
    normalized = trimmed
  end function normalize_fixed

  pure function micro_unit() result(text)
    character(len=:), allocatable :: text
    text = char(194) // char(181) // 's'
  end function micro_unit

  pure function is_zero(value) result(z)
    real(real64), intent(in) :: value
    logical :: z
    z = abs(value) < tiny(1.0_real64)
  end function is_zero

  pure function metric_unit_scale(symbol) result(scale)
    character(len=*), intent(in) :: symbol
    real(real64) :: scale

    if (symbol == 's') then
       scale = 1.0_real64
    else if (symbol == 'ms') then
       scale = 1.0e-3_real64
    else if (symbol == micro_unit()) then
       scale = 1.0e-6_real64
    else if (symbol == 'ns') then
       scale = 1.0e-9_real64
    else if (symbol == 'min') then
       scale = 60.0_real64
    else if (symbol == 'h') then
       scale = 3600.0_real64
    else if (symbol == 'KiB') then
       scale = scale_kib
    else if (symbol == 'MiB') then
       scale = scale_mib
    else if (symbol == 'GiB') then
       scale = scale_gib
    else if (symbol == 'TiB') then
       scale = scale_tib
    else
       scale = 1.0_real64
    end if
  end function metric_unit_scale

  pure subroutine select_metric_unit(metric, mean_value, symbol)
    integer, intent(in) :: metric
    real(real64), intent(in) :: mean_value
    character(len=:), allocatable, intent(out) :: symbol
    real(real64) :: magnitude

    if (is_zero(mean_value)) then
       if (metric_is_memory(metric)) then
          symbol = 'B'
       else
          symbol = 's'
       end if
       return
    end if
    magnitude = abs(mean_value)
    if (metric_is_memory(metric)) then
       if (magnitude >= scale_tib) then
          symbol = 'TiB'
       else if (magnitude >= scale_gib) then
          symbol = 'GiB'
       else if (magnitude >= scale_mib) then
          symbol = 'MiB'
       else if (magnitude >= scale_kib) then
          symbol = 'KiB'
       else
          symbol = 'B'
       end if
       return
    end if
    if (magnitude >= 3600.0_real64) then
       symbol = 'h'
    else if (magnitude >= 60.0_real64) then
       symbol = 'min'
    else if (magnitude >= 1.0_real64) then
       symbol = 's'
    else if (magnitude >= 1.0e-3_real64) then
       symbol = 'ms'
    else if (magnitude >= 1.0e-6_real64) then
       symbol = micro_unit()
    else
       symbol = 'ns'
    end if
  end subroutine select_metric_unit

  pure function format_metric_markdown_value(metric, value_base, symbol) result(text)
    integer, intent(in) :: metric
    real(real64), intent(in) :: value_base
    character(len=*), intent(in) :: symbol
    character(len=:), allocatable :: text
    character(len=64) :: buffer
    real(real64) :: scale

    scale = metric_unit_scale(symbol)
    if (.not. metric_is_memory(metric) .and. symbol == 's') then
       write(buffer, '(F0.3)') value_base / scale
    else
       write(buffer, '(F0.1)') value_base / scale
    end if
    text = normalize_fixed(buffer)
  end function format_metric_markdown_value

end module metrics_mod
