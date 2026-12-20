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

  pure function modified_zscores(xs) result(zs)
    real(real64), intent(in) :: xs(:)
    real(real64), allocatable :: zs(:)
    real(real64), allocatable :: deviations(:)
    real(real64) :: x_median, mad
    integer :: i, n

    n = size(xs)
    allocate(zs(n))
    if (n == 0) return

    x_median = median(xs)
    allocate(deviations(n))
    do i = 1, n
       deviations(i) = abs(xs(i) - x_median)
    end do
    mad = median(deviations)
    if (.not. (mad > 0.0_real64)) mad = epsilon(1.0_real64)

    do i = 1, n
       zs(i) = (xs(i) - x_median) / mad
    end do
  end function modified_zscores

  pure function count_outliers(xs) result(count)
    real(real64), intent(in) :: xs(:)
    integer :: count
    real(real64), allocatable :: zs(:)
    integer :: i

    count = 0
    if (size(xs) == 0) return
    zs = modified_zscores(xs)
    do i = 1, size(zs)
       if (abs(zs(i)) > outlier_threshold) count = count + 1
    end do
  end function count_outliers

  pure function is_initial_outlier(xs) result(flag)
    real(real64), intent(in) :: xs(:)
    logical :: flag
    real(real64), allocatable :: zs(:)

    flag = .false.
    if (size(xs) == 0) return
    zs = modified_zscores(xs)
    flag = zs(1) > outlier_threshold
  end function is_initial_outlier

end module outliers_mod
