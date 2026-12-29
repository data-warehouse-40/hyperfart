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
            moving_average_width_min, moving_average_width_max, &
            default_moving_average_width, compute_moving_average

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

end module plot_stats_mod
