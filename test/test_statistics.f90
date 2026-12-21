program test_statistics
  use, intrinsic :: iso_fortran_env, only: real64, int64, output_unit, error_unit
  use, intrinsic :: ieee_arithmetic, only: ieee_value, ieee_quiet_nan, &
                                          ieee_positive_inf, ieee_negative_inf
  use statistics_mod, only: mean, median, sample_stddev, minimum_value, maximum_value, &
                            t_critical_95, mean_ci95, cohens_d
  use outliers_mod, only: count_outliers, modified_zscores, outlier_threshold, &
                          is_initial_outlier
  implicit none

  real(real64), parameter :: t_table(30) = [ &
     12.7062_real64, 4.3027_real64, 3.1824_real64, 2.7764_real64, 2.5706_real64, &
     2.4469_real64, 2.3646_real64, 2.3060_real64, 2.2622_real64, 2.2281_real64, &
     2.2010_real64, 2.1788_real64, 2.1604_real64, 2.1448_real64, 2.1314_real64, &
     2.1199_real64, 2.1098_real64, 2.1009_real64, 2.0930_real64, 2.0860_real64, &
     2.0796_real64, 2.0739_real64, 2.0687_real64, 2.0639_real64, 2.0595_real64, &
     2.0555_real64, 2.0518_real64, 2.0484_real64, 2.0452_real64, 2.0423_real64]

  integer :: failures, df
  real(real64) :: xs(3), unsorted(3), even_unsorted(4), single(1)
  real(real64) :: empty_values(0)
  real(real64) :: lower, upper, d_value, expected_half, expected_d
  real(real64), allocatable :: sample(:)
  real(real64), allocatable :: large_values(:), reference_sorted(:), large_values_copy(:)
  real(real64), allocatable :: reference_deviations(:)
  real(real64) :: reference_median, reference_mad
  integer(int64) :: seed
  integer :: i, reference_outliers
  logical :: valid
  character(len=32) :: table_label

  failures = 0

  xs = [0.1_real64, 0.2_real64, 0.3_real64]
  call check_close(mean(xs), 0.2_real64, 1.0e-12_real64, 'mean [0.1, 0.2, 0.3] = 0.2')
  call check_close(median(xs), 0.2_real64, 1.0e-12_real64, 'median sorted [0.1, 0.2, 0.3] = 0.2')
  call check_close(sample_stddev(xs), 0.1_real64, 1.0e-12_real64, &
                   'sample stddev [0.1, 0.2, 0.3] = 0.1')

  unsorted = [0.3_real64, 0.1_real64, 0.2_real64]
  call check_close(median(unsorted), 0.2_real64, 1.0e-12_real64, &
                   'median unsorted [0.3, 0.1, 0.2] = 0.2')

  call check_close(median([5.0_real64, 1.0_real64, 3.0_real64]), 3.0_real64, 1.0e-12_real64, &
                   'median odd length unsorted [5, 1, 3] = 3')

  even_unsorted = [4.0_real64, 1.0_real64, 3.0_real64, 2.0_real64]
  call check_close(median(even_unsorted), 2.5_real64, 1.0e-12_real64, &
                   'median even length unsorted [4, 1, 3, 2] = 2.5')
  call check_close(median([1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64]), 2.5_real64, &
                   1.0e-12_real64, 'median even length sorted [1, 2, 3, 4] = 2.5')

  single = [0.7_real64]
  call check_close(mean(single), 0.7_real64, 1.0e-12_real64, 'mean single [0.7] = 0.7')
  call check_close(median(single), 0.7_real64, 1.0e-12_real64, 'median single [0.7] = 0.7')
  call check_close(sample_stddev(single), 0.0_real64, 1.0e-12_real64, &
                   'sample stddev single [0.7] = 0')

  call check_close(sample_stddev([1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64]), &
                   sqrt(5.0_real64 / 3.0_real64), 1.0e-12_real64, &
                   'sample stddev [1, 2, 3, 4] = sqrt(5/3)')
  call check_close(sample_stddev([0.0_real64, 2.0_real64]), sqrt(2.0_real64), &
                   1.0e-12_real64, 'sample stddev [0, 2] = sqrt(2)')

  call check_close(minimum_value([-1.0_real64, 3.0_real64, 0.0_real64]), -1.0_real64, &
                   1.0e-12_real64, 'min [3, -1, 0] = -1')
  call check_close(maximum_value([-1.0_real64, 3.0_real64, 0.0_real64]), 3.0_real64, &
                   1.0e-12_real64, 'max [3, -1, 0] = 3')
  call check_close(minimum_value(single), 0.7_real64, 1.0e-12_real64, 'min single [0.7] = 0.7')
  call check_close(maximum_value(single), 0.7_real64, 1.0e-12_real64, 'max single [0.7] = 0.7')

  call check_close(outlier_threshold, 14.826_real64, 1.0e-12_real64, &
                   'outlier threshold = 1.4826 * 10.0 = 14.826')

  call check_int(count_outliers(empty_values), 0, 'outliers [] = 0')
  call check_int(count_outliers([50.0_real64]), 0, 'outliers [50] = 0')
  call check_int(count_outliers([1000.0_real64, 0.0_real64]), 0, 'outliers [1000, 0] = 0')
  call check_int(count_outliers([-0.2_real64, 0.0_real64, 0.2_real64]), 0, &
                 'outliers [-0.2, 0.0, 0.2] = 0')
  call check_int(count_outliers([-0.2_real64, 0.0_real64, 0.2_real64, 4.0_real64]), 1, &
                 'outliers [-0.2, 0.0, 0.2, 4.0] = 1')
  call check_int(count_outliers([0.5_real64, 0.30_real64, 0.29_real64, 0.31_real64, 0.30_real64]), &
                 1, 'outliers [0.5, 0.30, 0.29, 0.31, 0.30] = 1')

  allocate(sample(10))
  sample = [2.33269488_real64, 1.42195907_real64, -0.57527698_real64, -0.31293437_real64, &
            2.2948158_real64, 0.75813273_real64, -1.0712388_real64, -0.96394741_real64, &
            -1.15897446_real64, 1.10976285_real64]
  call check_int(count_outliers(sample), 0, 'outliers normal sample (10 values) = 0')

  deallocate(sample)
  allocate(sample(12))
  sample(1:10) = [2.33269488_real64, 1.42195907_real64, -0.57527698_real64, -0.31293437_real64, &
                  2.2948158_real64, 0.75813273_real64, -1.0712388_real64, -0.96394741_real64, &
                  -1.15897446_real64, 1.10976285_real64]
  sample(11) = 20.0_real64
  sample(12) = -500.0_real64
  call check_int(count_outliers(sample), 2, 'outliers normal sample + 20.0, -500.0 = 2')

  deallocate(sample)
  allocate(sample(8))
  sample(1:7) = 10.0_real64
  sample(8) = 100.0_real64
  call check_int(count_outliers(sample), 1, 'outliers [10]*7 + [100] = 1')

  deallocate(sample)
  allocate(sample(9))
  sample(1:7) = 10.0_real64
  sample(8:9) = 100.0_real64
  call check_int(count_outliers(sample), 2, 'outliers [10]*7 + [100, 100] = 2')

  call check_true(is_initial_outlier([4.0_real64, 0.0_real64, 0.2_real64, -0.2_real64]), &
                  'initial outlier detects positive first score above threshold')
  call check_true(.not. is_initial_outlier([-0.2_real64, 0.0_real64, 0.2_real64, 4.0_real64]), &
                  'initial outlier ignores negative first score')
  call check_true(.not. is_initial_outlier([0.09_real64, 0.10_real64, 0.14_real64]), &
                  'initial outlier ignores non-outlier first sample')
  call check_true(.not. is_initial_outlier([5.0_real64]), &
                  'initial outlier false for single sample')
  call check_true(is_initial_outlier([10.0_real64, 1.0_real64, 1.0_real64, 1.0_real64]), &
                  'initial outlier true for high first value with zero MAD')

  do df = 1, 30
     write(table_label, '(A,I0)') 't critical table df ', df
     call check_close(t_critical_95(df), t_table(df), 1.0e-12_real64, trim(table_label))
  end do
  call check_close(t_critical_95(30), 2.0423_real64, 1.0e-12_real64, &
                   't critical df 30 = 2.0423')
  call check_close(t_critical_95(40), 2.0211_real64, 1.0e-3_real64, &
                   't critical df 40 Cornish-Fisher = 2.0211')
  call check_close(t_critical_95(60), 2.0003_real64, 1.0e-3_real64, &
                   't critical df 60 Cornish-Fisher = 2.0003')
  call check_close(t_critical_95(120), 1.9799_real64, 1.0e-3_real64, &
                   't critical df 120 Cornish-Fisher = 1.9799')

  call mean_ci95([0.09_real64, 0.10_real64, 0.14_real64], lower, upper, valid)
  expected_half = 4.3027_real64 * 0.026457513110645905_real64 / sqrt(3.0_real64)
  call check_true(valid, 'CI fixture n=3 valid')
  call check_close(lower, 0.11_real64 - expected_half, 1.0e-9_real64, 'CI fixture lower')
  call check_close(upper, 0.11_real64 + expected_half, 1.0e-9_real64, 'CI fixture upper')
  call check_close(0.5_real64 * (lower + upper), 0.11_real64, 1.0e-9_real64, &
                   'CI fixture symmetric around mean')

  call mean_ci95([0.5_real64], lower, upper, valid)
  call check_true(.not. valid, 'CI n=1 invalid')
  call check_close(lower, 0.0_real64, 1.0e-12_real64, 'CI n=1 lower zero')
  call check_close(upper, 0.0_real64, 1.0e-12_real64, 'CI n=1 upper zero')

  call mean_ci95([0.1_real64, 0.3_real64], lower, upper, valid)
  expected_half = 12.7062_real64 * sqrt(0.02_real64) / sqrt(2.0_real64)
  call check_true(valid, 'CI n=2 df=1 valid')
  call check_close(lower, 0.2_real64 - expected_half, 1.0e-9_real64, 'CI n=2 lower')
  call check_close(upper, 0.2_real64 + expected_half, 1.0e-9_real64, 'CI n=2 upper')

  call cohens_d([2.0_real64, 3.0_real64, 4.0_real64], &
                [0.09_real64, 0.10_real64, 0.14_real64], d_value, valid)
  expected_d = 2.89_real64 / sqrt(0.50035_real64)
  call check_true(valid, "Cohen's d fixture valid")
  call check_close(d_value, expected_d, 1.0e-9_real64, &
                   "Cohen's d fixture = 2.89 / sqrt(0.50035)")
  call cohens_d([0.09_real64, 0.10_real64, 0.14_real64], &
                [2.0_real64, 3.0_real64, 4.0_real64], d_value, valid)
  call check_true(valid, "Cohen's d reversed fixture valid")
  call check_close(d_value, -expected_d, 1.0e-9_real64, &
                   "Cohen's d negative when sample is faster")

  call cohens_d([1.0_real64, 2.0_real64, 3.0_real64], &
                [1.0_real64, 2.0_real64, 3.0_real64], d_value, valid)
  call check_true(valid, "Cohen's d identical samples valid")
  call check_close(d_value, 0.0_real64, 1.0e-12_real64, &
                   "Cohen's d identical samples zero")

  call cohens_d([2.0_real64], [0.09_real64, 0.10_real64, 0.14_real64], d_value, valid)
  call check_true(.not. valid, "Cohen's d sample size 1 invalid")
  call check_close(d_value, 0.0_real64, 1.0e-12_real64, "Cohen's d sample size 1 d zero")
  call cohens_d([2.0_real64, 3.0_real64, 4.0_real64], [0.5_real64], d_value, valid)
  call check_true(.not. valid, "Cohen's d reference size 1 invalid")
  call cohens_d([1.0_real64, 1.0_real64], [2.0_real64, 2.0_real64], d_value, valid)
  call check_true(.not. valid, "Cohen's d pooled variance zero invalid")
  call check_close(d_value, 0.0_real64, 1.0e-12_real64, "Cohen's d pooled variance zero d zero")

  allocate(large_values(600), reference_sorted(600), reference_deviations(600))
  seed = 123456789_int64
  do i = 1, 600
     seed = mod(1103515245_int64 * seed + 12345_int64, 2147483648_int64)
     large_values(i) = 1.0_real64 + real(seed, real64) * (100.0_real64 / 2147483648.0_real64)
  end do
  large_values(1) = 10000.0_real64
  large_values(2) = 0.001_real64
  reference_sorted = large_values
  call reference_sort(reference_sorted)
  reference_median = (reference_sorted(300) + reference_sorted(301)) / 2.0_real64
  do i = 1, 600
     reference_deviations(i) = abs(large_values(i) - reference_median)
  end do
  call reference_sort(reference_deviations)
  reference_mad = (reference_deviations(300) + reference_deviations(301)) / 2.0_real64
  if (.not. (reference_mad > 0.0_real64)) reference_mad = epsilon(1.0_real64)
  reference_outliers = 0
  do i = 1, 600
     if (abs((large_values(i) - reference_median) / reference_mad) > outlier_threshold) &
          reference_outliers = reference_outliers + 1
  end do
  call check_true(reference_outliers >= 1, 'large fixture reference has at least one outlier')
  allocate(large_values_copy(600))
  large_values_copy = large_values
  call check_close(median(large_values), reference_median, 1.0e-12_real64, &
                   'median on 600 deterministic values matches reference')
  call check_int(count_outliers(large_values), reference_outliers, &
                 'outlier count on 600 deterministic values matches reference')
  call check_same_real_array(modified_zscores(large_values, reference_median), &
       modified_zscores(large_values), 'large fixture optional median zscores')
  call check_int(count_outliers(large_values, reference_median), reference_outliers, &
                 'large fixture optional median outlier count')
  call check_true(is_initial_outlier(large_values, reference_median) .eqv. &
       is_initial_outlier(large_values), 'large fixture optional median initial outlier')
  call check_optional_median_cases()
  call check_same_real_array(large_values, large_values_copy, &
       'large fixture median and outlier inputs unchanged')

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, ' statistics assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') 'passed: statistics and outliers'

