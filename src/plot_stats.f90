module plot_stats_mod
  use, intrinsic :: iso_fortran_env, only: real64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite, ieee_is_nan
  use statistics_mod, only: stats_mean => mean, stats_median => median, &
                            stats_stddev => sample_stddev, &
                            stats_min => minimum_value, &
                            stats_max => maximum_value, &
                            stats_mean_ci95 => mean_ci95, &
                            stats_cohens_d => cohens_d
  use outliers_mod, only: stats_count_outliers => count_outliers
  implicit none
  private

  public :: summary_stats_t, welch_result_t, compute_summary, welch_t_test, &
            student_t_two_sided_p, regularized_incomplete_beta, &
            cohens_d_effect, beta_continued_fraction_max_iterations, &
            is_time_metric, convert_time_value, &
            moving_average_width_min, moving_average_width_max, &
            default_moving_average_width, compute_moving_average, &
            percentiles_t, compute_percentiles, &
            whisker_t, compute_whisker, stable_median_order, &
            histogram_lower_bound_valid, histogram_upper_bound_valid, &
            histogram_range_valid, &
            comparison_data_t, &
            comparison_label_t, comparison_bar_width, comparison_svg_y, &
            split_label_list, label_item_t, label_list_ok, label_list_empty, &
            label_list_empty_element, label_list_duplicate, &
            parametrized_point_t, parametrized_file_t, &
            parametrized_data_t, parametrized_terminal_column, &
            parametrized_svg_x, parametrized_svg_y, &
            parametrized_file_label, file_basename, &
            reference_metric_count, reference_metric_info, &
            reference_metric_axis_label, reference_metric_scale, &
            reference_metric_scale_values

  integer, parameter :: reference_metric_count = 10
  integer, parameter :: label_list_ok = 0
  integer, parameter :: label_list_empty = 1
  integer, parameter :: label_list_empty_element = 2
  integer, parameter :: label_list_duplicate = 3
  integer, parameter :: moving_average_width_min = 1
  integer, parameter :: moving_average_width_max = 10000
  integer, parameter :: beta_continued_fraction_max_iterations = 400
  real(real64), parameter :: beta_cf_eps = 1.0e-15_real64
  real(real64), parameter :: beta_cf_tiny = 1.0e-300_real64

  type :: summary_stats_t
    integer :: count = 0
    real(real64) :: mean = 0.0_real64
    real(real64) :: stddev = 0.0_real64
    real(real64) :: median = 0.0_real64
    real(real64) :: minimum = 0.0_real64
    real(real64) :: maximum = 0.0_real64
    real(real64) :: ci_lower = 0.0_real64
    real(real64) :: ci_upper = 0.0_real64
    logical :: ci_valid = .false.
    integer :: outliers = 0
  end type summary_stats_t

  type :: welch_result_t
    logical :: valid = .false.
    real(real64) :: t = 0.0_real64
    real(real64) :: df = 0.0_real64
    real(real64) :: p = 0.0_real64
  end type welch_result_t

  type :: percentiles_t
    integer :: sample_count = 0
    real(real64) :: p05 = 0.0_real64
    real(real64) :: p25 = 0.0_real64
    real(real64) :: p75 = 0.0_real64
    real(real64) :: p95 = 0.0_real64
    real(real64) :: iqr = 0.0_real64
  end type percentiles_t

  type :: whisker_t
    integer :: sample_count = 0
    integer :: flier_count = 0
    real(real64) :: minimum = 0.0_real64
    real(real64) :: q1 = 0.0_real64
    real(real64) :: median = 0.0_real64
    real(real64) :: q3 = 0.0_real64
    real(real64) :: maximum = 0.0_real64
    real(real64) :: iqr = 0.0_real64
    real(real64) :: lower_fence = 0.0_real64
    real(real64) :: upper_fence = 0.0_real64
    real(real64) :: whisker_low = 0.0_real64
    real(real64) :: whisker_high = 0.0_real64
    real(real64), allocatable :: fliers(:)
  end type whisker_t

  type :: comparison_label_t
    character(len=:), allocatable :: text
  end type comparison_label_t

  type :: label_item_t
    character(len=:), allocatable :: value
  end type label_item_t

  type :: comparison_data_t
    character(len=:), allocatable :: metric
    integer :: command_count = 0
    integer :: file_count = 0
    type(comparison_label_t), allocatable :: commands(:)
    type(comparison_label_t), allocatable :: paths(:)
    type(comparison_label_t), allocatable :: svg_paths(:)
    real(real64), allocatable :: means(:,:)
    real(real64) :: global_min_mean = 0.0_real64
    real(real64) :: global_max_mean = 0.0_real64
  end type comparison_data_t

  type :: parametrized_point_t
    character(len=:), allocatable :: command
    real(real64) :: parameter = 0.0_real64
    real(real64) :: mean = 0.0_real64
    real(real64) :: stddev = 0.0_real64
  end type parametrized_point_t

  type :: parametrized_file_t
    character(len=:), allocatable :: path
    character(len=:), allocatable :: svg_label
    type(parametrized_point_t), allocatable :: points(:)
  end type parametrized_file_t

  type :: parametrized_data_t
    character(len=:), allocatable :: metric
    character(len=:), allocatable :: parameter_name
    integer :: file_count = 0
    integer :: point_count = 0
    type(parametrized_file_t), allocatable :: files(:)
    real(real64) :: x_min = 0.0_real64
    real(real64) :: x_max = 0.0_real64
    real(real64) :: y_min = 0.0_real64
    real(real64) :: y_max = 0.0_real64
  end type parametrized_data_t

