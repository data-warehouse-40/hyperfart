module outliers_mod
  use, intrinsic :: iso_fortran_env, only: real64
  use statistics_mod, only: median
  implicit none
  private
  public :: outlier_threshold, modified_zscores, count_outliers, is_initial_outlier

  ! 1.4826 converts the MAD to a standard-deviation estimator; 10.0 is the
  ! number of standard deviations. The score itself omits the 0.6745 factor,
  ! as in hyperfine's src/outlier_detection.rs:11.
  real(real64), parameter :: outlier_threshold = 1.4826_real64 * 10.0_real64

contains

  pure function modified_zscores(xs, precomputed_median) result(zs)
    real(real64), intent(in) :: xs(:)
    real(real64), intent(in), optional :: precomputed_median
    real(real64), allocatable :: zs(:)
    real(real64) :: x_median, mad
    integer :: i, n

    n = size(xs)
    allocate(zs(n))
    if (n == 0) return

    if (present(precomputed_median)) then
       x_median = precomputed_median
    else
       x_median = median(xs)
    end if
    mad = median_absolute_deviation(xs, x_median)

    do i = 1, n
       zs(i) = (xs(i) - x_median) / mad
    end do
  end function modified_zscores

  pure function count_outliers(xs, precomputed_median) result(count)
    real(real64), intent(in) :: xs(:)
    real(real64), intent(in), optional :: precomputed_median
    integer :: count
    real(real64) :: x_median, mad
    integer :: i, n

    count = 0
    n = size(xs)
    if (n == 0) return
    if (present(precomputed_median)) then
       x_median = precomputed_median
    else
       x_median = median(xs)
    end if
    mad = median_absolute_deviation(xs, x_median)
    do i = 1, n
       if (abs((xs(i) - x_median) / mad) > outlier_threshold) count = count + 1
    end do
  end function count_outliers

  pure function is_initial_outlier(xs, precomputed_median) result(flag)
    real(real64), intent(in) :: xs(:)
    real(real64), intent(in), optional :: precomputed_median
    logical :: flag
    real(real64) :: x_median, mad

    flag = .false.
    if (size(xs) == 0) return
    if (present(precomputed_median)) then
       x_median = precomputed_median
    else
       x_median = median(xs)
    end if
    mad = median_absolute_deviation(xs, x_median)
    flag = (xs(1) - x_median) / mad > outlier_threshold
  end function is_initial_outlier

  pure function median_absolute_deviation(xs, x_median) result(mad)
    real(real64), intent(in) :: xs(:), x_median
    real(real64) :: mad
    real(real64), allocatable :: deviations(:)
    integer :: i, n

    n = size(xs)
    allocate(deviations(n))
    do i = 1, n
       deviations(i) = abs(xs(i) - x_median)
    end do
    mad = median(deviations)
    if (.not. (mad > 0.0_real64)) mad = epsilon(1.0_real64)
  end function median_absolute_deviation

end module outliers_mod
