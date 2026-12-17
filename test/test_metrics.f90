program test_metrics
  use, intrinsic :: iso_fortran_env, only: real64, output_unit, error_unit
  use metrics_mod, only: metric_wall_clock, metric_cpu, metric_user, metric_system, &
                         metric_memory_peak_resident, metric_count, &
                         parse_metrics_selection, metric_name, metric_label, &
                         metric_unit_symbol, metric_json_unit, metric_is_memory, &
                         metric_direction, select_metric_unit, &
                         format_metric_markdown_value, metric_from_name, &
                         metric_allowed_text
  implicit none

  integer :: failures

  failures = 0

  call test_metric_metadata()
  call test_selection_presets()
  call test_selection_lists()
  call test_selection_errors()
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
    integer, allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    call parse_metrics_selection('default', selection, status, message)
    call check_int(status, 0, 'preset default status 0')
    call check_eq(message, '', 'preset default message empty')
    call check_int(size(selection), 2, 'preset default count 2')
    call check_int(selection(1), metric_wall_clock, 'preset default first wall')
    call check_int(selection(2), metric_memory_peak_resident, 'preset default second memory')

    call parse_metrics_selection('time', selection, status, message)
    call check_int(status, 0, 'preset time status 0')
    call check_int(size(selection), 4, 'preset time count 4')
    call check_int(selection(1), metric_wall_clock, 'preset time first wall')
    call check_int(selection(2), metric_cpu, 'preset time second cpu')
    call check_int(selection(3), metric_user, 'preset time third user')
    call check_int(selection(4), metric_system, 'preset time fourth system')

    call parse_metrics_selection('all', selection, status, message)
    call check_int(status, 0, 'preset all status 0')
    call check_int(size(selection), 5, 'preset all count 5')
    call check_int(selection(5), metric_memory_peak_resident, 'preset all last memory')

    call parse_metrics_selection('  default  ', selection, status, message)
    call check_int(status, 0, 'preset trimmed default status 0')
    call check_int(size(selection), 2, 'preset trimmed default count 2')
  end subroutine test_selection_presets

  subroutine test_selection_lists()
    integer, allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    call parse_metrics_selection('memory_peak_resident,time_wall_clock', &
                                 selection, status, message)
    call check_int(status, 0, 'memory-first list status 0')
    call check_eq(message, '', 'memory-first list message empty')
    call check_int(size(selection), 2, 'memory-first list count 2')
    call check_int(selection(1), metric_memory_peak_resident, 'memory-first first memory')
    call check_int(selection(2), metric_wall_clock, 'memory-first second wall')

    call parse_metrics_selection('time_user,time_wall_clock,time_system,time_cpu', &
                                 selection, status, message)
    call check_int(status, 0, 'ordered list status 0')
    call check_int(size(selection), 4, 'ordered list count 4')
    call check_int(selection(1), metric_user, 'ordered list first user')
    call check_int(selection(2), metric_wall_clock, 'ordered list second wall')
    call check_int(selection(3), metric_system, 'ordered list third system')
    call check_int(selection(4), metric_cpu, 'ordered list fourth cpu')
  end subroutine test_selection_lists

  subroutine test_selection_errors()
    call expect_error('', 'empty selection')
    call expect_error('   ', 'whitespace selection')
    call expect_error('cpu_cycles', 'unknown metric')
    call expect_error('time_wall_clock,cpu_cycles', 'unknown second metric')
    call expect_error('time_wall_clock,time_wall_clock', 'duplicate metric')
    call expect_error('time_wall_clock,,time_cpu', 'empty element')
    call expect_error(',time_wall_clock', 'leading comma')
    call expect_error('time_wall_clock,', 'trailing comma')
    call expect_error('time_wall_clock:ms', 'time unit suffix')
    call expect_error('memory_peak_resident:B', 'memory unit suffix')
    call expect_error('default,time_cpu', 'preset default combined')
    call expect_error('time,time_wall_clock', 'preset time combined')
    call expect_error('all,time_wall_clock', 'preset all combined')
    call expect_error('time,time', 'preset time repeated')
    call expect_error('default,default', 'preset default repeated')
  end subroutine test_selection_errors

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

  subroutine expect_error(text, label)
    character(len=*), intent(in) :: text, label
    integer, allocatable :: selection(:)
    integer :: status
    character(len=:), allocatable :: message

    call parse_metrics_selection(text, selection, status, message)
    call check_true(status /= 0, label // ' rejected')
    call check_int(size(selection), 0, label // ' selection empty')
    call check_true(len(message) > 0, label // ' has message')
    call check_true(index(message, 'time_wall_clock') > 0 .and. &
                    index(message, 'memory_peak_resident') > 0, &
                    label // ' message names allowed metrics')
  end subroutine expect_error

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

end program test_metrics
