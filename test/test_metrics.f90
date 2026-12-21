program test_metrics
  use, intrinsic :: iso_fortran_env, only: real64, int64, output_unit, error_unit
  use, intrinsic :: ieee_arithmetic, only: ieee_value, ieee_quiet_nan, ieee_positive_inf, &
                                          ieee_negative_zero, ieee_signbit
  use metrics_mod, only: metric_wall_clock, metric_cpu, metric_user, metric_system, &
                         metric_memory_peak_resident, metric_cpu_cycles, &
                         metric_instructions, metric_cache_references, &
                         metric_cache_misses, metric_branch_misses, metric_count, &
                         metric_selection_t, platform_linux, platform_macos, &
                         platform_other, parse_metrics_selection, parse_metric_unit, &
                         metric_name, metric_label, metric_unit_symbol, metric_json_unit, &
                         metric_is_memory, metric_is_time, metric_is_counter, &
                         metric_direction, metric_unit_scale, metric_unit_scale_for, &
                         metric_unit_expected_text, metric_selection_symbol, &
                         metric_scaled_value, select_metric_unit, is_zero, &
                         format_metric_value, format_change_value, format_factor_value, &
                         metric_from_name, metric_allowed_text, metric_ensure_available, &
                         check_metric_availability, integer_to_text
  implicit none

  integer :: failures

  failures = 0

  call test_metric_metadata()
  call test_selection_presets()
  call test_selection_lists()
  call test_selection_errors()
  call test_metric_units_parsing()
  call test_unit_errors()
  call test_duplicate_units()
  call test_unit_scale_helpers()
  call test_units_and_formatting()
  call test_directions()
  call test_counter_selection_and_units()
  call test_counter_unit_errors()
  call test_counter_units_and_formatting()
  call test_shared_change_and_factor_formatting()
  call test_integer_to_text()
  call test_metric_availability()
  call test_post_collection_availability()

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, ' metrics assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') 'passed: metrics model'
contains

  subroutine test_metric_metadata()
    integer, parameter :: expected(metric_count) = [metric_wall_clock, metric_cpu, &
         metric_user, metric_system, metric_memory_peak_resident, metric_cpu_cycles, &
         metric_instructions, metric_cache_references, metric_cache_misses, &
         metric_branch_misses]

    call check_int(metric_count, 10, 'metric count is 10')
    call check_eq(metric_name(metric_wall_clock), 'time_wall_clock', 'name wall')
    call check_eq(metric_name(metric_cpu), 'time_cpu', 'name cpu')
    call check_eq(metric_name(metric_user), 'time_user', 'name user')
    call check_eq(metric_name(metric_system), 'time_system', 'name system')
    call check_eq(metric_name(metric_memory_peak_resident), 'memory_peak_resident', &
                  'name memory')
    call check_eq(metric_label(metric_wall_clock), 'Wall Time', 'label wall')
    call check_eq(metric_label(metric_cpu), 'CPU time', 'label cpu')
    call check_eq(metric_label(metric_user), 'User time', 'label user')
    call check_eq(metric_label(metric_system), 'System time', 'label system')
    call check_eq(metric_label(metric_memory_peak_resident), 'Memory', &
                  'label memory')
    call check_eq(metric_label(metric_cpu_cycles), 'CPU cycles', 'label cpu cycles')
    call check_eq(metric_label(metric_instructions), 'Instructions', 'label instructions')
    call check_eq(metric_label(metric_cache_references), 'Cache references', &
                  'label cache references')
    call check_eq(metric_label(metric_cache_misses), 'Cache misses', 'label cache misses')
    call check_eq(metric_label(metric_branch_misses), 'Branch misses', &
                  'label branch misses')
    call check_eq(metric_label(metric_cpu), 'CPU time', &
                  'report label cpu direct')
    call check_eq(metric_label(metric_memory_peak_resident), 'Memory', &
                  'report label memory direct')
    call check_eq(metric_unit_symbol(metric_wall_clock), 's', 'symbol wall')
    call check_eq(metric_unit_symbol(metric_memory_peak_resident), 'B', 'symbol memory')
    call check_eq(metric_unit_symbol(metric_cpu_cycles), 'count', 'symbol cpu cycles')
    call check_eq(metric_unit_symbol(metric_branch_misses), 'count', &
                  'symbol branch misses')
    call check_eq(metric_json_unit(metric_wall_clock), 'second', 'json unit wall')
    call check_eq(metric_json_unit(metric_cpu), 'second', 'json unit cpu')
    call check_eq(metric_json_unit(metric_memory_peak_resident), 'byte', &
                  'json unit memory')
    call check_eq(metric_json_unit(metric_instructions), 'count', &
                  'json unit instructions')
    call check_true(metric_is_memory(metric_memory_peak_resident), 'memory is memory')
    call check_true(.not. metric_is_memory(metric_wall_clock), 'wall is not memory')
    call check_true(metric_is_time(metric_wall_clock), 'wall is time')
    call check_true(.not. metric_is_time(metric_memory_peak_resident), &
                    'memory is not time')
    call check_true(metric_is_counter(metric_cpu_cycles), 'cpu cycles is counter')
    call check_true(.not. metric_is_counter(metric_memory_peak_resident), &
                    'memory is not counter')
    call check_int(metric_from_name('time_cpu'), metric_cpu, 'from name cpu')
    call check_int(metric_from_name('memory_peak_resident'), &
                   metric_memory_peak_resident, 'from name memory')
    call check_int(metric_from_name('cpu_cycles'), metric_cpu_cycles, &
                   'from name cpu cycles')
    call check_int(metric_from_name('instructions'), metric_instructions, &
                   'from name instructions')
    call check_int(metric_from_name('cache_references'), metric_cache_references, &
                   'from name cache references')
    call check_int(metric_from_name('cache_misses'), metric_cache_misses, &
                   'from name cache misses')
    call check_int(metric_from_name('branch_misses'), metric_branch_misses, &
                   'from name branch misses')
    call check_int(metric_from_name('bogus'), 0, 'from name unknown is 0')
    call check_eq(metric_name(metric_cpu_cycles), 'cpu_cycles', 'name cpu cycles')
    call check_eq(metric_name(metric_instructions), 'instructions', 'name instructions')
    call check_eq(metric_name(metric_cache_references), 'cache_references', &
                  'name cache references')
    call check_eq(metric_name(metric_cache_misses), 'cache_misses', 'name cache misses')
    call check_eq(metric_name(metric_branch_misses), 'branch_misses', &
                  'name branch misses')
    call check_int(size(expected), metric_count, 'canonical metric order size')
    call check_true(index(metric_allowed_text(), 'time_wall_clock') > 0, &
                    'allowed text lists wall')
    call check_true(index(metric_allowed_text(), 'memory_peak_resident') > 0, &
                    'allowed text lists memory')
    call check_true(index(metric_allowed_text(), 'branch_misses') > 0, &
                    'allowed text lists counters')
  end subroutine test_metric_metadata

  subroutine test_selection_presets()
    type(metric_selection_t), allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    call parse_metrics_selection('default', selection, status, message)
    call check_int(status, 0, 'preset default status 0')
    call check_eq(message, '', 'preset default message empty')
    call check_int(size(selection), 2, 'preset default count 2')
    call check_int(selection(1)%metric, metric_wall_clock, 'preset default first wall')
    call check_int(selection(2)%metric, metric_memory_peak_resident, 'preset default second memory')
    call check_false(allocated(selection(1)%unit_symbol), 'preset default wall no unit')
    call check_false(allocated(selection(2)%unit_symbol), 'preset default memory no unit')
    call check_near(selection(1)%scale, 1.0_real64, 'preset default wall scale 1')
    call check_near(selection(2)%scale, 1.0_real64, 'preset default memory scale 1')

    call parse_metrics_selection('time', selection, status, message)
    call check_int(status, 0, 'preset time status 0')
    call check_int(size(selection), 4, 'preset time count 4')
    call check_int(selection(1)%metric, metric_wall_clock, 'preset time first wall')
    call check_int(selection(2)%metric, metric_cpu, 'preset time second cpu')
    call check_int(selection(3)%metric, metric_user, 'preset time third user')
    call check_int(selection(4)%metric, metric_system, 'preset time fourth system')
    call check_false(allocated(selection(1)%unit_symbol), 'preset time no unit')

    call parse_metrics_selection('all', selection, status, message)
    call check_int(status, 0, 'preset all status 0')
    call check_int(size(selection), 10, 'preset all count 10')
    call check_int(selection(5)%metric, metric_memory_peak_resident, 'preset all fifth memory')
    call check_int(selection(6)%metric, metric_cpu_cycles, 'preset all sixth cpu cycles')
    call check_int(selection(7)%metric, metric_instructions, 'preset all seventh instructions')
    call check_int(selection(8)%metric, metric_cache_references, &
                   'preset all eighth cache references')
    call check_int(selection(9)%metric, metric_cache_misses, &
                   'preset all ninth cache misses')
    call check_int(selection(10)%metric, metric_branch_misses, &
                   'preset all last branch misses')

    call parse_metrics_selection('  default  ', selection, status, message)
    call check_int(status, 0, 'preset trimmed default status 0')
    call check_int(size(selection), 2, 'preset trimmed default count 2')
  end subroutine test_selection_presets

  subroutine test_selection_lists()
    type(metric_selection_t), allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    call parse_metrics_selection('memory_peak_resident,time_wall_clock', &
                                 selection, status, message)
    call check_int(status, 0, 'memory-first list status 0')
    call check_eq(message, '', 'memory-first list message empty')
    call check_int(size(selection), 2, 'memory-first list count 2')
    call check_int(selection(1)%metric, metric_memory_peak_resident, 'memory-first first memory')
    call check_int(selection(2)%metric, metric_wall_clock, 'memory-first second wall')
    call check_false(allocated(selection(1)%unit_symbol), 'memory-first memory no unit')
    call check_false(allocated(selection(2)%unit_symbol), 'memory-first wall no unit')

    call parse_metrics_selection('time_user,time_wall_clock,time_system,time_cpu', &
                                 selection, status, message)
    call check_int(status, 0, 'ordered list status 0')
    call check_int(size(selection), 4, 'ordered list count 4')
    call check_int(selection(1)%metric, metric_user, 'ordered list first user')
    call check_int(selection(2)%metric, metric_wall_clock, 'ordered list second wall')
    call check_int(selection(3)%metric, metric_system, 'ordered list third system')
    call check_int(selection(4)%metric, metric_cpu, 'ordered list fourth cpu')
  end subroutine test_selection_lists

  subroutine test_selection_errors()
    call expect_validation_error('', unknown_metric_message(''), 'empty selection')
    call expect_validation_error('   ', unknown_metric_message(''), 'whitespace selection')
    call expect_validation_error('bogus', unknown_metric_message('bogus'), 'unknown metric')
    call expect_validation_error('time_wall_clock,bogus', unknown_metric_message('bogus'), &
                                 'unknown second metric')
    call expect_validation_error('time_wall_clock,time_wall_clock', &
         "Metric 'time_wall_clock' was selected more than once", 'duplicate metric')
    call expect_validation_error('time_wall_clock,,time_cpu', unknown_metric_message(''), &
                                 'empty element')
    call expect_validation_error(',time_wall_clock', unknown_metric_message(''), &
                                 'leading comma')
    call expect_validation_error('time_wall_clock,', unknown_metric_message(''), &
                                 'trailing comma')
    call expect_validation_error('default,time_cpu', unknown_metric_message('default'), &
                                 'preset default combined')
    call expect_validation_error('time,time_wall_clock', unknown_metric_message('time'), &
                                 'preset time combined')
    call expect_validation_error('all,time_wall_clock', unknown_metric_message('all'), &
                                 'preset all combined')
    call expect_validation_error('time,time', unknown_metric_message('time'), &
                                 'preset time repeated')
    call expect_validation_error('default,default', unknown_metric_message('default'), &
                                 'preset default repeated')
  end subroutine test_selection_errors

  subroutine test_metric_units_parsing()
    character(len=:), allocatable :: micro
    type(metric_selection_t), allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    micro = char(194) // char(181) // 's'

    call check_time_unit('time_wall_clock:ns', 'ns', 1.0e-9_real64, 'time ns unit')
    call check_time_unit('time_wall_clock:us', micro, 1.0e-6_real64, 'time ascii us unit')
    call check_time_unit('time_wall_clock:' // micro, micro, 1.0e-6_real64, &
                         'time micro sign unit')
    call check_time_unit('time_wall_clock:ms', 'ms', 1.0e-3_real64, 'time ms unit')
    call check_time_unit('time_cpu:s', 's', 1.0_real64, 'time s unit')
    call check_time_unit('time_user:min', 'min', 60.0_real64, 'time min unit')
    call check_time_unit('time_system:h', 'h', 3600.0_real64, 'time h unit')

    call check_memory_unit('memory_peak_resident:B', 'B', 1.0_real64, 'memory B unit')
    call check_memory_unit('memory_peak_resident:kB', 'kB', 1.0e3_real64, 'memory kB unit')
    call check_memory_unit('memory_peak_resident:MB', 'MB', 1.0e6_real64, 'memory MB unit')
    call check_memory_unit('memory_peak_resident:GB', 'GB', 1.0e9_real64, 'memory GB unit')
    call check_memory_unit('memory_peak_resident:TB', 'TB', 1.0e12_real64, 'memory TB unit')
    call check_memory_unit('memory_peak_resident:KiB', 'KiB', 1024.0_real64, &
                           'memory KiB unit')
    call check_memory_unit('memory_peak_resident:MiB', 'MiB', 1048576.0_real64, &
                           'memory MiB unit')
    call check_memory_unit('memory_peak_resident:GiB', 'GiB', 1073741824.0_real64, &
                           'memory GiB unit')
    call check_memory_unit('memory_peak_resident:TiB', 'TiB', 1099511627776.0_real64, &
                           'memory TiB unit')

    call parse_metrics_selection('time_wall_clock:ms,memory_peak_resident:MiB', &
                                 selection, status, message)
    call check_int(status, 0, 'mixed unit list status 0')
    call check_eq(message, '', 'mixed unit list message empty')
    call check_int(size(selection), 2, 'mixed unit list count 2')
    call check_int(selection(1)%metric, metric_wall_clock, 'mixed unit first wall')
    call check_eq(selection(1)%unit_symbol, 'ms', 'mixed unit first symbol ms')
    call check_near(selection(1)%scale, 1.0e-3_real64, 'mixed unit first scale')
    call check_int(selection(2)%metric, metric_memory_peak_resident, &
                   'mixed unit second memory')
    call check_eq(selection(2)%unit_symbol, 'MiB', 'mixed unit second symbol MiB')
    call check_near(selection(2)%scale, 1048576.0_real64, 'mixed unit second scale')
  end subroutine test_metric_units_parsing

  subroutine check_time_unit(text, expected_symbol, expected_scale, label)
    character(len=*), intent(in) :: text, expected_symbol, label
    real(real64), intent(in) :: expected_scale
    type(metric_selection_t), allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    call parse_metrics_selection(text, selection, status, message)
    call check_int(status, 0, label // ' status 0')
    if (status /= 0) return
    call check_int(size(selection), 1, label // ' count 1')
    call check_true(metric_is_memory(selection(1)%metric) .eqv. .false., &
                    label // ' time metric')
    call check_true(allocated(selection(1)%unit_symbol), label // ' unit present')
    call check_eq(selection(1)%unit_symbol, expected_symbol, label // ' symbol')
    call check_near(selection(1)%scale, expected_scale, label // ' scale')
  end subroutine check_time_unit

  subroutine check_memory_unit(text, expected_symbol, expected_scale, label)
    character(len=*), intent(in) :: text, expected_symbol, label
    real(real64), intent(in) :: expected_scale
    type(metric_selection_t), allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    call parse_metrics_selection(text, selection, status, message)
    call check_int(status, 0, label // ' status 0')
    if (status /= 0) return
    call check_int(size(selection), 1, label // ' count 1')
    call check_int(selection(1)%metric, metric_memory_peak_resident, label // ' metric memory')
    call check_true(allocated(selection(1)%unit_symbol), label // ' unit present')
    call check_eq(selection(1)%unit_symbol, expected_symbol, label // ' symbol')
    call check_near(selection(1)%scale, expected_scale, label // ' scale')
  end subroutine check_memory_unit

  subroutine test_unit_errors()
    character(len=:), allocatable :: micro, time_units, memory_units

    micro = char(194) // char(181) // 's'
    time_units = 'ns, ' // micro // ', ms, s, min, h'
    memory_units = 'B, kB, MB, GB, TB, KiB, MiB, GiB, TiB'
    call expect_validation_error('time_wall_clock:', &
         unit_error_message('', 'time_wall_clock', time_units), 'time empty unit')
    call expect_validation_error('memory_peak_resident:', &
         unit_error_message('', 'memory_peak_resident', memory_units), &
         'memory empty unit')
    call expect_validation_error('time_wall_clock:foo', &
         unit_error_message('foo', 'time_wall_clock', time_units), 'time unknown unit')
    call expect_validation_error('memory_peak_resident:foo', &
         unit_error_message('foo', 'memory_peak_resident', memory_units), &
         'memory unknown unit')
    call expect_validation_error('time_wall_clock:MiB', &
         unit_error_message('MiB', 'time_wall_clock', time_units), &
         'time mismatched MiB unit')
    call expect_validation_error('time_wall_clock:kB', &
         unit_error_message('kB', 'time_wall_clock', time_units), &
         'time mismatched kB unit')
    call expect_validation_error('time_wall_clock:B', &
         unit_error_message('B', 'time_wall_clock', time_units), &
         'time mismatched B unit')
    call expect_validation_error('time_wall_clock:S', &
         unit_error_message('S', 'time_wall_clock', time_units), &
         'time unit case sensitive')
    call expect_validation_error('memory_peak_resident:ms', &
         unit_error_message('ms', 'memory_peak_resident', memory_units), &
         'memory mismatched ms unit')
    call expect_validation_error('memory_peak_resident:s', &
         unit_error_message('s', 'memory_peak_resident', memory_units), &
         'memory mismatched s unit')
    call expect_validation_error('memory_peak_resident:us', &
         unit_error_message(micro, 'memory_peak_resident', memory_units), &
         'memory mismatched us unit')
    call expect_validation_error('memory_peak_resident:KIB', &
         unit_error_message('KIB', 'memory_peak_resident', memory_units), &
         'memory unit case sensitive')
    call expect_validation_error('default:ms', unknown_metric_message('default'), &
                                 'preset default with unit')
    call expect_validation_error('time:ms', unknown_metric_message('time'), &
                                 'preset time with unit')
    call expect_validation_error('all:MiB', unknown_metric_message('all'), &
                                 'preset all with unit')
    call expect_validation_error('time_wall_clock:ms:foo', &
         unit_error_message('ms:foo', 'time_wall_clock', time_units), &
         'metric with two colons')
  end subroutine test_unit_errors

  subroutine test_duplicate_units()
    call expect_validation_error('time_wall_clock:ms,time_wall_clock:s', &
         "Metric 'time_wall_clock' was selected more than once", &
         'duplicate time metric with different units')
    call expect_validation_error('memory_peak_resident:MiB,memory_peak_resident:B', &
         "Metric 'memory_peak_resident' was selected more than once", &
         'duplicate memory metric with different units')
    call expect_validation_error('time_cpu:us,time_cpu:' // char(194) // char(181) // 's', &
         "Metric 'time_cpu' was selected more than once", &
         'duplicate metric ascii and micro units')
  end subroutine test_duplicate_units

  subroutine test_unit_scale_helpers()
    character(len=:), allocatable :: micro, symbol
    real(real64) :: scale
    logical :: valid
    type(metric_selection_t), allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    micro = char(194) // char(181) // 's'
    call check_near(metric_unit_scale('ns'), 1.0e-9_real64, 'scale helper ns')
    call check_near(metric_unit_scale('us'), 1.0e-6_real64, 'scale helper ascii us')
    call check_near(metric_unit_scale(micro), 1.0e-6_real64, 'scale helper micro')
    call check_near(metric_unit_scale('ms'), 1.0e-3_real64, 'scale helper ms')
    call check_near(metric_unit_scale('s'), 1.0_real64, 'scale helper s')
    call check_near(metric_unit_scale('min'), 60.0_real64, 'scale helper min')
    call check_near(metric_unit_scale('h'), 3600.0_real64, 'scale helper h')
    call check_near(metric_unit_scale('kB'), 1.0e3_real64, 'scale helper kB')
    call check_near(metric_unit_scale('MB'), 1.0e6_real64, 'scale helper MB')
    call check_near(metric_unit_scale('GB'), 1.0e9_real64, 'scale helper GB')
    call check_near(metric_unit_scale('TB'), 1.0e12_real64, 'scale helper TB')
    call check_near(metric_unit_scale('KiB'), 1024.0_real64, 'scale helper KiB')
    call check_near(metric_unit_scale('MiB'), 1048576.0_real64, 'scale helper MiB')
    call check_near(metric_unit_scale('GiB'), 1073741824.0_real64, 'scale helper GiB')
    call check_near(metric_unit_scale('TiB'), 1099511627776.0_real64, 'scale helper TiB')

    call parse_metric_unit(metric_wall_clock, 'us', symbol, scale, valid)
    call check_true(valid, 'parse_metric_unit ascii us valid')
    call check_eq(symbol, micro, 'parse_metric_unit ascii us canonical micro')
    call check_near(scale, 1.0e-6_real64, 'parse_metric_unit ascii us scale')
    call parse_metric_unit(metric_wall_clock, 'MiB', symbol, scale, valid)
    call check_false(valid, 'parse_metric_unit time rejects MiB')
    call parse_metric_unit(metric_memory_peak_resident, 'ms', symbol, scale, valid)
    call check_false(valid, 'parse_metric_unit memory rejects ms')
    call parse_metric_unit(metric_memory_peak_resident, '', symbol, scale, valid)
    call check_false(valid, 'parse_metric_unit rejects empty')

    call parse_metrics_selection('time_wall_clock:us', selection, status, message)
    call check_int(status, 0, 'scaled helper us selection status 0')
    if (status == 0) then
       call check_eq(metric_selection_symbol(selection(1)), micro, &
                     'selection symbol us canonical micro')
       call check_near(metric_scaled_value(selection(1), 0.001_real64), 1000.0_real64, &
                       'selection scaled value us')
    end if
    call parse_metrics_selection('time_wall_clock', selection, status, message)
    call check_int(status, 0, 'scaled helper base selection status 0')
    if (status == 0) then
       call check_eq(metric_selection_symbol(selection(1)), 's', &
                     'selection symbol base s')
       call check_near(metric_scaled_value(selection(1), 0.125_real64), 0.125_real64, &
                       'selection base value unchanged')
    end if
    call parse_metrics_selection('memory_peak_resident', selection, status, message)
    call check_int(status, 0, 'scaled helper memory base status 0')
    if (status == 0) then
       call check_eq(metric_selection_symbol(selection(1)), 'B', &
                     'selection symbol base B')
    end if
  end subroutine test_unit_scale_helpers

  subroutine test_units_and_formatting()
    character(len=:), allocatable :: symbol
    character(len=:), allocatable :: micro

    micro = char(194) // char(181) // 's'

    call select_metric_unit(metric_wall_clock, 0.0_real64, symbol)
    call check_eq(symbol, 's', 'wall zero unit s')
    call select_metric_unit(metric_wall_clock, 0.00005_real64, symbol)
    call check_eq(symbol, micro, 'wall micro unit')
    call select_metric_unit(metric_wall_clock, 0.0005_real64, symbol)
    call check_eq(symbol, micro, 'wall sub-millisecond micro unit')
    call select_metric_unit(metric_wall_clock, 0.005_real64, symbol)
    call check_eq(symbol, 'ms', 'wall ms unit')
    call select_metric_unit(metric_wall_clock, 0.5_real64, symbol)
    call check_eq(symbol, 'ms', 'wall subsecond ms unit')
    call select_metric_unit(metric_wall_clock, 2.0_real64, symbol)
    call check_eq(symbol, 's', 'wall seconds unit')
    call select_metric_unit(metric_wall_clock, 70.0_real64, symbol)
    call check_eq(symbol, 'min', 'wall minutes unit')
    call select_metric_unit(metric_wall_clock, 4000.0_real64, symbol)
    call check_eq(symbol, 'h', 'wall hours unit')
    call select_metric_unit(metric_wall_clock, 1.0e-9_real64, symbol)
    call check_eq(symbol, 'ns', 'wall ns unit')

    call select_metric_unit(metric_memory_peak_resident, 0.0_real64, symbol)
    call check_eq(symbol, 'B', 'memory zero unit B')
    call select_metric_unit(metric_memory_peak_resident, 512.0_real64, symbol)
    call check_eq(symbol, 'B', 'memory small unit B')
    call select_metric_unit(metric_memory_peak_resident, 1024.0_real64, symbol)
    call check_eq(symbol, 'KiB', 'memory KiB unit')
    call select_metric_unit(metric_memory_peak_resident, 3670016.0_real64, symbol)
    call check_eq(symbol, 'MiB', 'memory MiB unit')
    call select_metric_unit(metric_memory_peak_resident, 5368709120.0_real64, symbol)
    call check_eq(symbol, 'GiB', 'memory GiB unit')
    call select_metric_unit(metric_memory_peak_resident, 2199023255552.0_real64, symbol)
    call check_eq(symbol, 'TiB', 'memory TiB unit')

    call check_eq(format_metric_value(metric_wall_clock, 0.05_real64, 's'), &
                  '0.050', 'time seconds value precision 3')
    call check_eq(format_metric_value(metric_wall_clock, 0.0005_real64, 'ms'), &
                  '0.5', 'time ms value precision 1')
    call check_eq(format_metric_value(metric_wall_clock, 1.0_real64, 'ms'), &
                  '1000.0', 'time explicit ms precision 1')
    call check_eq(format_metric_value(metric_wall_clock, 120.0_real64, 'min'), &
                  '2.0', 'time explicit min precision 1')
    call check_eq(format_metric_value(metric_cpu, 0.5_real64, 'ms'), &
                  '500.0', 'cpu ms value precision 1')
    call check_eq(format_metric_value(metric_memory_peak_resident, &
                  3670016.0_real64, 'MiB'), '3.5', 'memory MiB value precision 1')
    call check_eq(format_metric_value(metric_memory_peak_resident, &
                  1024.0_real64, 'B'), '1024.0', 'memory B value precision 1')
    call check_eq(format_metric_value(metric_memory_peak_resident, &
                  0.0_real64, 'B'), '0.0', 'memory zero value')
    call check_eq(format_metric_value(metric_memory_peak_resident, &
                  2048.0_real64, 'KiB'), '2.0', 'memory KiB value precision 1')
  end subroutine test_units_and_formatting

  subroutine test_directions()
    call check_eq(metric_direction(metric_wall_clock, .true.), 'faster', &
                  'wall decrease faster')
    call check_eq(metric_direction(metric_wall_clock, .false.), 'slower', &
                  'wall increase slower')
    call check_eq(metric_direction(metric_cpu, .true.), 'faster', &
                  'cpu decrease faster')
    call check_eq(metric_direction(metric_user, .false.), 'slower', &
                  'user increase slower')
    call check_eq(metric_direction(metric_system, .true.), 'faster', &
                  'system decrease faster')
    call check_eq(metric_direction(metric_memory_peak_resident, .true.), 'less', &
                  'memory decrease less')
    call check_eq(metric_direction(metric_memory_peak_resident, .false.), 'more', &
                  'memory increase more')
    call check_eq(metric_direction(metric_cpu_cycles, .true.), 'less', &
                  'counter decrease less')
    call check_eq(metric_direction(metric_branch_misses, .false.), 'more', &
                  'counter increase more')
  end subroutine test_directions

  subroutine test_counter_selection_and_units()
    type(metric_selection_t), allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    call parse_metrics_selection('cpu_cycles,instructions,cache_references,' // &
         'cache_misses,branch_misses', selection, status, message)
    call check_int(status, 0, 'counter list status 0')
    call check_int(size(selection), 5, 'counter list count 5')
    call check_int(selection(1)%metric, metric_cpu_cycles, 'counter list first')
    call check_int(selection(2)%metric, metric_instructions, 'counter list second')
    call check_int(selection(3)%metric, metric_cache_references, 'counter list third')
    call check_int(selection(4)%metric, metric_cache_misses, 'counter list fourth')
    call check_int(selection(5)%metric, metric_branch_misses, 'counter list fifth')

    call expect_validation_error('cpu_cycles,cpu_cycles', &
         "Metric 'cpu_cycles' was selected more than once", 'duplicate counter metric')
    call expect_validation_error('cpu_cycles:count,cpu_cycles:B', &
         "Metric 'cpu_cycles' was selected more than once", &
         'duplicate counter metric with different units')

    call parse_metrics_selection('cpu_cycles:count,instructions:k,' // &
         'cache_references:M,cache_misses:B,branch_misses', selection, status, message)
    call check_int(status, 0, 'counter explicit units status 0')
    call check_int(size(selection), 5, 'counter explicit units count 5')
    call check_eq(selection(1)%unit_symbol, 'count', 'counter unit count symbol')
    call check_near(selection(1)%scale, 1.0_real64, 'counter unit count scale')
    call check_eq(selection(2)%unit_symbol, 'k', 'counter unit k symbol')
    call check_near(selection(2)%scale, 1.0e3_real64, 'counter unit k scale')
    call check_eq(selection(3)%unit_symbol, 'M', 'counter unit M symbol')
    call check_near(selection(3)%scale, 1.0e6_real64, 'counter unit M scale')
    call check_eq(selection(4)%unit_symbol, 'B', 'counter unit B symbol')
    call check_near(selection(4)%scale, 1.0e9_real64, 'counter unit B scale')
    call check_false(allocated(selection(5)%unit_symbol), 'counter no unit absent')
    call check_eq(metric_selection_symbol(selection(5)), 'count', &
                  'counter base symbol count')
    call check_near(metric_scaled_value(selection(4), 2.5e9_real64), 2.5_real64, &
                    'counter B scaled value')
  end subroutine test_counter_selection_and_units

  subroutine test_counter_unit_errors()
    character(len=:), allocatable :: micro, time_units, memory_units, counter_units

    micro = char(194) // char(181) // 's'
    time_units = 'ns, ' // micro // ', ms, s, min, h'
    memory_units = 'B, kB, MB, GB, TB, KiB, MiB, GiB, TiB'
    counter_units = 'count, k, M, B'
    call expect_validation_error('cpu_cycles:ms', &
         unit_error_message('ms', 'cpu_cycles', counter_units), 'counter rejects ms')
    call expect_validation_error('cpu_cycles:MiB', &
         unit_error_message('MiB', 'cpu_cycles', counter_units), 'counter rejects MiB')
    call expect_validation_error('cpu_cycles:us', &
         unit_error_message(micro, 'cpu_cycles', counter_units), &
         'counter rejects normalized us')
    call expect_validation_error('cpu_cycles:', &
         unit_error_message('', 'cpu_cycles', counter_units), 'counter empty unit')
    call expect_validation_error('time_wall_clock:count', &
         unit_error_message('count', 'time_wall_clock', time_units), &
         'time rejects count unit')
    call expect_validation_error('time_wall_clock:k', &
         unit_error_message('k', 'time_wall_clock', time_units), &
         'time rejects k unit')
    call expect_validation_error('time_wall_clock:M', &
         unit_error_message('M', 'time_wall_clock', time_units), &
         'time rejects M unit')
    call expect_validation_error('memory_peak_resident:count', &
         unit_error_message('count', 'memory_peak_resident', memory_units), &
         'memory rejects count unit')
    call expect_validation_error('memory_peak_resident:k', &
         unit_error_message('k', 'memory_peak_resident', memory_units), &
         'memory rejects k unit')
    call expect_validation_error('memory_peak_resident:M', &
         unit_error_message('M', 'memory_peak_resident', memory_units), &
         'memory rejects M unit')
    call check_eq(metric_unit_expected_text(metric_wall_clock), time_units, &
                  'expected time unit text')
    call check_eq(metric_unit_expected_text(metric_memory_peak_resident), memory_units, &
                  'expected memory unit text')
    call check_eq(metric_unit_expected_text(metric_cpu_cycles), counter_units, &
                  'expected counter unit text')
  end subroutine test_counter_unit_errors

  subroutine test_counter_units_and_formatting()
    character(len=:), allocatable :: symbol

    call select_metric_unit(metric_cpu_cycles, 0.0_real64, symbol)
    call check_eq(symbol, 'count', 'counter zero unit count')
    call select_metric_unit(metric_cpu_cycles, 999.0_real64, symbol)
    call check_eq(symbol, 'count', 'counter below k unit count')
    call select_metric_unit(metric_cpu_cycles, 1000.0_real64, symbol)
    call check_eq(symbol, 'k', 'counter k threshold unit k')
    call select_metric_unit(metric_instructions, 2000.0_real64, symbol)
    call check_eq(symbol, 'k', 'counter k unit')
    call select_metric_unit(metric_instructions, 1.0e6_real64, symbol)
    call check_eq(symbol, 'M', 'counter M threshold unit M')
    call select_metric_unit(metric_cache_references, 2.5e6_real64, symbol)
    call check_eq(symbol, 'M', 'counter M unit')
    call select_metric_unit(metric_cache_misses, 1.0e9_real64, symbol)
    call check_eq(symbol, 'B', 'counter B threshold unit B')
    call select_metric_unit(metric_branch_misses, 2.5e9_real64, symbol)
    call check_eq(symbol, 'B', 'counter B unit')
    call check_near(metric_unit_scale_for(metric_cpu_cycles, 'k'), 1.0e3_real64, &
                    'counter scale helper k')
    call check_near(metric_unit_scale_for(metric_cpu_cycles, 'M'), 1.0e6_real64, &
                    'counter scale helper M')
    call check_near(metric_unit_scale_for(metric_cpu_cycles, 'B'), 1.0e9_real64, &
                    'counter scale helper B')
    call check_eq(format_metric_value(metric_cpu_cycles, 500.0_real64, &
                  'count'), '500.0', 'counter count formatting')
    call check_eq(format_metric_value(metric_cpu_cycles, 1500.0_real64, &
                  'k'), '1.5', 'counter k formatting')
    call check_eq(format_metric_value(metric_cpu_cycles, 2.5e6_real64, &
                  'M'), '2.5', 'counter M formatting')
    call check_eq(format_metric_value(metric_cpu_cycles, 2.5e9_real64, &
                  'B'), '2.5', 'counter B formatting')
  end subroutine test_counter_units_and_formatting

  subroutine test_shared_change_and_factor_formatting()
    real(real64) :: sub, tiny_sub, nan, infinity, smallest_subnormal, negative_zero
    character(len=:), allocatable :: symbol, change_text

    sub = tiny(1.0_real64) / 2.0_real64
    tiny_sub = sub / 1.0e5_real64
    nan = ieee_value(0.0_real64, ieee_quiet_nan)
    infinity = ieee_value(0.0_real64, ieee_positive_inf)
    smallest_subnormal = transfer(1_int64, 0.0_real64)
    negative_zero = ieee_value(0.0_real64, ieee_negative_zero)

    call check_true(is_zero(0.0_real64), 'is zero at zero')
    call check_true(.not. is_zero(sub), 'is zero false at subnormal')
    call check_true(.not. is_zero(smallest_subnormal), &
                    'is zero false at smallest subnormal')
    call check_true(is_zero(negative_zero), 'is zero at negative zero')
    call check_true(ieee_signbit(negative_zero), 'negative zero sign bit')
    call check_true(.not. is_zero(1.0_real64), 'is zero nonzero')
    call select_metric_unit(metric_wall_clock, smallest_subnormal, symbol)
    call check_eq(symbol, 'ns', 'wall smallest subnormal unit ns')

    call check_eq(format_change_value(0.0_real64, 0.0_real64), 'N/A', &
                  'change N/A when baseline zero')
    call check_eq(format_change_value(0.0_real64, -0.0_real64), 'N/A', &
                  'change N/A when baseline negative zero')
    call check_eq(format_change_value(0.01_real64, 0.01_real64), '0.0%', &
                  'change rounded zero normalized')
    call check_eq(format_change_value(0.02_real64, 0.01_real64), '+100.0%', &
                  'change positive')
    call check_eq(format_change_value(0.005_real64, 0.01_real64), '-50.0%', &
                  'change negative')
    call check_eq(format_change_value(sub, sub), '0.0%', &
                  'change subnormal baseline nonzero')
    call check_eq(format_change_value(2.0_real64 * sub, sub), '+100.0%', &
                  'change subnormal baseline ratio')
    call check_eq(format_change_value(1.0_real64, nan), 'NaN%', &
                  'change NaN baseline')
    call check_eq(format_change_value(nan, 1.0_real64), 'NaN%', &
                  'change NaN current')
    call check_eq(format_change_value(1.0_real64, sub), '+inf%', &
                  'change positive infinity')
    call check_eq(format_change_value(1.0_real64, -sub), '-inf%', &
                  'change negative infinity')

    call check_eq(format_factor_value(0.01_real64, 0.0_real64, metric_wall_clock), '', &
                  'factor empty when baseline zero')
    call check_eq(format_factor_value(0.01_real64, -1.0_real64, metric_wall_clock), '', &
                  'factor empty when baseline negative')
    call check_eq(format_factor_value(0.01_real64, 0.01_real64, metric_wall_clock), '', &
                  'factor empty below threshold')
    call check_eq(format_factor_value(1.2999_real64, 1.0_real64, metric_wall_clock), '', &
                  'factor empty below 1.3 boundary')
    call check_eq(format_factor_value(130.0_real64, 100.0_real64, metric_wall_clock), &
                  '(1.3x slower)', 'factor 1.3 boundary slower')
    call check_eq(format_factor_value(0.7001_real64, 1.0_real64, metric_wall_clock), '', &
                  'factor empty above 0.7 boundary')
    call check_eq(format_factor_value(70.0_real64, 100.0_real64, metric_cpu), &
                  '(1.4x faster)', 'factor 0.7 boundary faster')
    call check_eq(format_factor_value(10.0_real64, 100.0_real64, metric_instructions), &
                  '(10.0x less)', 'factor counter decrease less')
    call check_eq(format_factor_value(1000.0_real64, 100.0_real64, &
                  metric_memory_peak_resident), '(10.0x more)', 'factor memory increase more')
    call check_eq(format_factor_value(0.0_real64, 1.0_real64, metric_wall_clock), &
                  '(' // char(226) // char(136) // char(158) // 'x faster)', &
                  'factor zero current infinite')
    call check_eq(format_factor_value(0.0_real64, 1.0_real64, metric_instructions), &
                  '(' // char(226) // char(136) // char(158) // 'x less)', &
                  'factor zero counter infinite less')
    call check_eq(format_factor_value(tiny_sub, sub, metric_wall_clock), &
                  '(100000.0x faster)', 'factor subnormal finite ratio')
    call check_eq(format_factor_value(infinity, 1.0_real64, metric_wall_clock), &
                  '(' // char(226) // char(136) // char(158) // 'x slower)', &
                  'factor infinite current')
    call check_eq(format_factor_value(nan, 1.0_real64, metric_wall_clock), '', &
                  'factor empty for NaN current')
    call check_eq(format_metric_value(metric_wall_clock, huge(1.0_real64), 'h'), &
                  '499359204128420987594097371823627218899908287048749236513871' // &
                  '566928292940697642260696350031975029859737377876807006377774' // &
                  '878368544557423530845803327958572366532682860995307556253339' // &
                  '045996221161407438024166808370347541168504135569095074419478' // &
                  '647109537068054658746685117374565927537255850158175485885729' // &
                  '99680.0', 'wall huge h formatting')
    change_text = format_change_value(1.0e300_real64, 1.0_real64)
    call check_true(len(change_text) > 64, 'change large finite length')
    call check_true(change_text(len(change_text) - 2:len(change_text)) == '.0%', &
                    'change large finite suffix')
  end subroutine test_shared_change_and_factor_formatting

  subroutine test_integer_to_text()
    call check_eq(integer_to_text(0), '0', 'integer text zero')
    call check_eq(integer_to_text(42), '42', 'integer text positive')
    call check_eq(integer_to_text(-42), '-42', 'integer text negative')
    call check_eq(integer_to_text(0_int64), '0', 'int64 text zero')
    call check_eq(integer_to_text(huge(0_int64)), '9223372036854775807', &
                  'int64 text max')
    call check_eq(integer_to_text(-huge(0_int64) - 1_int64), '-9223372036854775808', &
                  'int64 text min')
  end subroutine test_integer_to_text

  subroutine test_metric_availability()
    logical :: ok
    character(len=:), allocatable :: message

    call metric_ensure_available(metric_cpu_cycles, .false., platform_linux, ok, message)
    call check_true(ok, 'linux direct counter available')
    call check_eq(message, '', 'linux direct counter message empty')
    call metric_ensure_available(metric_cpu_cycles, .true., platform_linux, ok, message)
    call check_false(ok, 'linux shell counter unavailable')
    call check_eq(message, "Metric 'cpu_cycles' is unavailable when a shell is enabled", &
                  'linux shell counter message')
    call metric_ensure_available(metric_branch_misses, .false., platform_other, ok, message)
    call check_false(ok, 'other platform counter unavailable')
    call check_eq(message, "Metric 'branch_misses' is unavailable on this platform", &
                  'other platform counter message')
    call metric_ensure_available(metric_cpu_cycles, .false., platform_macos, ok, message)
    call check_true(ok, 'macOS direct cpu cycles available')
    call metric_ensure_available(metric_instructions, .false., platform_macos, ok, message)
    call check_true(ok, 'macOS direct instructions available')
    call metric_ensure_available(metric_cache_references, .false., platform_macos, &
                                 ok, message)
    call check_false(ok, 'macOS direct cache references unavailable')
    call check_eq(message, "Metric 'cache_references' is unavailable on macOS", &
                  'macOS cache references message')
    call metric_ensure_available(metric_branch_misses, .true., platform_macos, &
                                 ok, message)
    call check_false(ok, 'macOS shell branch misses unavailable')
    call check_eq(message, "Metric 'branch_misses' is unavailable when a shell is enabled", &
                  'macOS shell message precedes macOS message')
    call metric_ensure_available(metric_wall_clock, .true., platform_other, ok, message)
    call check_true(ok, 'time metric available on other platform')
    call metric_ensure_available(metric_memory_peak_resident, .true., platform_macos, &
                                 ok, message)
    call check_true(ok, 'memory metric available on macOS shell')
  end subroutine test_metric_availability

  subroutine test_post_collection_availability()
    type(metric_selection_t), allocatable :: selection(:)
    logical :: present(metric_count), ok
    character(len=:), allocatable :: message
    integer :: status

    call parse_metrics_selection('cpu_cycles,instructions', selection, status, message)
    call check_int(status, 0, 'post collection selection status 0')
    present = .true.
    present(metric_cpu_cycles) = .false.
    call check_metric_availability(selection, present, 'my command', .false., ok, message)
    call check_false(ok, 'post collection absent explicit counter fails')
    call check_eq(message, "Metric 'cpu_cycles' is unavailable for 'my command'. " // &
         'Check platform support and hardware-counter permissions.', &
         'post collection explicit message')
    call check_metric_availability(selection, present, 'my command', .true., ok, message)
    call check_true(ok, 'post collection skip unavailable passes')
    call check_eq(message, '', 'post collection skip message empty')
    present = .true.
    call check_metric_availability(selection, present, 'my command', .false., ok, message)
    call check_true(ok, 'post collection all present passes')
  end subroutine test_post_collection_availability

  subroutine expect_validation_error(text, expected_message, label)
    character(len=*), intent(in) :: text, expected_message, label
    type(metric_selection_t), allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    call parse_metrics_selection(text, selection, status, message)
    call check_int(status, 1, label // ' rejected with status 1')
    call check_int(size(selection), 0, label // ' selection empty')
    call check_eq(message, expected_message, label // ' message')
  end subroutine expect_validation_error

  function unknown_metric_message(name) result(message)
    character(len=*), intent(in) :: name
    character(len=:), allocatable :: message

    message = "Unknown metric '" // name // "'. Expected one of: time_wall_clock, " // &
         'time_cpu, time_user, time_system, memory_peak_resident, cpu_cycles, ' // &
         'instructions, cache_references, cache_misses, branch_misses'
  end function unknown_metric_message

  function unit_error_message(unit_name, metric_name, expected_units) result(message)
    character(len=*), intent(in) :: unit_name, metric_name, expected_units
    character(len=:), allocatable :: message

    message = "Unit '" // unit_name // "' is not valid for metric '" // metric_name // &
         "'. Expected one of: " // expected_units
  end function unit_error_message

  subroutine check_eq(actual, expected, label)
    character(len=*), intent(in) :: actual, expected, label
    if (actual == expected) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A)') 'FAIL: ', label
       write(error_unit, '(A,A,A)') '  actual  = [', actual, ']'
       write(error_unit, '(A,A,A)') '  expected= [', expected, ']'
       failures = failures + 1
    end if
  end subroutine check_eq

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

  subroutine check_near(actual, expected, label)
    real(real64), intent(in) :: actual, expected
    character(len=*), intent(in) :: label
    if (abs(actual - expected) <= max(abs(expected) * 1.0e-12_real64, 1.0e-30_real64)) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,ES24.16,A,ES24.16)') 'FAIL: ', label, &
             ' actual=', actual, ' expected=', expected
       failures = failures + 1
    end if
  end subroutine check_near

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

  subroutine check_false(condition, label)
    logical, intent(in) :: condition
    character(len=*), intent(in) :: label
    call check_true(.not. condition, label)
  end subroutine check_false

end program test_metrics