contains

  subroutine check_optional_median_cases()
    real(real64) :: odd(3), even(4), ties_zero_mad(4), ties_odd(5), single(1)
    real(real64) :: extreme(5), nan_values(5), inf_values(5), negative_inf(4)
    real(real64), allocatable :: empty(:), zs_default(:), zs_precomputed(:)

    odd = [0.3_real64, 0.1_real64, 0.2_real64]
    even = [4.0_real64, 1.0_real64, 3.0_real64, 2.0_real64]
    ties_zero_mad = [10.0_real64, 1.0_real64, 1.0_real64, 1.0_real64]
    ties_odd = [2.0_real64, 2.0_real64, 2.0_real64, 1.0_real64, 3.0_real64]
    single = [0.7_real64]
    extreme = [huge(1.0_real64), -huge(1.0_real64), 0.0_real64, &
               tiny(1.0_real64), 1.0_real64]
    nan_values = [ieee_value(0.0_real64, ieee_quiet_nan), 1.0_real64, &
                  2.0_real64, 3.0_real64, 4.0_real64]
    inf_values = [ieee_value(0.0_real64, ieee_positive_inf), 1.0_real64, &
                  2.0_real64, 3.0_real64, ieee_value(0.0_real64, ieee_positive_inf)]
    negative_inf = [1.0_real64, ieee_value(0.0_real64, ieee_negative_inf), &
                    2.0_real64, 3.0_real64]

    call check_optional_median(odd, 'odd unsorted')
    call check_optional_median(even, 'even unsorted')
    call check_optional_median(ties_zero_mad, 'ties zero MAD')
    call check_optional_median(ties_odd, 'ties odd')
    call check_optional_median(single, 'single value')
    call check_optional_median(extreme, 'finite extreme values')
    call check_optional_median(nan_values, 'NaN samples')
    call check_optional_median(inf_values, 'positive infinity samples')
    call check_optional_median(negative_inf, 'negative infinity samples')

    allocate(empty(0))
    zs_default = modified_zscores(empty)
    zs_precomputed = modified_zscores(empty, 0.0_real64)
    call check_int(size(zs_default), 0, 'empty zscores default size 0')
    call check_int(size(zs_precomputed), 0, 'empty zscores optional median size 0')
    call check_int(count_outliers(empty, 0.0_real64), 0, &
                   'empty outliers optional median = 0')
    call check_true(.not. is_initial_outlier(empty, 0.0_real64), &
                    'empty initial outlier optional median false')
  end subroutine check_optional_median_cases

  subroutine check_optional_median(values, label)
    real(real64), intent(in) :: values(:)
    character(len=*), intent(in) :: label
    real(real64), allocatable :: input_copy(:), zs_expected(:), zs_actual(:)
    real(real64) :: x_median

    allocate(input_copy(size(values)))
    input_copy = values
    x_median = median(values)
    zs_expected = modified_zscores(values)
    zs_actual = modified_zscores(values, x_median)
    call check_same_real_array(zs_actual, zs_expected, &
         'optional median zscores ' // label)
    call check_int(count_outliers(values, x_median), count_outliers(values), &
                   'optional median outliers ' // label)
    call check_true(is_initial_outlier(values, x_median) .eqv. &
         is_initial_outlier(values), 'optional median initial outlier ' // label)
    call check_same_real_array(values, input_copy, &
         'median and outlier inputs unchanged ' // label)
  end subroutine check_optional_median

  subroutine check_same_real_array(actual, expected, label)
    real(real64), intent(in) :: actual(:), expected(:)
    character(len=*), intent(in) :: label
    integer :: i
    logical :: equal

    if (size(actual) /= size(expected)) then
       write(error_unit, '(A,A,A,I0,A,I0)') 'FAIL: ', label, &
             ' size actual=', size(actual), ' expected=', size(expected)
       failures = failures + 1
       return
    end if
    equal = .true.
    do i = 1, size(actual)
       if (transfer(actual(i), 0_int64) /= transfer(expected(i), 0_int64)) then
          equal = .false.
          exit
       end if
    end do
    call check_true(equal, label)
  end subroutine check_same_real_array

  subroutine reference_sort(values)
    real(real64), intent(inout) :: values(:)
    real(real64) :: key
    integer :: i, j
    do i = 2, size(values)
       key = values(i)
       j = i - 1
       do while (j >= 1)
          if (values(j) <= key) exit
          values(j + 1) = values(j)
          j = j - 1
       end do
       values(j + 1) = key
    end do
  end subroutine reference_sort

  subroutine check_close(actual, expected, tolerance, label)
    real(real64), intent(in) :: actual, expected, tolerance
    character(len=*), intent(in) :: label
    if (abs(actual - expected) <= tolerance) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,ES14.6,A,ES14.6)') 'FAIL: ', label, &
             ' actual=', actual, ' expected=', expected
       failures = failures + 1
    end if
  end subroutine check_close

  subroutine check_int(actual, expected, label)
    integer, intent(in) :: actual, expected
    character(len=*), intent(in) :: label
    if (actual == expected) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,I0,A,I0)') 'FAIL: ', label, &
             ' actual=', actual, ' expected=', expected
       failures = failures + 1
    end if
  end subroutine check_int

  subroutine check_true(condition, label)
    logical, intent(in) :: condition
    character(len=*), intent(in) :: label
    if (condition) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A)') 'FAIL: ', label
       failures = failures + 1
    end if
  end subroutine check_true

end program test_statistics
