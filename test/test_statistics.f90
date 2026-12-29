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
  call test_statistics_properties()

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

  subroutine test_statistics_properties()
    call check_ci_properties()
    call check_t_critical_properties()
    call check_cohens_d_properties()
    call check_outlier_properties()
  end subroutine test_statistics_properties

  subroutine fill_seeded_sample(values, seed)
    real(real64), intent(out) :: values(:)
    integer(int64), intent(inout) :: seed
    integer :: i
    do i = 1, size(values)
       seed = mod(1103515245_int64 * seed + 12345_int64, 2147483648_int64)
       values(i) = real(seed, real64) * (4.0_real64 / 2147483648.0_real64) - &
            2.0_real64
    end do
  end subroutine fill_seeded_sample

  subroutine check_ci_properties()
    integer(int64), parameter :: seeds(2) = [123456789_int64, 987654321_int64]
    real(real64), parameter :: scale = 2.5_real64, shift = 3.5_real64
    real(real64), parameter :: relative_tolerance = 1.0e-10_real64
    integer :: k, n, case_index, violations_valid, violations_bounds
    integer :: violations_midpoint, violations_width, violations_scale
    integer :: violations_translate
    integer(int64) :: seed
    real(real64), allocatable :: sample(:), scaled(:), translated(:), empty(:)
    real(real64) :: lower, upper, scaled_lower, scaled_upper
    real(real64) :: translated_lower, translated_upper
    real(real64) :: m, expected_width, width, tolerance
    logical :: valid, valid_scaled, valid_translated

    violations_valid = 0
    violations_bounds = 0
    violations_midpoint = 0
    violations_width = 0
    violations_scale = 0
    violations_translate = 0
    case_index = 0
    do k = 1, 2
       seed = seeds(k)
       do n = 2, 64
          allocate(sample(n))
          call fill_seeded_sample(sample, seed)
          call mean_ci95(sample, lower, upper, valid)
          m = mean(sample)
          expected_width = 2.0_real64 * t_critical_95(n - 1) * &
               sample_stddev(sample) / sqrt(real(n, real64))
          width = upper - lower
          if (.not. valid) violations_valid = violations_valid + 1
          tolerance = relative_tolerance * max(1.0_real64, abs(m))
          if (lower > m + tolerance .or. upper < m - tolerance) &
               violations_bounds = violations_bounds + 1
          if (abs(0.5_real64 * (lower + upper) - m) > tolerance) &
               violations_midpoint = violations_midpoint + 1
          tolerance = relative_tolerance * max(1.0_real64, abs(expected_width))
          if (abs(width - expected_width) > tolerance) &
               violations_width = violations_width + 1

          allocate(scaled(n), translated(n))
          scaled = sample * scale
          translated = sample + shift
          call mean_ci95(scaled, scaled_lower, scaled_upper, valid_scaled)
          call mean_ci95(translated, translated_lower, translated_upper, &
               valid_translated)
          if (.not. valid_scaled .or. .not. valid_translated) &
               violations_valid = violations_valid + 1
          tolerance = relative_tolerance * max(1.0_real64, abs(scale * width))
          if (abs((scaled_upper - scaled_lower) - scale * width) > tolerance) &
               violations_scale = violations_scale + 1
          tolerance = relative_tolerance * max(1.0_real64, abs(width))
          if (abs((translated_upper - translated_lower) - width) > tolerance) &
               violations_translate = violations_translate + 1
          tolerance = relative_tolerance * max(1.0_real64, abs(lower + shift))
          if (abs(translated_lower - (lower + shift)) > tolerance) &
               violations_translate = violations_translate + 1
          tolerance = relative_tolerance * max(1.0_real64, abs(upper + shift))
          if (abs(translated_upper - (upper + shift)) > tolerance) &
               violations_translate = violations_translate + 1
          deallocate(sample, scaled, translated)
          case_index = case_index + 1
       end do
    end do
    call check_true(case_index == 126, 'CI property: 126 seeded samples exercised')
    call check_true(violations_valid == 0, &
         'CI property: 126 seeded samples n=2..64 valid')
    call check_true(violations_bounds == 0, &
         'CI property: lower <= mean <= upper for 126 seeded samples')
    call check_true(violations_midpoint == 0, &
         'CI property: bounds midpoint equals mean for 126 seeded samples')
    call check_true(violations_width == 0, &
         'CI property: width equals 2*t*sd/sqrt(n) for 126 seeded samples')
    call check_true(violations_scale == 0, &
         'CI property: width scales linearly with positive sample scale')
    call check_true(violations_translate == 0, &
         'CI property: bounds track common sample translation')

    allocate(empty(0))
    call mean_ci95(empty, lower, upper, valid)
    call check_true(.not. valid, 'CI property: n=0 invalid')
    call check_close(lower, 0.0_real64, 1.0e-12_real64, &
         'CI property: n=0 lower zero')
    call check_close(upper, 0.0_real64, 1.0e-12_real64, &
         'CI property: n=0 upper zero')
    call mean_ci95([0.5_real64], lower, upper, valid)
    call check_true(.not. valid, 'CI property: n=1 invalid')
    call check_close(lower, 0.0_real64, 1.0e-12_real64, &
         'CI property: n=1 lower zero')
    call check_close(upper, 0.0_real64, 1.0e-12_real64, &
         'CI property: n=1 upper zero')
    deallocate(empty)
  end subroutine check_ci_properties

  subroutine check_t_critical_properties()
    integer, parameter :: grid(5) = [31, 40, 60, 120, 300]
    real(real64), parameter :: normal95 = 1.959963984540054_real64
    integer :: df, i, violations

    violations = 0
    do df = 2, 30
       if (.not. (t_critical_95(df) < t_critical_95(df - 1))) &
            violations = violations + 1
    end do
    do df = 1, 30
       if (.not. (t_critical_95(df) > normal95)) violations = violations + 1
    end do
    call check_true(violations == 0, &
         't critical property: df 1..30 strictly decreases above normal 95%')

    violations = 0
    do i = 2, size(grid)
       if (.not. (t_critical_95(grid(i)) < t_critical_95(grid(i - 1)))) &
            violations = violations + 1
    end do
    do i = 1, size(grid)
       if (.not. (t_critical_95(grid(i)) > normal95)) violations = violations + 1
    end do
    call check_true(violations == 0, &
         't critical property: df 31..300 grid strictly decreases above normal 95%')
    call check_close(t_critical_95(300), 1.967903011261107_real64, &
         1.0e-3_real64, &
         't critical property: df 300 within recorded approximation tolerance')
    call check_close(t_critical_95(1000000), normal95, 1.0e-5_real64, &
         't critical property: df 1000000 converges to normal 95% critical value')
    call check_true(t_critical_95(1000000) > normal95, &
         't critical property: finite-df critical value stays above normal limit')
  end subroutine check_t_critical_properties

  subroutine check_cohens_d_properties()
    integer(int64), parameter :: seed_start = 555000111_int64
    real(real64), parameter :: sample_shift = 2.5_real64
    real(real64), parameter :: translation = 4.25_real64
    real(real64), parameter :: scale = 2.75_real64
    real(real64), parameter :: separation_shift = 2.0_real64
    real(real64), parameter :: relative_tolerance = 1.0e-10_real64
    integer :: k, n1, n2, violations_valid, violations_antisymmetry
    integer :: violations_translation, violations_scale
    integer :: violations_sign, violations_separation
    integer(int64) :: seed
    real(real64), allocatable :: a(:), b(:), work_a(:), work_b(:), empty(:)
    real(real64) :: d_ab, d_ba, d_translated, d_scaled, d_far, d_invalid
    real(real64) :: mean_difference
    logical :: valid_ab, valid_ba, valid_translated, valid_scaled
    logical :: valid_far, valid

    violations_valid = 0
    violations_antisymmetry = 0
    violations_translation = 0
    violations_scale = 0
    violations_sign = 0
    violations_separation = 0
    seed = seed_start
    do k = 1, 64
       n1 = 2 + mod(5 * k, 31)
       n2 = 2 + mod(7 * k + 3, 31)
       allocate(a(n1), b(n2))
       call fill_seeded_sample(a, seed)
       call fill_seeded_sample(b, seed)
       a = a - sample_shift
       b = b + sample_shift
       call cohens_d(a, b, d_ab, valid_ab)
       call cohens_d(b, a, d_ba, valid_ba)
       if (.not. (valid_ab .and. valid_ba)) &
            violations_valid = violations_valid + 1
       if (abs(d_ab + d_ba) > &
            relative_tolerance * max(1.0_real64, abs(d_ab))) &
            violations_antisymmetry = violations_antisymmetry + 1
       mean_difference = mean(a) - mean(b)
       if ((mean_difference > 0.0_real64 .and. d_ab <= 0.0_real64) .or. &
           (mean_difference < 0.0_real64 .and. d_ab >= 0.0_real64)) &
            violations_sign = violations_sign + 1

       allocate(work_a(n1), work_b(n2))
       work_a = a + translation
       work_b = b + translation
       call cohens_d(work_a, work_b, d_translated, valid_translated)
       if (.not. valid_translated) violations_valid = violations_valid + 1
       if (abs(d_translated - d_ab) > &
            relative_tolerance * max(1.0_real64, abs(d_ab))) &
            violations_translation = violations_translation + 1
       work_a = a * scale
       work_b = b * scale
       call cohens_d(work_a, work_b, d_scaled, valid_scaled)
       if (.not. valid_scaled) violations_valid = violations_valid + 1
       if (abs(d_scaled - d_ab) > &
            relative_tolerance * max(1.0_real64, abs(d_ab))) &
            violations_scale = violations_scale + 1
       work_a = a
       work_b = b + separation_shift
       call cohens_d(work_a, work_b, d_far, valid_far)
       if (.not. valid_far) violations_valid = violations_valid + 1
       if (abs(d_far) <= abs(d_ab)) &
            violations_separation = violations_separation + 1
       deallocate(a, b, work_a, work_b)
    end do
    call check_true(violations_valid == 0, &
         "Cohen's d property: 64 seeded pairs valid")
    call check_true(violations_antisymmetry == 0, &
         "Cohen's d property: anti-symmetry for 64 seeded pairs")
    call check_true(violations_translation == 0, &
         "Cohen's d property: translation invariance for 64 seeded pairs")
    call check_true(violations_scale == 0, &
         "Cohen's d property: positive scale invariance for 64 seeded pairs")
    call check_true(violations_sign == 0, &
         "Cohen's d property: sign matches mean difference for 64 seeded pairs")
    call check_true(violations_separation == 0, &
         "Cohen's d property: larger separation increases magnitude")

    allocate(empty(0))
    call cohens_d(empty, [1.0_real64, 2.0_real64], d_invalid, valid)
    call check_true(.not. valid, "Cohen's d property: empty sample invalid")
    call check_close(d_invalid, 0.0_real64, 1.0e-12_real64, &
         "Cohen's d property: empty sample d zero")
    call cohens_d([1.0_real64, 2.0_real64], empty, d_invalid, valid)
    call check_true(.not. valid, "Cohen's d property: empty reference invalid")
    call check_close(d_invalid, 0.0_real64, 1.0e-12_real64, &
         "Cohen's d property: empty reference d zero")
    call cohens_d([1.0_real64], [2.0_real64, 3.0_real64], d_invalid, valid)
    call check_true(.not. valid, "Cohen's d property: n<2 sample invalid")
    call check_close(d_invalid, 0.0_real64, 1.0e-12_real64, &
         "Cohen's d property: n<2 sample d zero")
    call cohens_d([1.0_real64, 2.0_real64], [3.0_real64], d_invalid, valid)
    call check_true(.not. valid, "Cohen's d property: n<2 reference invalid")
    call check_close(d_invalid, 0.0_real64, 1.0e-12_real64, &
         "Cohen's d property: n<2 reference d zero")
    call cohens_d([1.0_real64, 1.0_real64, 1.0_real64], &
                  [2.0_real64, 2.0_real64], d_invalid, valid)
    call check_true(.not. valid, "Cohen's d property: zero pooled variance invalid")
    call check_close(d_invalid, 0.0_real64, 1.0e-12_real64, &
         "Cohen's d property: zero pooled variance d zero")
    deallocate(empty)
  end subroutine check_cohens_d_properties

  subroutine check_outlier_properties()
    integer(int64), parameter :: seeds(2) = [135791357_int64, 246802468_int64]
    real(real64), parameter :: ties_fixture(11) = [ &
         0.0_real64, 0.0_real64, 1.0_real64, 1.0_real64, 2.0_real64, &
         2.0_real64, 3.0_real64, 3.0_real64, 4.0_real64, 4.0_real64, &
         100.0_real64]
    real(real64), parameter :: mixed_fixture(12) = [ &
         0.0_real64, 0.0_real64, 0.0_real64, -1.0_real64, -1.0_real64, &
         2.0_real64, 2.0_real64, 2.0_real64, 3.0_real64, 3.0_real64, &
         500.0_real64, -250.0_real64]
    real(real64), parameter :: large_fixture(16) = [ &
         10000.0_real64, 9999.0_real64, 10001.0_real64, 10000.5_real64, &
         9998.5_real64, 10002.0_real64, 10000.0_real64, 9997.0_real64, &
         -1000.0_real64, 0.0_real64, 1.0_real64, 2.0_real64, 3.0_real64, &
         4.0_real64, 5.0_real64, 6.0_real64]
    real(real64), parameter :: zeros_fixture(8) = [ &
         0.0_real64, 0.0_real64, 0.0_real64, 0.0_real64, &
         0.0_real64, 0.0_real64, 0.0_real64, 0.0_real64]
    real(real64), parameter :: constant_fixture(5) = [ &
         7.0_real64, 7.0_real64, 7.0_real64, 7.0_real64, 7.0_real64]
    integer :: counters(9), k, n
    integer(int64) :: seed
    real(real64), allocatable :: buffer(:), values(:)

    counters = 0
    do k = 1, 2
       seed = seeds(k)
       allocate(buffer(128))
       call fill_seeded_sample(buffer, seed)
       do n = 0, 128
          allocate(values(n))
          if (n > 0) values = buffer(1:n)
          call check_outlier_case(values, counters)
          deallocate(values)
       end do
       deallocate(buffer)
    end do
    call check_outlier_case(ties_fixture, counters)
    call check_outlier_case(mixed_fixture, counters)
    call check_outlier_case(large_fixture, counters)
    call check_outlier_case(zeros_fixture, counters)
    call check_outlier_case(constant_fixture, counters)

    call check_true(counters(1) == 0, &
         'outlier property: counts in [0,n] and zscore sizes match sizes 0..128')
    call check_true(counters(2) == 0, &
         'outlier property: independent reference count matches seeded and special fixtures')
    call check_true(counters(3) == 0, &
         'outlier property: independent reference initial flag matches seeded and special fixtures')
    call check_true(counters(4) == 0, &
         'outlier property: independent reference zscores match seeded and special fixtures')
    call check_true(counters(5) == 0, &
         'outlier property: signed threshold formula matches non-degenerate fixtures')
    call check_true(counters(6) == 0, &
         'outlier property: optional precomputed median matches default calls')
    call check_true(counters(7) == 0, &
         'outlier property: counts and flags invariant under translation and scaling')
    call check_true(counters(8) == 0, &
         'outlier property: zscores invariant under translation and scaling')
    call check_true(counters(9) == 0, &
         'outlier property: outlier inputs unchanged')
  end subroutine check_outlier_properties

  subroutine check_outlier_case(values, counters)
    real(real64), intent(in) :: values(:)
    integer, intent(inout) :: counters(9)
    real(real64), parameter :: reference_threshold = 1.4826_real64 * 10.0_real64
    real(real64), allocatable :: input_copy(:), ref_zscores(:), actual_zscores(:)
    real(real64), allocatable :: optional_zscores(:), translated(:), scaled(:)
    real(real64) :: ref_median, ref_mad, tolerance
    logical :: ref_initial, mad_positive
    integer :: ref_count, n, i

    n = size(values)
    allocate(input_copy(n))
    input_copy = values
    call reference_outlier_metrics(values, ref_median, ref_mad, mad_positive, &
         ref_zscores, ref_count, ref_initial)
    actual_zscores = modified_zscores(values)
    if (count_outliers(values) < 0 .or. count_outliers(values) > n .or. &
        size(actual_zscores) /= n) &
         counters(1) = counters(1) + 1
    if (count_outliers(values) /= ref_count) counters(2) = counters(2) + 1
    if (is_initial_outlier(values) .neqv. ref_initial) &
         counters(3) = counters(3) + 1
    if (n > 0) then
       do i = 1, n
          tolerance = 1.0e-9_real64 * max(1.0_real64, abs(ref_zscores(i)))
          if (abs(actual_zscores(i) - ref_zscores(i)) > tolerance) &
               counters(4) = counters(4) + 1
       end do
    end if
    if (mad_positive .and. n > 0) then
       if (is_initial_outlier(values) .neqv. &
            ((values(1) - ref_median) / ref_mad > reference_threshold)) &
            counters(5) = counters(5) + 1
    end if
    optional_zscores = modified_zscores(values, ref_median)
    if (size(optional_zscores) /= size(actual_zscores)) then
       counters(6) = counters(6) + 1
    else
       do i = 1, size(optional_zscores)
          if (transfer(optional_zscores(i), 0_int64) /= &
              transfer(actual_zscores(i), 0_int64)) then
             counters(6) = counters(6) + 1
             exit
          end if
       end do
    end if
    if (count_outliers(values, ref_median) /= count_outliers(values)) &
         counters(6) = counters(6) + 1
    if (is_initial_outlier(values, ref_median) .neqv. &
        is_initial_outlier(values)) &
         counters(6) = counters(6) + 1
    if (mad_positive .and. n >= 2) then
       allocate(translated(n), scaled(n))
       translated = values + 3.5_real64
       scaled = values * 2.25_real64
       call check_outlier_invariance(values, translated, actual_zscores, &
            counters(7), counters(8))
       call check_outlier_invariance(values, scaled, actual_zscores, &
            counters(7), counters(8))
       deallocate(translated, scaled)
    end if
    do i = 1, n
       if (transfer(values(i), 0_int64) /= &
           transfer(input_copy(i), 0_int64)) then
          counters(9) = counters(9) + 1
          exit
       end if
    end do
    deallocate(input_copy)
  end subroutine check_outlier_case

  subroutine check_outlier_invariance(base, transformed, base_zscores, &
       flag_violations, zscore_violations)
    real(real64), intent(in) :: base(:), transformed(:), base_zscores(:)
    integer, intent(inout) :: flag_violations, zscore_violations
    real(real64), allocatable :: transformed_zscores(:)
    real(real64) :: tolerance
    integer :: i

    transformed_zscores = modified_zscores(transformed)
    if (count_outliers(transformed) /= count_outliers(base)) &
         flag_violations = flag_violations + 1
    if (is_initial_outlier(transformed) .neqv. is_initial_outlier(base)) &
         flag_violations = flag_violations + 1
    if (size(transformed_zscores) /= size(base_zscores)) then
       zscore_violations = zscore_violations + 1
       return
    end if
    do i = 1, size(base_zscores)
       tolerance = 1.0e-9_real64 * max(1.0_real64, abs(base_zscores(i)))
       if (abs(transformed_zscores(i) - base_zscores(i)) > tolerance) &
            zscore_violations = zscore_violations + 1
    end do
  end subroutine check_outlier_invariance

  subroutine reference_outlier_metrics(values, ref_median, ref_mad, &
       mad_positive, ref_zscores, ref_count, ref_initial)
    real(real64), intent(in) :: values(:)
    real(real64), intent(out) :: ref_median, ref_mad
    logical, intent(out) :: mad_positive
    real(real64), allocatable, intent(out) :: ref_zscores(:)
    integer, intent(out) :: ref_count
    logical, intent(out) :: ref_initial
    real(real64), parameter :: reference_threshold = 1.4826_real64 * 10.0_real64
    real(real64), allocatable :: sorted(:), deviations(:)
    integer :: n, i

    n = size(values)
    allocate(ref_zscores(n))
    ref_median = 0.0_real64
    ref_mad = 0.0_real64
    mad_positive = .false.
    ref_count = 0
    ref_initial = .false.
    if (n == 0) return
    allocate(sorted(n), deviations(n))
    sorted = values
    call reference_sort(sorted)
    if (mod(n, 2) == 0) then
       ref_median = (sorted(n / 2) + sorted(n / 2 + 1)) / 2.0_real64
    else
       ref_median = sorted((n + 1) / 2)
    end if
    do i = 1, n
       deviations(i) = abs(values(i) - ref_median)
    end do
    call reference_sort(deviations)
    if (mod(n, 2) == 0) then
       ref_mad = (deviations(n / 2) + deviations(n / 2 + 1)) / 2.0_real64
    else
       ref_mad = deviations((n + 1) / 2)
    end if
    mad_positive = ref_mad > 0.0_real64
    if (.not. mad_positive) ref_mad = epsilon(1.0_real64)
    do i = 1, n
       ref_zscores(i) = (values(i) - ref_median) / ref_mad
       if (abs(ref_zscores(i)) > reference_threshold) &
            ref_count = ref_count + 1
    end do
    ref_initial = (values(1) - ref_median) / ref_mad > reference_threshold
    deallocate(sorted, deviations)
  end subroutine reference_outlier_metrics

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
