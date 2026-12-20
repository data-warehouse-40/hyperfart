module metrics_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite, ieee_is_nan
  implicit none
  private
  public :: metric_wall_clock, metric_cpu, metric_user, metric_system, &
            metric_memory_peak_resident, metric_cpu_cycles, metric_instructions, &
            metric_cache_references, metric_cache_misses, metric_branch_misses, &
            metric_count, metric_selection_t, platform_linux, platform_macos, &
            platform_other, parse_metrics_selection, parse_metric_unit, metric_name, &
            metric_label, metric_unit_symbol, metric_json_unit, metric_is_memory, &
            metric_is_time, metric_is_counter, metric_direction, metric_unit_scale, &
            metric_unit_scale_for, metric_unit_expected_text, metric_selection_symbol, &
            metric_scaled_value, select_metric_unit, is_zero, format_fixed, &
            format_metric_value, format_change_value, format_factor_value, &
            normalize_fixed, metric_from_name, &
            metric_allowed_text, metric_ensure_available, check_metric_availability, &
            integer_to_text

  interface integer_to_text
     module procedure integer_to_text_default, integer_to_text_int64
  end interface

  type :: metric_selection_t
    integer :: metric = 0
    character(len=:), allocatable :: unit_symbol
    real(real64) :: scale = 1.0_real64
  end type metric_selection_t

  integer, parameter :: metric_wall_clock = 1
  integer, parameter :: metric_cpu = 2
  integer, parameter :: metric_user = 3
  integer, parameter :: metric_system = 4
  integer, parameter :: metric_memory_peak_resident = 5
  integer, parameter :: metric_cpu_cycles = 6
  integer, parameter :: metric_instructions = 7
  integer, parameter :: metric_cache_references = 8
  integer, parameter :: metric_cache_misses = 9
  integer, parameter :: metric_branch_misses = 10
  integer, parameter :: metric_count = 10
  integer, parameter :: platform_linux = 1
  integer, parameter :: platform_macos = 2
  integer, parameter :: platform_other = 3

  real(real64), parameter :: scale_ns = 1.0e-9_real64
  real(real64), parameter :: scale_us = 1.0e-6_real64
  real(real64), parameter :: scale_ms = 1.0e-3_real64
  real(real64), parameter :: scale_kib = 1024.0_real64
  real(real64), parameter :: scale_mib = 1048576.0_real64
  real(real64), parameter :: scale_gib = 1073741824.0_real64
  real(real64), parameter :: scale_tib = 1099511627776.0_real64
  real(real64), parameter :: scale_kb = 1.0e3_real64
  real(real64), parameter :: scale_mb = 1.0e6_real64
  real(real64), parameter :: scale_gb = 1.0e9_real64
  real(real64), parameter :: scale_tb = 1.0e12_real64

