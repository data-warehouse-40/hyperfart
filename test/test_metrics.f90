program test_metrics
  use, intrinsic :: iso_fortran_env, only: real64, output_unit, error_unit
  use metrics_mod, only: metric_wall_clock, metric_cpu, metric_user, metric_system, &
                         metric_memory_peak_resident, metric_count, metric_selection_t, &
                         parse_metrics_selection, parse_metric_unit, metric_name, &
                         metric_label, metric_unit_symbol, metric_json_unit, &
                         metric_is_memory, metric_direction, metric_unit_scale, &
                         metric_selection_symbol, metric_scaled_value, &
                         select_metric_unit, format_metric_markdown_value, &
                         metric_from_name, metric_allowed_text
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

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, ' metrics assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') 'passed: metrics model'
contains

  subroutine test_metric_metadata()
    integer, parameter :: expected(metric_count) = [metric_wall_clock, metric_cpu, &
         metric_user, metric_system, metric_memory_peak_resident]

    call check_int(metric_count, 5, 'metric count is 5')
    call check_eq(metric_name(metric_wall_clock), 'time_wall_clock', 'name wall')
    call check_eq(metric_name(metric_cpu), 'time_cpu', 'name cpu')
    call check_eq(metric_name(metric_user), 'time_user', 'name user')
    call check_eq(metric_name(metric_system), 'time_system', 'name system')
    call check_eq(metric_name(metric_memory_peak_resident), 'memory_peak_resident', &
                  'name memory')
    call check_eq(metric_label(metric_wall_clock), 'Wall Time', 'label wall')
    call check_eq(metric_label(metric_cpu), 'CPU Time', 'label cpu')
    call check_eq(metric_label(metric_user), 'User Time', 'label user')
    call check_eq(metric_label(metric_system), 'System Time', 'label system')
    call check_eq(metric_label(metric_memory_peak_resident), 'Memory Peak Resident', &
                  'label memory')
    call check_eq(metric_unit_symbol(metric_wall_clock), 's', 'symbol wall')
    call check_eq(metric_unit_symbol(metric_memory_peak_resident), 'B', 'symbol memory')
    call check_eq(metric_json_unit(metric_wall_clock), 'second', 'json unit wall')
    call check_eq(metric_json_unit(metric_cpu), 'second', 'json unit cpu')
    call check_eq(metric_json_unit(metric_memory_peak_resident), 'byte', &
                  'json unit memory')
    call check_true(metric_is_memory(metric_memory_peak_resident), 'memory is memory')
    call check_true(.not. metric_is_memory(metric_wall_clock), 'wall is not memory')
    call check_int(metric_from_name('time_cpu'), metric_cpu, 'from name cpu')
    call check_int(metric_from_name('memory_peak_resident'), &
                   metric_memory_peak_resident, 'from name memory')
    call check_int(metric_from_name('cpu_cycles'), 0, 'from name unknown is 0')
    call check_int(size(expected), metric_count, 'canonical metric order size')
    call check_true(index(metric_allowed_text(), 'time_wall_clock') > 0, &
                    'allowed text lists wall')
    call check_true(index(metric_allowed_text(), 'memory_peak_resident') > 0, &
                    'allowed text lists memory')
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
    call check_int(size(selection), 5, 'preset all count 5')
    call check_int(selection(5)%metric, metric_memory_peak_resident, 'preset all last memory')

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
    call expect_counter_rejection('cpu_cycles', 'cpu_cycles', 'counter metric rejected')
    call expect_counter_rejection('time_wall_clock,cpu_cycles', 'cpu_cycles', &
                                 'counter second metric rejected')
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

    call check_eq(format_metric_markdown_value(metric_wall_clock, 0.05_real64, 's'), &
                  '0.050', 'time seconds value precision 3')
    call check_eq(format_metric_markdown_value(metric_wall_clock, 0.0005_real64, 'ms'), &
                  '0.5', 'time ms value precision 1')
    call check_eq(format_metric_markdown_value(metric_wall_clock, 1.0_real64, 'ms'), &
                  '1000.0', 'time explicit ms precision 1')
    call check_eq(format_metric_markdown_value(metric_wall_clock, 120.0_real64, 'min'), &
                  '2.0', 'time explicit min precision 1')
    call check_eq(format_metric_markdown_value(metric_cpu, 0.5_real64, 'ms'), &
                  '500.0', 'cpu ms value precision 1')
    call check_eq(format_metric_markdown_value(metric_memory_peak_resident, &
                  3670016.0_real64, 'MiB'), '3.5', 'memory MiB value precision 1')
    call check_eq(format_metric_markdown_value(metric_memory_peak_resident, &
                  1024.0_real64, 'B'), '1024.0', 'memory B value precision 1')
    call check_eq(format_metric_markdown_value(metric_memory_peak_resident, &
                  0.0_real64, 'B'), '0.0', 'memory zero value')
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
  end subroutine test_directions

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

  subroutine expect_counter_rejection(text, counter_name, label)
    character(len=*), intent(in) :: text, counter_name, label
    type(metric_selection_t), allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    call parse_metrics_selection(text, selection, status, message)
    call check_int(status, 3, label // ' rejected with status 3')
    call check_int(size(selection), 0, label // ' selection empty')
    call check_eq(message, "unknown metric '" // counter_name // &
                 "'; allowed metrics: " // metric_allowed_text(), label // ' message')
  end subroutine expect_counter_rejection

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