contains

  pure subroutine compute_summary(values, stats)
    real(real64), intent(in) :: values(:)
    type(summary_stats_t), intent(out) :: stats
    real(real64) :: lower, upper
    logical :: valid
    integer :: n

    n = size(values)
    stats = summary_stats_t()
    if (n < 1) return
    stats%count = n
    stats%mean = stats_mean(values)
    stats%stddev = stats_stddev(values)
    stats%median = stats_median(values)
    stats%minimum = stats_min(values)
    stats%maximum = stats_max(values)
    call stats_mean_ci95(values, lower, upper, valid)
    stats%ci_lower = lower
    stats%ci_upper = upper
    stats%ci_valid = valid
    stats%outliers = stats_count_outliers(values)
  end subroutine compute_summary

  pure subroutine reference_metric_info(name, found, label, unit, scale)
    character(len=*), intent(in) :: name
    logical, intent(out) :: found
    character(len=:), allocatable, intent(out) :: label, unit
    real(real64), intent(out) :: scale

    found = .false.
    label = ''
    unit = ''
    scale = 1.0_real64
    if (len(name) == 15 .and. name == 'time_wall_clock') then
       found = .true.
       label = 'Wall-clock time'
       unit = 's'
    else if (len(name) == 8 .and. name == 'time_cpu') then
       found = .true.
       label = 'Total CPU time'
       unit = 's'
    else if (len(name) == 9 .and. name == 'time_user') then
       found = .true.
       label = 'User CPU time'
       unit = 's'
    else if (len(name) == 11 .and. name == 'time_system') then
       found = .true.
       label = 'System CPU time'
       unit = 's'
    else if (len(name) == 20 .and. name == 'memory_peak_resident') then
       found = .true.
       label = 'Peak resident memory'
       unit = 'MiB'
       scale = 1024.0_real64 ** 2
    else if (len(name) == 10 .and. name == 'cpu_cycles') then
       found = .true.
       label = 'CPU cycles'
    else if (len(name) == 12 .and. name == 'instructions') then
       found = .true.
       label = 'Completed CPU instructions'
    else if (len(name) == 16 .and. name == 'cache_references') then
       found = .true.
       label = 'Cache references'
    else if (len(name) == 12 .and. name == 'cache_misses') then
       found = .true.
       label = 'Cache misses'
    else if (len(name) == 13 .and. name == 'branch_misses') then
       found = .true.
       label = 'Mispredicted branches'
    end if
  end subroutine reference_metric_info

  pure subroutine reference_metric_axis_label(name, found, axis_label)
    character(len=*), intent(in) :: name
    logical, intent(out) :: found
    character(len=:), allocatable, intent(out) :: axis_label
    character(len=:), allocatable :: label, unit
    real(real64) :: scale

    call reference_metric_info(name, found, label, unit, scale)
    if (.not. found) then
       axis_label = ''
       return
    end if
    if (len(unit) > 0) then
       axis_label = label // ' [' // unit // ']'
    else
       axis_label = label
    end if
  end subroutine reference_metric_axis_label

  pure subroutine reference_metric_scale(name, found, scale)
    character(len=*), intent(in) :: name
    logical, intent(out) :: found
    real(real64), intent(out) :: scale
    character(len=:), allocatable :: label, unit

    call reference_metric_info(name, found, label, unit, scale)
  end subroutine reference_metric_scale

  pure subroutine reference_metric_scale_values(name, found, values)
    character(len=*), intent(in) :: name
    logical, intent(out) :: found
    real(real64), intent(inout) :: values(:)
    real(real64) :: scale

    call reference_metric_scale(name, found, scale)
    if (.not. found) return
    values = values / scale
  end subroutine reference_metric_scale_values

  pure function is_time_metric(metric) result(is_time)
    character(len=*), intent(in) :: metric
    logical :: is_time

    is_time = .false.
    if (len(metric) >= 5) then
       is_time = metric(1:5) == 'time_'
    end if
  end function is_time_metric

  pure function convert_time_value(value, milliseconds) result(converted)
    real(real64), intent(in) :: value
    logical, intent(in) :: milliseconds
    real(real64) :: converted

    if (milliseconds) then
       converted = value * 1000.0_real64
    else
       converted = value
    end if
  end function convert_time_value

  pure function default_moving_average_width(sample_count) result(width)
    integer, intent(in) :: sample_count
    integer :: width

    width = max(moving_average_width_min, sample_count / 5)
  end function default_moving_average_width

  pure subroutine compute_moving_average(values, width, average)
    real(real64), intent(in) :: values(:)
    integer, intent(in) :: width
    real(real64), allocatable, intent(out) :: average(:)
    integer :: n, i, k, source_index, effective_width
    real(real64) :: total

    n = size(values)
    allocate(average(n))
    if (n < 1) return
    effective_width = width
    if (effective_width < moving_average_width_min) then
       effective_width = moving_average_width_min
    end if
    do i = 1, n
       total = 0.0_real64
       do k = 0, effective_width - 1
          source_index = i + k - effective_width / 2
          if (source_index < 1) source_index = 1
          if (source_index > n) source_index = n
          total = total + values(source_index)
       end do
       average(i) = total / real(effective_width, real64)
    end do
  end subroutine compute_moving_average

  pure subroutine compute_percentiles(values, result)
    real(real64), intent(in) :: values(:)
    type(percentiles_t), intent(out) :: result
    real(real64), allocatable :: sorted(:)
    integer :: n

    result = percentiles_t()
    n = size(values)
    if (n < 1) return
    result%sample_count = n
    allocate(sorted(n))
    sorted = values
    call sort_ascending_real(sorted)
    call type7_quantile(sorted, 0.05_real64, result%p05)
    call type7_quantile(sorted, 0.25_real64, result%p25)
    call type7_quantile(sorted, 0.75_real64, result%p75)
    call type7_quantile(sorted, 0.95_real64, result%p95)
    result%iqr = result%p75 - result%p25
  end subroutine compute_percentiles

  pure subroutine compute_whisker(values, whisk)
    real(real64), intent(in) :: values(:)
    type(whisker_t), intent(out) :: whisk
    real(real64), allocatable :: sorted(:)
    integer :: n, i, j, count

    whisk = whisker_t()
    n = size(values)
    if (n < 1) return
    whisk%sample_count = n
    allocate(sorted(n))
    sorted = values
    call sort_ascending_real(sorted)
    whisk%minimum = sorted(1)
    whisk%maximum = sorted(n)
    call type7_quantile(sorted, 0.25_real64, whisk%q1)
    call type7_quantile(sorted, 0.5_real64, whisk%median)
    call type7_quantile(sorted, 0.75_real64, whisk%q3)
    whisk%iqr = whisk%q3 - whisk%q1
    whisk%lower_fence = whisk%q1 - 1.5_real64 * whisk%iqr
    whisk%upper_fence = whisk%q3 + 1.5_real64 * whisk%iqr
    whisk%whisker_low = sorted(n)
    do i = 1, n
       if (sorted(i) >= whisk%lower_fence) then
          whisk%whisker_low = sorted(i)
          exit
       end if
    end do
    whisk%whisker_high = sorted(1)
    do i = n, 1, -1
       if (sorted(i) <= whisk%upper_fence) then
          whisk%whisker_high = sorted(i)
          exit
       end if
    end do
    count = 0
    do i = 1, n
       if (sorted(i) < whisk%lower_fence .or. &
           sorted(i) > whisk%upper_fence) then
          count = count + 1
       end if
    end do
    whisk%flier_count = count
    allocate(whisk%fliers(count))
    j = 0
    do i = 1, n
       if (sorted(i) < whisk%lower_fence .or. &
           sorted(i) > whisk%upper_fence) then
          j = j + 1
          whisk%fliers(j) = sorted(i)
       end if
    end do
  end subroutine compute_whisker

  pure subroutine type7_quantile(sorted, p, q)
    real(real64), intent(in) :: sorted(:), p
    real(real64), intent(out) :: q
    integer :: n, k
    real(real64) :: h, fraction

    n = size(sorted)
    if (n < 1) then
       q = 0.0_real64
       return
    end if
    h = 1.0_real64 + real(n - 1, real64) * p
    k = int(floor(h))
    fraction = h - real(k, real64)
    if (k >= n) then
       q = sorted(n)
    else
       q = sorted(k) + fraction * (sorted(k + 1) - sorted(k))
    end if
  end subroutine type7_quantile

  pure subroutine sort_ascending_real(values)
    real(real64), intent(inout) :: values(:)
    integer :: n, i, end_index
    real(real64) :: temp

    n = size(values)
    if (n < 2) return
    do i = n / 2, 1, -1
       call sift_down(values, i, n)
    end do
    do end_index = n, 2, -1
       temp = values(1)
       values(1) = values(end_index)
       values(end_index) = temp
       call sift_down(values, 1, end_index - 1)
    end do
  end subroutine sort_ascending_real

  pure subroutine sift_down(values, start, finish)
    real(real64), intent(inout) :: values(:)
    integer, intent(in) :: start, finish
    integer :: root, child
    real(real64) :: temp

    root = start
    do while (2 * root <= finish)
       child = 2 * root
       if (child < finish) then
          if (values(child) < values(child + 1)) child = child + 1
       end if
       if (values(root) < values(child)) then
          temp = values(root)
          values(root) = values(child)
          values(child) = temp
          root = child
       else
          exit
       end if
    end do
  end subroutine sift_down

  pure subroutine cohens_d_effect(sample, reference, d, valid)
    real(real64), intent(in) :: sample(:), reference(:)
    real(real64), intent(out) :: d
    logical, intent(out) :: valid

    call stats_cohens_d(sample, reference, d, valid)
  end subroutine cohens_d_effect

  pure subroutine welch_t_test(sample, reference, result)
    real(real64), intent(in) :: sample(:), reference(:)
    type(welch_result_t), intent(out) :: result
    integer :: n1, n2
    real(real64) :: m1, m2, s1, s2, v1, v2, se2, denom, t_value
    real(real64) :: df_value, p_value
    logical :: p_valid

    result = welch_result_t()
    n1 = size(sample)
    n2 = size(reference)
    if (n1 < 2 .or. n2 < 2) return
    m1 = stats_mean(sample)
    m2 = stats_mean(reference)
    s1 = stats_stddev(sample)
    s2 = stats_stddev(reference)
    if (.not. (ieee_is_finite(s1) .and. ieee_is_finite(s2))) return
    v1 = s1 * s1 / real(n1, real64)
    v2 = s2 * s2 / real(n2, real64)
    se2 = v1 + v2
    if (.not. ieee_is_finite(se2)) return
    if (.not. (se2 > 0.0_real64)) return
    t_value = (m1 - m2) / sqrt(se2)
    if (.not. ieee_is_finite(t_value)) return
    denom = v1 * v1 / real(n1 - 1, real64) + &
            v2 * v2 / real(n2 - 1, real64)
    if (.not. ieee_is_finite(denom)) return
    if (.not. (denom > 0.0_real64)) return
    df_value = se2 * se2 / denom
    if (.not. ieee_is_finite(df_value)) return
    if (.not. (df_value > 0.0_real64)) return
    call student_t_two_sided_p(t_value, df_value, p_valid, p_value)
    if (.not. p_valid) return
    result%valid = .true.
    result%t = t_value
    result%df = df_value
    result%p = p_value
  end subroutine welch_t_test

  pure subroutine student_t_two_sided_p(t_value, df, valid, p_value)
    real(real64), intent(in) :: t_value, df
    logical, intent(out) :: valid
    real(real64), intent(out) :: p_value
    real(real64) :: at, q, x, beta_value

    valid = .false.
    p_value = 0.0_real64
    if (.not. ieee_is_finite(df)) return
    if (.not. (df > 0.0_real64)) return
    if (ieee_is_nan(t_value)) return
    if (.not. ieee_is_finite(t_value)) then
       p_value = 0.0_real64
       valid = .true.
       return
    end if
    at = abs(t_value)
    if (.not. (at > 0.0_real64)) then
       p_value = 1.0_real64
       valid = .true.
       return
    end if
    q = at / sqrt(df)
    if (.not. ieee_is_finite(q)) then
       x = 0.0_real64
    else if (q > 1.0e150_real64) then
       x = 0.0_real64
    else
       x = 1.0_real64 / (1.0_real64 + q * q)
    end if
    if (.not. (x > 0.0_real64)) then
       p_value = 0.0_real64
       valid = .true.
       return
    end if
    beta_value = regularized_incomplete_beta(x, 0.5_real64 * df, 0.5_real64)
    if (.not. ieee_is_finite(beta_value)) return
    if (beta_value < 0.0_real64) beta_value = 0.0_real64
    if (beta_value > 1.0_real64) beta_value = 1.0_real64
    p_value = beta_value
    valid = .true.
  end subroutine student_t_two_sided_p

  pure function regularized_incomplete_beta(x, a, b) result(res)
    real(real64), intent(in) :: x, a, b
    real(real64) :: res, log_bt, bt

    if (.not. (x > 0.0_real64)) then
       res = 0.0_real64
       return
    end if
    if (x >= 1.0_real64) then
       res = 1.0_real64
       return
    end if
    if (.not. (a > 0.0_real64 .and. b > 0.0_real64)) then
       res = 0.0_real64
       return
    end if
    log_bt = log_gamma(a + b) - log_gamma(a) - log_gamma(b) + &
             a * log(x) + b * log(1.0_real64 - x)
    bt = exp(log_bt)
    if (x < (a + 1.0_real64) / (a + b + 2.0_real64)) then
       res = bt * beta_continued_fraction(a, b, x) / a
    else
       res = 1.0_real64 - bt * beta_continued_fraction(b, a, 1.0_real64 - x) / b
    end if
    if (res < 0.0_real64) res = 0.0_real64
    if (res > 1.0_real64) res = 1.0_real64
  end function regularized_incomplete_beta

  pure function beta_continued_fraction(a, b, x) result(res)
    real(real64), intent(in) :: a, b, x
    real(real64) :: res
    real(real64) :: qab, qap, qam, c, d, h, aa, del, m_real, m2_real
    integer :: m

    qab = a + b
    qap = a + 1.0_real64
    qam = a - 1.0_real64
    c = 1.0_real64
    d = 1.0_real64 - qab * x / qap
    if (abs(d) < beta_cf_tiny) d = beta_cf_tiny
    d = 1.0_real64 / d
    h = d
    do m = 1, beta_continued_fraction_max_iterations
       m_real = real(m, real64)
       m2_real = real(2 * m, real64)
       aa = m_real * (b - m_real) * x / &
            ((qam + m2_real) * (a + m2_real))
       d = 1.0_real64 + aa * d
       if (abs(d) < beta_cf_tiny) d = beta_cf_tiny
       c = 1.0_real64 + aa / c
       if (abs(c) < beta_cf_tiny) c = beta_cf_tiny
       d = 1.0_real64 / d
       h = h * d * c
       aa = -(a + m_real) * (qab + m_real) * x / &
            ((a + m2_real) * (qap + m2_real))
       d = 1.0_real64 + aa * d
       if (abs(d) < beta_cf_tiny) d = beta_cf_tiny
       c = 1.0_real64 + aa / c
       if (abs(c) < beta_cf_tiny) c = beta_cf_tiny
       d = 1.0_real64 / d
       del = d * c
       h = h * del
       if (abs(del - 1.0_real64) <= beta_cf_eps) exit
    end do
    res = h
  end function beta_continued_fraction

  pure subroutine split_label_list(token, values, status, duplicate_index, &
                                   duplicate_value)
    character(len=*), intent(in) :: token
    type(label_item_t), allocatable, intent(out) :: values(:)
    integer, intent(out) :: status, duplicate_index
    character(len=:), allocatable, intent(out) :: duplicate_value
    integer :: count, pos, start, k, j

    status = label_list_ok
    duplicate_index = 0
    duplicate_value = ''
    if (len(token) == 0) then
       status = label_list_empty
       return
    end if
    count = 1
    do pos = 1, len(token)
       if (token(pos:pos) == ',') count = count + 1
    end do
    allocate(values(count))
    start = 1
    k = 0
    do pos = 1, len(token)
       if (token(pos:pos) /= ',') cycle
       k = k + 1
       if (pos == start) then
          status = label_list_empty_element
          return
       end if
       values(k)%value = token(start:pos - 1)
       do j = 1, k - 1
          if (values(j)%value == values(k)%value) then
             status = label_list_duplicate
             duplicate_index = k
             duplicate_value = values(k)%value
             return
          end if
       end do
       start = pos + 1
    end do
    k = k + 1
    if (len(token) + 1 == start) then
       status = label_list_empty_element
       return
    end if
    values(k)%value = token(start:len(token))
    do j = 1, k - 1
       if (values(j)%value == values(k)%value) then
          status = label_list_duplicate
          duplicate_index = k
          duplicate_value = values(k)%value
          return
       end if
    end do
  end subroutine split_label_list

  pure function comparison_bar_width(mean_value, global_max) result(width)
    real(real64), intent(in) :: mean_value, global_max
    integer :: width
    real(real64) :: scaled

    width = 0
    if (.not. (global_max > 0.0_real64)) return
    if (.not. (mean_value > 0.0_real64)) return
    scaled = mean_value / global_max * 40.0_real64
    width = int(floor(scaled))
    if (width < 1) width = 1
    if (width > 40) width = 40
  end function comparison_bar_width

  pure integer function comparison_svg_y(value, low, span, baseline) result(y)
    real(real64), intent(in) :: value, low, span
    integer, intent(in) :: baseline
    integer :: offset

    if (.not. (span > 0.0_real64)) then
       y = baseline
       return
    end if
    offset = int(floor((value - low) / span * 100.0_real64))
    if (offset < 0) offset = 0
    if (offset > 100) offset = 100
    y = baseline - offset
  end function comparison_svg_y

  pure integer function parametrized_terminal_column(value, minimum, maximum, &
                                                     log_y) result(column)
    real(real64), intent(in) :: value, minimum, maximum
    logical, intent(in), optional :: log_y
    logical :: use_log
    real(real64) :: log_value, log_minimum, log_maximum, log_span

    if (.not. (maximum > minimum)) then
       column = 0
       return
    end if
    use_log = .false.
    if (present(log_y)) use_log = log_y
    if (use_log .and. ieee_is_finite(value) .and. &
        ieee_is_finite(minimum) .and. ieee_is_finite(maximum) .and. &
        value > 0.0_real64 .and. minimum > 0.0_real64 .and. &
        maximum > 0.0_real64) then
       log_minimum = log(minimum)
       log_maximum = log(maximum)
       log_value = log(value)
       log_span = log_maximum - log_minimum
       if (log_span > 0.0_real64 .and. ieee_is_finite(log_value)) then
          column = int(floor((log_value - log_minimum) / log_span * &
                             31.0_real64))
       else
          column = int(floor((value - minimum) / (maximum - minimum) * &
                             31.0_real64))
       end if
    else
       column = int(floor((value - minimum) / (maximum - minimum) * &
                          31.0_real64))
    end if
    if (column < 0) column = 0
    if (column > 31) column = 31
  end function parametrized_terminal_column

  pure integer function parametrized_svg_x(value, minimum, maximum, left, &
                                           width, log_x) result(x)
    real(real64), intent(in) :: value, minimum, maximum
    integer, intent(in) :: left, width
    logical, intent(in), optional :: log_x
    integer :: offset
    logical :: use_log
    real(real64) :: log_value, log_minimum, log_maximum, log_span

    if (.not. (maximum > minimum)) then
       x = left + width / 2
       return
    end if
    use_log = .false.
    if (present(log_x)) use_log = log_x
    if (use_log .and. ieee_is_finite(value) .and. &
        ieee_is_finite(minimum) .and. ieee_is_finite(maximum) .and. &
        value > 0.0_real64 .and. minimum > 0.0_real64 .and. &
        maximum > 0.0_real64) then
       log_minimum = log(minimum)
       log_maximum = log(maximum)
       log_value = log(value)
       log_span = log_maximum - log_minimum
       if (log_span > 0.0_real64 .and. ieee_is_finite(log_value)) then
          offset = int(floor((log_value - log_minimum) / log_span * &
                             real(width, real64)))
       else
          offset = int(floor((value - minimum) / (maximum - minimum) * &
                             real(width, real64)))
       end if
    else
       offset = int(floor((value - minimum) / (maximum - minimum) * &
                          real(width, real64)))
    end if
    if (offset < 0) offset = 0
    if (offset > width) offset = width
    x = left + offset
  end function parametrized_svg_x

  pure integer function parametrized_svg_y(value, minimum, maximum, &
                                           baseline, log_y) result(y)
    real(real64), intent(in) :: value, minimum, maximum
    integer, intent(in) :: baseline
    logical, intent(in), optional :: log_y
    integer :: offset
    logical :: use_log
    real(real64) :: log_value, log_minimum, log_maximum, log_span

    if (.not. (maximum > minimum)) then
       y = baseline - 50
       return
    end if
    use_log = .false.
    if (present(log_y)) use_log = log_y
    if (use_log .and. ieee_is_finite(value) .and. &
        ieee_is_finite(minimum) .and. ieee_is_finite(maximum) .and. &
        value > 0.0_real64 .and. minimum > 0.0_real64 .and. &
        maximum > 0.0_real64) then
       log_minimum = log(minimum)
       log_maximum = log(maximum)
       log_value = log(value)
       log_span = log_maximum - log_minimum
       if (log_span > 0.0_real64 .and. ieee_is_finite(log_value)) then
          offset = int(floor((log_value - log_minimum) / log_span * &
                             100.0_real64))
       else
          offset = int(floor((value - minimum) / (maximum - minimum) * &
                             100.0_real64))
       end if
    else
       offset = int(floor((value - minimum) / (maximum - minimum) * &
                          100.0_real64))
    end if
    if (offset < 0) offset = 0
    if (offset > 100) offset = 100
    y = baseline - offset
  end function parametrized_svg_y

  pure function parametrized_file_label(path, title) result(label)
    character(len=*), intent(in) :: path
    character(len=*), intent(in), optional :: title
    character(len=:), allocatable :: label

    label = path
    if (present(title)) then
       if (len(title) > 0) label = title
    end if
  end function parametrized_file_label

  pure function file_basename(path) result(base)
    character(len=*), intent(in) :: path
    character(len=:), allocatable :: base
    integer :: slash

    if (len(path) == 0) then
       base = ''
       return
    end if
    slash = index(path, '/', back=.true.)
    if (slash > 0 .and. slash < len(path)) then
       base = path(slash + 1:)
    else
       base = path
    end if
  end function file_basename

  pure subroutine stable_median_order(medians, order)
    real(real64), intent(in) :: medians(:)
    integer, allocatable, intent(out) :: order(:)
    integer :: i, j, key

    allocate(order(size(medians)))
    do i = 1, size(medians)
       order(i) = i
    end do
    do i = 2, size(medians)
       key = order(i)
       j = i - 1
       do while (j >= 1)
          if (medians(order(j)) <= medians(key)) exit
          order(j + 1) = order(j)
          j = j - 1
       end do
       order(j + 1) = key
    end do
  end subroutine stable_median_order

  pure logical function histogram_lower_bound_valid(lower_bound, data_max) &
       result(ok)
    real(real64), intent(in) :: lower_bound, data_max

    ok = ieee_is_finite(lower_bound) .and. ieee_is_finite(data_max) .and. &
         data_max > lower_bound
  end function histogram_lower_bound_valid

  pure logical function histogram_upper_bound_valid(upper_bound, data_min) &
       result(ok)
    real(real64), intent(in) :: upper_bound, data_min

    ok = ieee_is_finite(upper_bound) .and. ieee_is_finite(data_min) .and. &
         upper_bound > data_min
  end function histogram_upper_bound_valid

  pure logical function histogram_range_valid(lower_bound, upper_bound) &
       result(ok)
    real(real64), intent(in) :: lower_bound, upper_bound

    ok = ieee_is_finite(lower_bound) .and. ieee_is_finite(upper_bound) .and. &
         upper_bound > lower_bound
  end function histogram_range_valid

end module plot_stats_mod