contains

  pure function metric_allowed_text() result(text)
    character(len=:), allocatable :: text
    text = 'time_wall_clock, time_cpu, time_user, time_system, memory_peak_resident, ' // &
           'cpu_cycles, instructions, cache_references, cache_misses, branch_misses'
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
    case ('cpu_cycles')
       metric = metric_cpu_cycles
    case ('instructions')
       metric = metric_instructions
    case ('cache_references')
       metric = metric_cache_references
    case ('cache_misses')
       metric = metric_cache_misses
    case ('branch_misses')
       metric = metric_branch_misses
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
    case (metric_cpu_cycles)
       name = 'cpu_cycles'
    case (metric_instructions)
       name = 'instructions'
    case (metric_cache_references)
       name = 'cache_references'
    case (metric_cache_misses)
       name = 'cache_misses'
    case (metric_branch_misses)
       name = 'branch_misses'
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
       label = 'CPU time'
    case (metric_user)
       label = 'User time'
    case (metric_system)
       label = 'System time'
    case (metric_memory_peak_resident)
       label = 'Memory'
    case (metric_cpu_cycles)
       label = 'CPU cycles'
    case (metric_instructions)
       label = 'Instructions'
    case (metric_cache_references)
       label = 'Cache references'
    case (metric_cache_misses)
       label = 'Cache misses'
    case (metric_branch_misses)
       label = 'Branch misses'
    case default
       label = 'Unknown'
    end select
  end function metric_label

  pure function metric_unit_symbol(metric) result(symbol)
    integer, intent(in) :: metric
    character(len=:), allocatable :: symbol

    if (metric_is_counter(metric)) then
       symbol = 'count'
    else if (metric == metric_memory_peak_resident) then
       symbol = 'B'
    else
       symbol = 's'
    end if
  end function metric_unit_symbol

  pure function metric_json_unit(metric) result(unit_name)
    integer, intent(in) :: metric
    character(len=:), allocatable :: unit_name

    if (metric_is_counter(metric)) then
       unit_name = 'count'
    else if (metric == metric_memory_peak_resident) then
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

  pure function metric_is_time(metric) result(is_time)
    integer, intent(in) :: metric
    logical :: is_time

    is_time = metric == metric_wall_clock .or. metric == metric_cpu .or. &
         metric == metric_user .or. metric == metric_system
  end function metric_is_time

  pure function metric_is_counter(metric) result(is_counter)
    integer, intent(in) :: metric
    logical :: is_counter

    is_counter = metric >= metric_cpu_cycles .and. metric <= metric_branch_misses
  end function metric_is_counter

  pure function metric_unit_expected_text(metric) result(text)
    integer, intent(in) :: metric
    character(len=:), allocatable :: text

    if (metric_is_time(metric)) then
       text = 'ns, ' // micro_unit() // ', ms, s, min, h'
    else if (metric_is_memory(metric)) then
       text = 'B, kB, MB, GB, TB, KiB, MiB, GiB, TiB'
    else
       text = 'count, k, M, B'
    end if
  end function metric_unit_expected_text

  pure subroutine metric_ensure_available(metric, shell_enabled, platform, ok, message)
    integer, intent(in) :: metric, platform
    logical, intent(in) :: shell_enabled
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(out) :: message

    ok = .true.
    message = ''
    if (.not. metric_is_counter(metric)) return
    if (shell_enabled) then
       ok = .false.
       message = "Metric '" // metric_name(metric) // &
            "' is unavailable when a shell is enabled"
       return
    end if
    if (platform /= platform_linux .and. platform /= platform_macos) then
       ok = .false.
       message = "Metric '" // metric_name(metric) // "' is unavailable on this platform"
       return
    end if
    if (platform == platform_macos .and. metric /= metric_cpu_cycles .and. &
        metric /= metric_instructions) then
       ok = .false.
       message = "Metric '" // metric_name(metric) // "' is unavailable on macOS"
       return
    end if
  end subroutine metric_ensure_available

  pure subroutine check_metric_availability(selection, present, command_line, &
                                            skip_unavailable, ok, message)
    type(metric_selection_t), intent(in) :: selection(:)
    logical, intent(in) :: present(:)
    character(len=*), intent(in) :: command_line
    logical, intent(in) :: skip_unavailable
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(out) :: message
    integer :: i, metric
    logical :: available

    ok = .true.
    message = ''
    if (skip_unavailable) return
    do i = 1, size(selection)
       metric = selection(i)%metric
       available = .false.
       if (metric >= 1 .and. metric <= size(present)) available = present(metric)
       if (.not. available) then
          ok = .false.
          message = "Metric '" // metric_name(metric) // "' is unavailable for '" // &
               command_line // "'. Check platform support and hardware-counter permissions."
          return
       end if
    end do
  end subroutine check_metric_availability

  pure function metric_direction(metric, decrease) result(direction)
    integer, intent(in) :: metric
    logical, intent(in) :: decrease
    character(len=:), allocatable :: direction

    if (metric_is_time(metric)) then
       if (decrease) then
          direction = 'faster'
       else
          direction = 'slower'
       end if
    else
       if (decrease) then
          direction = 'less'
       else
          direction = 'more'
       end if
    end if
  end function metric_direction

  pure subroutine parse_metric_unit(metric, text, symbol, scale, valid)
    integer, intent(in) :: metric
    character(len=*), intent(in) :: text
    character(len=:), allocatable, intent(out) :: symbol
    real(real64), intent(out) :: scale
    logical, intent(out) :: valid

    symbol = ''
    scale = 1.0_real64
    valid = .false.
    if (len(text) == 0) return

    if (metric_is_memory(metric)) then
       select case (text)
       case ('B')
          symbol = 'B'
          scale = 1.0_real64
       case ('kB')
          symbol = 'kB'
          scale = scale_kb
       case ('MB')
          symbol = 'MB'
          scale = scale_mb
       case ('GB')
          symbol = 'GB'
          scale = scale_gb
       case ('TB')
          symbol = 'TB'
          scale = scale_tb
       case ('KiB')
          symbol = 'KiB'
          scale = scale_kib
       case ('MiB')
          symbol = 'MiB'
          scale = scale_mib
       case ('GiB')
          symbol = 'GiB'
          scale = scale_gib
       case ('TiB')
          symbol = 'TiB'
          scale = scale_tib
       case default
          return
       end select
    else if (metric_is_counter(metric)) then
       select case (text)
       case ('count')
          symbol = 'count'
          scale = 1.0_real64
       case ('k')
          symbol = 'k'
          scale = scale_kb
       case ('M')
          symbol = 'M'
          scale = scale_mb
       case ('B')
          symbol = 'B'
          scale = scale_gb
       case default
          return
       end select
    else
       if (text == 'ns') then
          symbol = 'ns'
          scale = scale_ns
       else if (text == 'us' .or. text == micro_unit()) then
          symbol = micro_unit()
          scale = scale_us
       else if (text == 'ms') then
          symbol = 'ms'
          scale = scale_ms
       else if (text == 's') then
          symbol = 's'
          scale = 1.0_real64
       else if (text == 'min') then
          symbol = 'min'
          scale = 60.0_real64
       else if (text == 'h') then
          symbol = 'h'
          scale = 3600.0_real64
       else
          return
       end if
    end if
    valid = .true.
  end subroutine parse_metric_unit

  pure function metric_selection_symbol(selection) result(symbol)
    type(metric_selection_t), intent(in) :: selection
    character(len=:), allocatable :: symbol

    if (allocated(selection%unit_symbol)) then
       symbol = selection%unit_symbol
    else
       symbol = metric_unit_symbol(selection%metric)
    end if
  end function metric_selection_symbol

  pure function metric_scaled_value(selection, value) result(scaled)
    type(metric_selection_t), intent(in) :: selection
    real(real64), intent(in) :: value
    real(real64) :: scaled

    if (.not. allocated(selection%unit_symbol)) then
       scaled = value
    else
       scaled = value / selection%scale
    end if
  end function metric_scaled_value

  pure function expected_metrics_text() result(text)
    character(len=:), allocatable :: text
    text = 'time_wall_clock, time_cpu, time_user, time_system, memory_peak_resident, ' // &
           'cpu_cycles, instructions, cache_references, cache_misses, branch_misses'
  end function expected_metrics_text

  subroutine parse_metrics_selection(text, selection, status, message)
    character(len=*), intent(in) :: text
    type(metric_selection_t), allocatable, intent(inout) :: selection(:)
    integer, intent(out) :: status
    character(len=:), allocatable, intent(out) :: message

    character(len=len(text)) :: trimmed
    character(len=:), allocatable :: element, element_name, unit_text
    character(len=:), allocatable :: unit_display, unit_symbol
    type(metric_selection_t), allocatable :: chosen(:)
    real(real64) :: unit_scale
    integer :: n, i, start, count, metric, j, colon
    logical :: unit_valid

    if (allocated(selection)) deallocate(selection)
    allocate(selection(0))
    status = 0
    message = ''
    trimmed = adjustl(text)
    n = len_trim(trimmed)
    if (n == 0) then
       status = 1
       message = "Unknown metric ''. Expected one of: " // expected_metrics_text()
       return
    end if

    if (trimmed(1:n) == 'default') then
       deallocate(selection)
       allocate(selection(2))
       call set_selection_item(selection(1), metric_wall_clock, .false., '', 1.0_real64)
       call set_selection_item(selection(2), metric_memory_peak_resident, .false., '', 1.0_real64)
       status = 0
       return
    else if (trimmed(1:n) == 'time') then
       deallocate(selection)
       allocate(selection(4))
       call set_selection_item(selection(1), metric_wall_clock, .false., '', 1.0_real64)
       call set_selection_item(selection(2), metric_cpu, .false., '', 1.0_real64)
       call set_selection_item(selection(3), metric_user, .false., '', 1.0_real64)
       call set_selection_item(selection(4), metric_system, .false., '', 1.0_real64)
       status = 0
       return
    else if (trimmed(1:n) == 'all') then
       deallocate(selection)
       allocate(selection(metric_count))
       call set_selection_item(selection(1), metric_wall_clock, .false., '', 1.0_real64)
       call set_selection_item(selection(2), metric_cpu, .false., '', 1.0_real64)
       call set_selection_item(selection(3), metric_user, .false., '', 1.0_real64)
       call set_selection_item(selection(4), metric_system, .false., '', 1.0_real64)
       call set_selection_item(selection(5), metric_memory_peak_resident, .false., '', 1.0_real64)
       call set_selection_item(selection(6), metric_cpu_cycles, .false., '', 1.0_real64)
       call set_selection_item(selection(7), metric_instructions, .false., '', 1.0_real64)
       call set_selection_item(selection(8), metric_cache_references, .false., '', 1.0_real64)
       call set_selection_item(selection(9), metric_cache_misses, .false., '', 1.0_real64)
       call set_selection_item(selection(10), metric_branch_misses, .false., '', 1.0_real64)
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
       selection(j)%metric = chosen(j)%metric
       selection(j)%scale = chosen(j)%scale
       if (allocated(chosen(j)%unit_symbol)) then
          allocate(character(len=len(chosen(j)%unit_symbol)) :: selection(j)%unit_symbol)
          selection(j)%unit_symbol = chosen(j)%unit_symbol
       end if
    end do
    status = 0

  contains

    subroutine set_selection_item(target, selected_metric, has_unit, symbol, scale)
      type(metric_selection_t), intent(inout) :: target
      integer, intent(in) :: selected_metric
      logical, intent(in) :: has_unit
      character(len=*), intent(in) :: symbol
      real(real64), intent(in) :: scale

      target%metric = selected_metric
      target%scale = scale
      if (allocated(target%unit_symbol)) deallocate(target%unit_symbol)
      if (has_unit) then
         allocate(character(len=len(symbol)) :: target%unit_symbol)
         target%unit_symbol = symbol
      end if
    end subroutine set_selection_item

    subroutine consume_element(first, last)
      integer, intent(in) :: first, last
      integer :: k

      if (first > last) then
         element = ''
      else
         element = trimmed(first:last)
      end if
      colon = index(element, ':')
      if (colon > 0) then
         element_name = element(1:colon - 1)
         unit_text = element(colon + 1:)
      else
         element_name = element
         unit_text = ''
      end if
      metric = metric_from_name(element_name)
      if (metric == 0) then
         status = 1
         message = "Unknown metric '" // element_name // "'. Expected one of: " // &
                   expected_metrics_text()
         return
      end if
      do k = 1, count
         if (chosen(k)%metric == metric) then
            status = 1
            message = "Metric '" // element_name // "' was selected more than once"
            return
         end if
      end do
      unit_scale = 1.0_real64
      unit_symbol = ''
      unit_valid = .false.
      if (colon > 0) then
         call parse_metric_unit(metric, unit_text, unit_symbol, unit_scale, unit_valid)
         if (.not. unit_valid) then
            status = 1
            if (unit_text == 'us') then
               unit_display = micro_unit()
            else
               unit_display = unit_text
            end if
            message = "Unit '" // unit_display // "' is not valid for metric '" // &
                 element_name // "'. Expected one of: " // &
                 metric_unit_expected_text(metric)
            return
         end if
      end if
      count = count + 1
      call set_selection_item(chosen(count), metric, colon > 0, unit_symbol, unit_scale)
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

  pure function integer_to_text_default(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text

    text = integer_to_text_int64(int(value, int64))
  end function integer_to_text_default

  pure function integer_to_text_int64(value) result(text)
    integer(int64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function integer_to_text_int64

  pure function is_zero(value) result(z)
    real(real64), intent(in) :: value
    logical :: z
    z = abs(value) < tiny(1.0_real64)
  end function is_zero

  pure function is_exact_zero(value) result(z)
    real(real64), intent(in) :: value
    logical :: z
    z = (.not. ieee_is_nan(value)) .and. &
        .not. (value > 0.0_real64 .or. value < 0.0_real64)
  end function is_exact_zero

  pure function metric_unit_scale(symbol) result(scale)
    character(len=*), intent(in) :: symbol
    real(real64) :: scale

    if (symbol == 's') then
       scale = 1.0_real64
    else if (symbol == 'ns') then
       scale = scale_ns
    else if (symbol == 'us' .or. symbol == micro_unit()) then
       scale = scale_us
    else if (symbol == 'ms') then
       scale = scale_ms
    else if (symbol == 'min') then
       scale = 60.0_real64
    else if (symbol == 'h') then
       scale = 3600.0_real64
    else if (symbol == 'kB') then
       scale = scale_kb
    else if (symbol == 'MB') then
       scale = scale_mb
    else if (symbol == 'GB') then
       scale = scale_gb
    else if (symbol == 'TB') then
       scale = scale_tb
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

  pure function metric_unit_scale_for(metric, symbol) result(scale)
    integer, intent(in) :: metric
    character(len=*), intent(in) :: symbol
    real(real64) :: scale

    if (metric_is_counter(metric)) then
       if (symbol == 'k') then
          scale = scale_kb
       else if (symbol == 'M') then
          scale = scale_mb
       else if (symbol == 'B') then
          scale = scale_gb
       else
          scale = 1.0_real64
       end if
    else
       scale = metric_unit_scale(symbol)
    end if
  end function metric_unit_scale_for

  pure subroutine select_metric_unit(metric, mean_value, symbol)
    integer, intent(in) :: metric
    real(real64), intent(in) :: mean_value
    character(len=:), allocatable, intent(out) :: symbol
    real(real64) :: magnitude

    if (is_zero(mean_value)) then
       if (metric_is_memory(metric)) then
          symbol = 'B'
       else if (metric_is_counter(metric)) then
          symbol = 'count'
       else
          symbol = 's'
       end if
       return
    end if
    magnitude = abs(mean_value)
    if (metric_is_counter(metric)) then
       if (magnitude >= scale_gb) then
          symbol = 'B'
       else if (magnitude >= scale_mb) then
          symbol = 'M'
       else if (magnitude >= scale_kb) then
          symbol = 'k'
       else
          symbol = 'count'
       end if
       return
    end if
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

  pure function format_fixed(value, precision) result(text)
    real(real64), intent(in) :: value
    integer, intent(in) :: precision
    character(len=:), allocatable :: text
    character(len=64) :: buffer

    select case (precision)
    case (6)
       write(buffer, '(F0.6)') value
    case (3)
       write(buffer, '(F0.3)') value
    case default
       write(buffer, '(F0.1)') value
    end select
    text = normalize_fixed(buffer)
  end function format_fixed

  pure function format_metric_value(metric, value, symbol) result(text)
    integer, intent(in) :: metric
    real(real64), intent(in) :: value
    character(len=*), intent(in) :: symbol
    character(len=:), allocatable :: text
    real(real64) :: scale
    integer :: precision

    scale = metric_unit_scale_for(metric, symbol)
    precision = merge(3, 1, symbol == 's')
    text = format_fixed(value / scale, precision)
  end function format_metric_value

  pure function format_change_value(current_mean, baseline_mean) result(text)
    real(real64), intent(in) :: current_mean, baseline_mean
    character(len=:), allocatable :: text
    character(len=64) :: buffer
    real(real64) :: change

    if (is_exact_zero(baseline_mean)) then
       text = 'N/A'
       return
    end if
    change = 100.0_real64 * (current_mean / baseline_mean - 1.0_real64)
    if (ieee_is_nan(change)) then
       text = 'NaN%'
       return
    end if
    if (.not. ieee_is_finite(change)) then
       if (change > 0.0_real64) then
          text = '+inf%'
       else
          text = '-inf%'
       end if
       return
    end if
    write(buffer, '(SP,F0.1)') change
    text = normalize_fixed(trim(buffer)) // '%'
    if (text == '+0.0%' .or. text == '-0.0%') text = '0.0%'
  end function format_change_value

  pure function format_factor_value(current_mean, baseline_mean, metric) result(text)
    real(real64), intent(in) :: current_mean, baseline_mean
    integer, intent(in) :: metric
    character(len=:), allocatable :: text
    character(len=:), allocatable :: factor_text
    real(real64) :: factor
    logical :: decrease

    text = ''
    if (.not. (baseline_mean > 0.0_real64)) return
    if (.not. (current_mean >= 1.3_real64 * baseline_mean .or. &
               current_mean <= 0.7_real64 * baseline_mean)) return
    decrease = current_mean < baseline_mean
    if (is_exact_zero(current_mean)) then
       factor_text = char(226) // char(136) // char(158)
    else
       if (decrease) then
          factor = baseline_mean / current_mean
       else
          factor = current_mean / baseline_mean
       end if
       if (.not. ieee_is_finite(factor) .and. .not. ieee_is_nan(factor)) then
          factor_text = char(226) // char(136) // char(158)
       else
          factor_text = format_fixed(factor, 1)
       end if
    end if
    text = '(' // factor_text // 'x ' // metric_direction(metric, decrease) // ')'
  end function format_factor_value

end module metrics_mod
