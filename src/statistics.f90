module statistics_mod
  use, intrinsic :: iso_fortran_env, only: real64
  implicit none
  private
  public :: mean, median, sample_stddev, minimum_value, maximum_value, &
            t_critical_95, mean_ci95, cohens_d

contains

  pure function t_critical_95(df) result(t)
    integer, intent(in) :: df
    real(real64) :: t
    real(real64), parameter :: z = 1.959963984540054_real64
    real(real64) :: z3, z5, df_real
    real(real64), parameter :: table(30) = [ &
       12.7062_real64, 4.3027_real64, 3.1824_real64, 2.7764_real64, 2.5706_real64, &
       2.4469_real64, 2.3646_real64, 2.3060_real64, 2.2622_real64, 2.2281_real64, &
       2.2010_real64, 2.1788_real64, 2.1604_real64, 2.1448_real64, 2.1314_real64, &
       2.1199_real64, 2.1098_real64, 2.1009_real64, 2.0930_real64, 2.0860_real64, &
       2.0796_real64, 2.0739_real64, 2.0687_real64, 2.0639_real64, 2.0595_real64, &
       2.0555_real64, 2.0518_real64, 2.0484_real64, 2.0452_real64, 2.0423_real64]

    if (df < 1) then
       t = 0.0_real64
       return
    end if
    if (df <= 30) then
       t = table(df)
       return
    end if
    z3 = z * z * z
    z5 = z3 * z * z
    df_real = real(df, real64)
    t = z + (z3 + z) / (4.0_real64 * df_real) + &
        (5.0_real64 * z5 + 16.0_real64 * z3 + 3.0_real64 * z) / &
        (96.0_real64 * df_real * df_real)
  end function t_critical_95

  pure subroutine mean_ci95(values, lower, upper, valid)
    real(real64), intent(in) :: values(:)
    real(real64), intent(out) :: lower, upper
    logical, intent(out) :: valid
    real(real64) :: m, half
    integer :: n

    n = size(values)
    if (n < 2) then
       valid = .false.
       lower = 0.0_real64
       upper = 0.0_real64
       return
    end if
    m = mean(values)
    half = t_critical_95(n - 1) * sample_stddev(values) / sqrt(real(n, real64))
    lower = m - half
    upper = m + half
    valid = .true.
  end subroutine mean_ci95

  pure subroutine cohens_d(sample, reference, d, valid)
    real(real64), intent(in) :: sample(:), reference(:)
    real(real64), intent(out) :: d
    logical, intent(out) :: valid
    real(real64) :: s1, s2, pooled_variance
    integer :: n1, n2

    d = 0.0_real64
    valid = .false.
    n1 = size(sample)
    n2 = size(reference)
    if (n1 < 2 .or. n2 < 2) return
    s1 = sample_stddev(sample)
    s2 = sample_stddev(reference)
    pooled_variance = (real(n1 - 1, real64) * s1 * s1 + &
                       real(n2 - 1, real64) * s2 * s2) / real(n1 + n2 - 2, real64)
    if (pooled_variance <= 0.0_real64) return
    d = (mean(sample) - mean(reference)) / sqrt(pooled_variance)
    valid = .true.
  end subroutine cohens_d

  pure function mean(values) result(res)
    real(real64), intent(in) :: values(:)
    real(real64) :: res
    real(real64) :: total
    integer :: i

    total = 0.0_real64
    do i = 1, size(values)
       total = total + values(i)
    end do
    res = total / real(size(values), real64)
  end function mean

  pure function median(values) result(res)
    real(real64), intent(in) :: values(:)
    real(real64) :: res
    real(real64), allocatable :: sorted(:)
    integer :: n

    n = size(values)
    allocate(sorted(n))
    sorted = values
    call sort_ascending(sorted)
    if (mod(n, 2) == 0) then
       res = (sorted(n / 2) + sorted(n / 2 + 1)) / 2.0_real64
    else
       res = sorted((n + 1) / 2)
    end if
  end function median

  pure subroutine sort_ascending(values)
    real(real64), intent(inout) :: values(:)
    real(real64), allocatable :: work(:)
    integer :: n, width, left, mid, right, i, j, k

    n = size(values)
    if (n < 2) return
    allocate(work(n))
    width = 1
    do while (width < n)
       left = 1
       do while (left <= n)
          mid = min(left + width - 1, n)
          right = min(left + 2 * width - 1, n)
          i = left
          j = mid + 1
          k = left
          do while (i <= mid .and. j <= right)
             if (values(i) <= values(j)) then
                work(k) = values(i)
                i = i + 1
             else
                work(k) = values(j)
                j = j + 1
             end if
             k = k + 1
          end do
          do while (i <= mid)
             work(k) = values(i)
             i = i + 1
             k = k + 1
          end do
          do while (j <= right)
             work(k) = values(j)
             j = j + 1
             k = k + 1
          end do
          left = left + 2 * width
       end do
       values = work
       width = width * 2
    end do
  end subroutine sort_ascending

  pure function sample_stddev(values) result(res)
    real(real64), intent(in) :: values(:)
    real(real64) :: res
    real(real64) :: m, deviation, sum_sq
    integer :: i, n

    n = size(values)
    if (n <= 1) then
       res = 0.0_real64
       return
    end if
    m = mean(values)
    sum_sq = 0.0_real64
    do i = 1, n
       deviation = values(i) - m
       sum_sq = sum_sq + deviation * deviation
    end do
    res = sqrt(sum_sq / real(n - 1, real64))
  end function sample_stddev

  pure function minimum_value(values) result(res)
    real(real64), intent(in) :: values(:)
    real(real64) :: res
    integer :: i

    res = values(1)
    do i = 2, size(values)
       if (values(i) < res) res = values(i)
    end do
  end function minimum_value

  pure function maximum_value(values) result(res)
    real(real64), intent(in) :: values(:)
    real(real64) :: res
    integer :: i

    res = values(1)
    do i = 2, size(values)
       if (values(i) > res) res = values(i)
    end do
  end function maximum_value

end module statistics_mod
