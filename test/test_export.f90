program test_export
  use, intrinsic :: iso_c_binding, only: c_int
  use, intrinsic :: iso_fortran_env, only: real64, int64, output_unit, error_unit
  use, intrinsic :: ieee_arithmetic, only: ieee_value, ieee_negative_zero, &
       ieee_signbit, ieee_is_finite
  use report_mod, only: command_result_t, render_report, print_results, &
                        warning_fast_shell_message, warning_ignored_failure_message, &
                        warning_initial_outlier_message, format_warning_line, &
                        format_display_value, &
                        should_warn_fast_shell, should_warn_ignored_failure, &
                        format_retained_ci_value
  use metrics_mod, only: metric_count, metric_wall_clock, metric_cpu, metric_user, &
                         metric_system, metric_memory_peak_resident, metric_cpu_cycles, &
                         metric_branch_misses, metric_selection_t, parse_metrics_selection, &
                         format_change_value, format_factor_value
  use export_mod, only: json_escape, csv_field, format_number, format_display_number, &
                        format_utc, markdown_command, format_markdown, format_json, &
                        format_csv, format_asciidoc, format_orgmode, write_json_export, &
                        write_csv_export, create_export_file
  use posix_mod, only: path_exists
  implicit none

  interface
    function c_fcntl_getfd(fd, command) bind(c, name="fcntl") result(rc)
      import :: c_int
      integer(c_int), value :: fd, command
      integer(c_int) :: rc
    end function c_fcntl_getfd
  end interface

  integer :: failures

  failures = 0

  call test_json_escape()
  call test_csv_quoting()
  call test_utc()
  call test_markdown_commands()
  call test_markdown_table()
  call test_markdown_factor_thresholds()
  call test_single_run()
  call test_micro_unit()
  call test_json_csv_fragments()
  call test_parameter_exports()
  call test_exit_codes_json()
  call test_long_exports()
  call test_markdown_metric_primary()
  call test_selected_csv_and_json()
  call test_command_names_exports()
  call test_environment_exports()
  call test_special_character_exports()
  call test_unit_scaled_csv()
  call test_unit_scaled_markdown()
  call test_unit_scaled_report()
  call test_default_report_bytes()
  call test_report_table_retained_and_warnings()
  call test_counter_json_schema()
  call test_counter_csv_columns()
  call test_counter_incomplete_exports()
  call test_counter_report_and_markdown()
  call test_asciidoc_orgmode_tables()
  call test_markup_unavailable()
  call test_number_notation()
  call test_number_notation_formats()
  call test_decimal_property_corpus()
  call test_export_release_cycles()

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, ' export assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') 'passed: export formatting'

contains

  subroutine test_json_escape()
    call check_eq(json_escape('a"b\c'), 'a\"b\\c', 'json escape quote and backslash')
    call check_eq(json_escape('a' // achar(10) // 'b'), 'a\nb', 'json escape newline')
    call check_eq(json_escape('a' // achar(9) // 'b'), 'a\tb', 'json escape tab')
    call check_eq(json_escape('a' // achar(1) // 'b'), 'a\u0001b', 'json escape control 0x01')
    call check_eq(json_escape(char(195) // char(169)), char(195) // char(169), &
                  'json passes bytes above 0x7f unchanged')
  end subroutine test_json_escape

  subroutine test_csv_quoting()
    call check_eq(csv_field('plain'), 'plain', 'csv plain field unquoted')
    call check_eq(csv_field('a,b'), '"a,b"', 'csv comma field quoted')
    call check_eq(csv_field('a"b'), '"a""b"', 'csv quote field doubled')
    call check_eq(csv_field('a' // achar(10) // 'b'), '"a' // achar(10) // 'b"', &
                  'csv newline field quoted')
    call check_eq(csv_field('a' // achar(13) // 'b'), '"a' // achar(13) // 'b"', &
                  'csv carriage return field quoted')
    call check_eq(csv_field('a""b'), '"a""""b"', 'csv doubled quotes')
  end subroutine test_csv_quoting

  subroutine test_utc()
    call check_eq(format_utc(0_int64), '1970-01-01T00:00:00Z', 'UTC epoch 0')
    call check_eq(format_utc(951782400_int64), '2000-02-29T00:00:00Z', &
                  'UTC leap day 2000-02-29')
    call check_eq(format_utc(1582934400_int64), '2020-02-29T00:00:00Z', &
                  'UTC leap day 2020-02-29')
  end subroutine test_utc

  subroutine test_markdown_commands()
    call check_eq(markdown_command('echo `uname`'), '`` echo `uname` ``', &
                  'markdown wrap single backtick')
    call check_eq(markdown_command('echo ``quoted``'), '``` echo ``quoted`` ```', &
                  'markdown wrap two backticks')
    call check_eq(markdown_command("`` `quoted` ``"), "``` `` `quoted` `` ```", &
                  'markdown wrap quoted backtick')
    call check_eq(markdown_command('`'), '`` ` ``', 'markdown wrap lone backtick')
    call check_eq(markdown_command('echo ```'), '```` echo ``` ````', &
                  'markdown wrap three backticks')
    call check_eq(markdown_command(' echo `uname` '), '``  echo `uname`  ``', &
                  'markdown preserve surrounding spaces')
    call check_eq(markdown_command('echo a|b'), '`echo a\|b`', &
                  'markdown escape pipe in command')
  end subroutine test_markdown_commands

  subroutine test_markdown_table()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: expected, actual

    allocate(results(2))
    results(1)%command_text = 'sleep 0.1'
    call set_metrics(results(1), [0.09_real64, 0.10_real64, 0.14_real64], &
         0.11_real64, 0.026457513110645905_real64, 0.10_real64, 0.09_real64, 0.14_real64)
    results(2)%command_text = 'sleep 2'
    call set_metrics(results(2), [2.0_real64, 3.0_real64, 4.0_real64], &
         3.0_real64, 1.0_real64, 3.0_real64, 2.0_real64, 4.0_real64)

    expected = '| Command | Mean Wall Time [ms] | Change | Factor |' // achar(10) // &
               '|:---|---:|---:|:---|' // achar(10) // &
               '| `sleep 0.1` | 110.0 ' // char(194) // char(177) // &
               ' 26.5 |  |  |' // achar(10) // &
               '| `sleep 2` | 3000.0 ' // char(194) // char(177) // &
               ' 1000.0 | +2627.3% | (27.3x slower) |' // achar(10)
    actual = format_markdown(results)
    call check_eq(actual, expected, 'markdown table fixture ms')
  end subroutine test_markdown_table

  subroutine test_markdown_factor_thresholds()
    type(command_result_t) :: results(7)
    character(len=:), allocatable :: actual
    integer :: i
    real(real64), parameter :: values(7) = [1.0_real64, 0.699_real64, 0.7_real64, &
         0.701_real64, 1.299_real64, 1.3_real64, 1.301_real64]
    character(len=10), parameter :: names(7) = [character(len=10) :: &
         'reference', 'below', 'lower', 'inside-low', 'inside-hi', 'upper', 'above']

    do i = 1, size(results)
       results(i)%command_text = trim(names(i))
       call set_metrics(results(i), [values(i)], values(i), 0.0_real64, &
                        values(i), values(i), values(i))
    end do
    actual = format_markdown(results)
    call check_contains(actual, '| `below` | 0.699 | -30.1% | (1.4x faster) |', &
                        'markdown factor below lower threshold')
    call check_contains(actual, '| `lower` | 0.700 | -30.0% | (1.4x faster) |', &
                        'markdown factor at lower threshold')
    call check_contains(actual, '| `inside-low` | 0.701 | -29.9% |  |', &
                        'markdown factor just above lower threshold is empty')
    call check_contains(actual, '| `inside-hi` | 1.299 | +29.9% |  |', &
                        'markdown factor just below upper threshold is empty')
    call check_contains(actual, '| `upper` | 1.300 | +30.0% | (1.3x slower) |', &
                        'markdown factor at upper threshold')
    call check_contains(actual, '| `above` | 1.301 | +30.1% | (1.3x slower) |', &
                        'markdown factor above upper threshold')
  end subroutine test_markdown_factor_thresholds

  subroutine test_single_run()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: expected, actual

    allocate(results(1))
    results(1)%command_text = 'sleep 0.001'
    call set_metrics(results(1), [0.0014_real64], &
         0.0014_real64, 0.0_real64, 0.0014_real64, 0.0014_real64, 0.0014_real64)

    expected = '| Command | Mean Wall Time [ms] | Change | Factor |' // achar(10) // &
               '|:---|---:|---:|:---|' // achar(10) // &
               '| `sleep 0.001` | 1.4 |  |  |' // achar(10)
    actual = format_markdown(results)
    call check_eq(actual, expected, 'markdown single-run row omits stddev')
  end subroutine test_single_run

  subroutine test_micro_unit()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: expected, actual

    allocate(results(1))
    results(1)%command_text = 'sleep'
    call set_metrics(results(1), [0.00005_real64], &
         0.00005_real64, 0.0_real64, 0.00005_real64, 0.00005_real64, 0.00005_real64)

    expected = '| Command | Mean Wall Time [' // char(194) // char(181) // 's] | Change | Factor |' // &
               achar(10) // '|:---|---:|---:|:---|' // achar(10) // &
               '| `sleep` | 50.0 |  |  |' // achar(10)
    actual = format_markdown(results)
    call check_eq(actual, expected, 'markdown unit selection uses micro sign')
  end subroutine test_micro_unit

  subroutine test_json_csv_fragments()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: json_text, csv_text

    allocate(results(2))
    results(1)%command_text = 'echo "a"'
    call set_metrics(results(1), [0.5_real64, 1.5_real64], &
         1.0_real64, sqrt(0.5_real64), 1.0_real64, 0.5_real64, 1.5_real64)
    results(2)%command_text = 'cmd,b'
    call set_metrics(results(2), [2.0_real64], &
         2.0_real64, 0.0_real64, 2.0_real64, 2.0_real64, 2.0_real64)

    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    call check_contains(json_text, '"schema_version": 2', 'json schema_version 2')
    call check_contains(json_text, '"hyperfart_version": "0.1.0"', 'json hyperfart_version')
    call check_contains(json_text, '"start_time": "2026-01-01T00:00:00Z"', 'json start_time')
    call check_contains(json_text, '"os": "Linux"', 'json platform os')
    call check_contains(json_text, '"architecture": "x86_64"', 'json platform architecture')
    call check_contains(json_text, '"primary_metric": "time_wall_clock"', 'json primary_metric')
    call check_contains(json_text, '"command": "echo \"a\"",', 'json command escaping')
    call check_contains(json_text, '"count": 2', 'json count 2')
    call check_contains(json_text, '"count": 1', 'json count 1')
    call check_contains(json_text, '"stddev": null', 'json stddev null for count 1')
    call check_contains(json_text, '"stddev": 0.7071067811865476', &
                        'json numeric stddev present')
    call check_contains(json_text, '"time_wall_clock": {', 'json has wall metric')
    call check_contains(json_text, '"time_cpu": {', 'json has cpu metric')
    call check_contains(json_text, '"time_user": {', 'json has user metric')
    call check_contains(json_text, '"time_system": {', 'json has system metric')
    call check_contains(json_text, '"memory_peak_resident": {', 'json has memory metric')
    call check_contains(json_text, '"unit": "byte"', 'json memory unit is byte')
    call check_int(count_occurrences(json_text, '"memory_peak_resident": {'), 5, &
                   'json emits memory metric in every measurement and summary')

    csv_text = format_csv(results)
    call check_contains(csv_text, &
         'command,time_wall_clock_unit,time_wall_clock_mean,time_wall_clock_stddev,' // &
         'time_wall_clock_median,time_wall_clock_min,time_wall_clock_max,' // &
         'memory_peak_resident_unit,memory_peak_resident_mean,' // &
         'memory_peak_resident_stddev,memory_peak_resident_median,' // &
         'memory_peak_resident_min,memory_peak_resident_max' // achar(10), &
         'csv default header')
    call check_contains(csv_text, '"echo ""a""",s,', 'csv quote command field')
    call check_contains(csv_text, '"cmd,b",s,', 'csv comma command field')
    call check_contains(csv_text, ',,', 'csv empty stddev field for count 1')
    call check_contains(csv_text, ',B,', 'csv default includes memory unit column')
    call check_eq(format_number(0.0_real64), '0.0', 'json number format zero')
    call check_eq(format_number(123.0_real64), '123.0', 'json number format integral')
    call check_eq(format_number(0.123_real64), '0.123', 'json number format decimal')
    call check_eq(format_number(0.000332658_real64), '0.000332658', &
                  'json number format small decimal')
    call check_eq(format_number(216813.0_real64), '216813.0', &
                  'json number format counter summary')
    call check_eq(format_display_number(0.0_real64), '0', 'csv number format zero')
    call check_eq(format_display_number(123.0_real64), '123', 'csv number format integral')
    call check_eq(format_display_number(1024.0_real64), '1024', &
                  'csv number format memory integral')
    call check_eq(format_display_number(0.123_real64), '0.123', &
                  'csv number format decimal')
    call check_eq(format_display_number(0.000332658_real64), '0.000332658', &
                  'csv number format small decimal')
    if (index(format_number(0.0501234567890123_real64), 'D') > 0) then
       call fail('number format has no D exponent')
    else
       call pass('number format has no D exponent')
    end if
  end subroutine test_json_csv_fragments

  subroutine test_parameter_exports()
    type(command_result_t), allocatable :: results(:)
    type(command_result_t), allocatable :: plain(:)
    character(len=:), allocatable :: json_text, csv_text, md_text
    integer :: pos_measurements, pos_parameters, pos_summary, pos_a, pos_z

    allocate(results(2))
    results(1)%command_text = 'true'
    results(1)%display_text = 'true (z = 1, a = 2)'
    allocate(results(1)%parameters(2))
    results(1)%parameters(1)%name = 'z'
    results(1)%parameters(1)%value = 'a"b'
    results(1)%parameters(2)%name = 'a'
    results(1)%parameters(2)%value = '1,2'
    call set_metrics(results(1), [0.5_real64, 1.5_real64], &
         1.0_real64, sqrt(0.5_real64), 1.0_real64, 0.5_real64, 1.5_real64)

    results(2)%command_text = 'true'
    results(2)%display_text = 'true (z = 2, a = 3)'
    allocate(results(2)%parameters(2))
    results(2)%parameters(1)%name = 'z'
    results(2)%parameters(1)%value = 'c'
    results(2)%parameters(2)%name = 'a'
    results(2)%parameters(2)%value = '3'
    call set_metrics(results(2), [2.0_real64], &
         2.0_real64, 0.0_real64, 2.0_real64, 2.0_real64, 2.0_real64)

    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    pos_measurements = index(json_text, '"measurements"')
    pos_parameters = index(json_text, '"parameters"')
    pos_summary = index(json_text, '"summary"')
    call check_true(pos_parameters > pos_measurements .and. pos_parameters < pos_summary, &
                    'json parameters between measurements and summary')
    pos_a = index(json_text, '"a": {')
    pos_z = index(json_text, '"z": {')
    call check_true(pos_a > 0 .and. pos_z > 0 .and. pos_a < pos_z, &
                    'json parameter keys sorted ascending')
    call check_contains(json_text, '"a": {' // achar(10) // &
         '          "value": "1,2"', 'json parameter a value escaped shape')
    call check_contains(json_text, '"z": {' // achar(10) // &
         '          "value": "a\"b"', 'json parameter z value quote escaped')
    call check_contains(json_text, '"command": "true"', 'json parameter command uses command text')

    csv_text = format_csv(results)
    call check_contains(csv_text, 'memory_peak_resident_max,parameter_a,parameter_z' // achar(10), &
                        'csv parameter header sorted names')
    call check_contains(csv_text, ',"1,2","a""b"' // achar(10), &
                        'csv parameter values escaped')
    call check_contains(csv_text, ',3,c' // achar(10), 'csv second row parameter values')

    md_text = format_markdown(results)
    call check_contains(md_text, '| `true (z = 1, a = 2)` |', &
                        'markdown uses display text with unused suffix')
    call check_contains(md_text, '| `true (z = 2, a = 3)` |', &
                        'markdown second display text')

    allocate(plain(1))
    plain(1)%command_text = 'true'
    call set_metrics(plain(1), [1.0_real64], &
         1.0_real64, 0.0_real64, 1.0_real64, 1.0_real64, 1.0_real64)
    json_text = format_json(plain, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    if (index(json_text, '"parameters"') == 0) then
       call pass('json omits parameters when empty')
    else
       call fail('json omits parameters when empty')
    end if
    csv_text = format_csv(plain)
    if (index(csv_text, 'parameter_') == 0) then
       call pass('csv omits parameter columns when empty')
    else
       call fail('csv omits parameter columns when empty')
    end if
    md_text = format_markdown(plain)
    call check_contains(md_text, '| `true` |', 'markdown falls back to command text')
  end subroutine test_parameter_exports

  subroutine test_exit_codes_json()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: json_text

    allocate(results(1))
    results(1)%command_text = 'cmd'
    results(1)%exit_codes = [0, 5, 137]
    call set_metrics(results(1), [0.1_real64, 0.2_real64, 0.3_real64], &
         0.2_real64, 0.1_real64, 0.2_real64, 0.1_real64, 0.3_real64)

    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    call check_contains(json_text, '"exit_code": 0', 'json exit_code 0 from stored codes')
    call check_contains(json_text, '"exit_code": 5', 'json exit_code 5 from stored codes')
    call check_contains(json_text, '"exit_code": 137', &
                        'json exit_code 137 for signal termination')
    if (index(json_text, '"exit_code": null') == 0) then
       call pass('json does not write null exit_code for mapped signal')
    else
       call fail('json does not write null exit_code for mapped signal')
    end if

    deallocate(results)
    allocate(results(1))
    results(1)%command_text = 'cmd'
    call set_metrics(results(1), [0.5_real64], &
         0.5_real64, 0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)
    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    call check_contains(json_text, '"exit_code": 0', 'json exit_code fallback 0 when unallocated')
    if (index(json_text, '"exit_code": null') == 0) then
       call pass('json fallback has no null exit code')
    else
       call fail('json fallback has no null exit code')
    end if
  end subroutine test_exit_codes_json

  subroutine test_long_exports()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: json_text, csv_text, md_text
    character(len=:), allocatable :: escaped_command, first_block, last_block
    character(len=:), allocatable :: expected_csv, expected_md
    character(len=:), allocatable :: tmp_path, written, expected
    character(len=:), allocatable :: message
    integer :: first_position, last_position, status, pos_written, pos_expected
    logical :: read_ok

    allocate(results(3))
    call fill_long_results(results)

    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    csv_text = format_csv(results)
    md_text = format_markdown(results)

    escaped_command = 'echo \"a\"\\path|`tick`\n' // &
                      'x\u0001' // char(195) // char(169) // ',b'
    call check_contains(json_text, '"command": "' // escaped_command // '",', &
                        'json long first command escaping')
    call check_contains(json_text, '"count": 1000', 'json long measurement count 1000')
    call check_int(count_occurrences(json_text, '"exit_code": 0'), 1002, &
                   'json long exit_code 0 count')
    call check_contains(json_text, '"exit_code": 5', 'json long exit_code 5')
    call check_contains(json_text, '"exit_code": 137', 'json long exit_code 137')
    call check_contains(json_text, &
         '          "value": "a\"b\nc"' // achar(10), &
         'json long parameter value escaping')

    first_block = expected_measurement(results(3)%metrics(metric_wall_clock)%samples(1), '0')
    last_block = expected_measurement(results(3)%metrics(metric_wall_clock)%samples(1000), '0')
    first_position = index(json_text, first_block)
    last_position = index(json_text, last_block)
    call check_true(first_position > 0, 'json long first measurement present')
    call check_true(last_position > first_position .and. first_position > 0, &
                    'json long last measurement follows first')
    call check_int(len(json_text), 569233, 'json long fixture length unchanged')

    expected_csv = 'command,time_wall_clock_unit,time_wall_clock_mean,' // &
         'time_wall_clock_stddev,time_wall_clock_median,' // &
         'time_wall_clock_min,time_wall_clock_max,' // &
         'memory_peak_resident_unit,memory_peak_resident_mean,' // &
         'memory_peak_resident_stddev,memory_peak_resident_median,' // &
         'memory_peak_resident_min,memory_peak_resident_max' // achar(10) // &
         '"echo ""a""\path|`tick`' // achar(10) // 'x' // achar(1) // &
         char(195) // char(169) // ',b",s,' // &
         format_display_number(results(1)%metrics(metric_wall_clock)%mean) // ',' // &
         format_display_number(results(1)%metrics(metric_wall_clock)%stddev) // ',' // &
         format_display_number(results(1)%metrics(metric_wall_clock)%median) // ',' // &
         format_display_number(results(1)%metrics(metric_wall_clock)%minimum) // ',' // &
         format_display_number(results(1)%metrics(metric_wall_clock)%maximum) // &
         ',B,' // &
         format_display_number(results(1)%metrics(metric_memory_peak_resident)%mean) // ',' // &
         format_display_number(results(1)%metrics(metric_memory_peak_resident)%stddev) // ',' // &
         format_display_number(results(1)%metrics(metric_memory_peak_resident)%median) // ',' // &
         format_display_number(results(1)%metrics(metric_memory_peak_resident)%minimum) // ',' // &
         format_display_number(results(1)%metrics(metric_memory_peak_resident)%maximum) // achar(10) // &
         '"cmd,b ""quoted""",s,' // format_display_number(results(2)%metrics(metric_wall_clock)%mean) // ',,' // &
         format_display_number(results(2)%metrics(metric_wall_clock)%median) // ',' // &
         format_display_number(results(2)%metrics(metric_wall_clock)%minimum) // ',' // &
         format_display_number(results(2)%metrics(metric_wall_clock)%maximum) // &
         ',B,' // format_display_number(results(2)%metrics(metric_memory_peak_resident)%mean) // ',,' // &
         format_display_number(results(2)%metrics(metric_memory_peak_resident)%median) // ',' // &
         format_display_number(results(2)%metrics(metric_memory_peak_resident)%minimum) // ',' // &
         format_display_number(results(2)%metrics(metric_memory_peak_resident)%maximum) // achar(10) // &
         'many,s,' // format_display_number(results(3)%metrics(metric_wall_clock)%mean) // ',' // &
         format_display_number(results(3)%metrics(metric_wall_clock)%stddev) // ',' // &
         format_display_number(results(3)%metrics(metric_wall_clock)%median) // ',' // &
         format_display_number(results(3)%metrics(metric_wall_clock)%minimum) // ',' // &
         format_display_number(results(3)%metrics(metric_wall_clock)%maximum) // &
         ',B,' // format_display_number(results(3)%metrics(metric_memory_peak_resident)%mean) // ',' // &
         format_display_number(results(3)%metrics(metric_memory_peak_resident)%stddev) // ',' // &
         format_display_number(results(3)%metrics(metric_memory_peak_resident)%median) // ',' // &
         format_display_number(results(3)%metrics(metric_memory_peak_resident)%minimum) // ',' // &
         format_display_number(results(3)%metrics(metric_memory_peak_resident)%maximum) // achar(10)
    call check_eq(csv_text, expected_csv, 'csv long fixture bytes unchanged')

    expected_md = '| Command | Mean Wall Time [s] | Change | Factor |' // achar(10) // &
         '|:---|---:|---:|:---|' // achar(10) // &
         '| `` echo "a"\path\|`tick`' // achar(10) // 'x' // achar(1) // &
         char(195) // char(169) // ',b `` | 1.417 ' // char(194) // char(177) // &
         ' 0.879 |  |  |' // achar(10) // &
         '| `cmd,b "quoted" (z = a"b, a = 1,2)` | 2.000 | +41.2% | (1.4x slower) |' // &
         achar(10) // &
         '| `many` | 0.050 ' // char(194) // char(177) // &
         ' 0.029 | -96.5% | (28.3x faster) |' // achar(10)
    call check_eq(md_text, expected_md, 'markdown long fixture bytes unchanged')

    tmp_path = temp_export_path()
    call write_json_export(results, 0_int64, tmp_path, status, message)
    call check_int(status, 0, 'streaming write_json_export status 0')
    call check_true(len(message) == 0, 'streaming write_json_export message empty')
    call read_text_file(tmp_path, written, read_ok)
    call check_true(read_ok, 'streaming write_json_export file readable')
    call check_true(len(written) > 65536, 'streaming write_json_export spans chunks')
    call check_contains(written, '"start_time": "1970-01-01T00:00:00Z"', &
                        'streaming write_json_export start time')
    expected = format_json(results, '1970-01-01T00:00:00Z', 'os', 'arch')
    pos_written = index(written, '  "results": [')
    pos_expected = index(expected, '  "results": [')
    if (pos_written > 0 .and. pos_expected > 0) then
       call check_eq(written(pos_written:), expected(pos_expected:), &
                     'streaming write_json_export results match format_json')
    else
       call fail('streaming write_json_export results match format_json')
    end if
    call remove_file(tmp_path)
  end subroutine test_long_exports

  subroutine test_markdown_metric_primary()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: expected, actual

    allocate(results(2))
    results(1)%command_text = 'small'
    results(2)%command_text = 'large'
    call set_metric(results(1), metric_memory_peak_resident, [3670016.0_real64], &
         3670016.0_real64, 0.0_real64, 3670016.0_real64, 3670016.0_real64, 3670016.0_real64)
    call set_metric(results(1), metric_wall_clock, [0.1_real64], &
         0.1_real64, 0.0_real64, 0.1_real64, 0.1_real64, 0.1_real64)
    call set_metric(results(2), metric_memory_peak_resident, [7340032.0_real64], &
         7340032.0_real64, 0.0_real64, 7340032.0_real64, 7340032.0_real64, 7340032.0_real64)
    call set_metric(results(2), metric_wall_clock, [0.2_real64], &
         0.2_real64, 0.0_real64, 0.2_real64, 0.2_real64, 0.2_real64)

    expected = '| Command | Mean Memory [MiB] | Change | Factor |' // &
               achar(10) // '|:---|---:|---:|:---|' // achar(10) // &
               '| `small` | 3.5 |  |  |' // achar(10) // &
               '| `large` | 7.0 | +100.0% | (2.0x more) |' // achar(10)
    actual = format_markdown(results, metric_memory_peak_resident)
    call check_eq(actual, expected, 'markdown memory primary header values and more')

    deallocate(results)
    allocate(results(2))
    results(1)%command_text = 'large'
    results(2)%command_text = 'small'
    call set_metric(results(1), metric_memory_peak_resident, [7340032.0_real64], &
         7340032.0_real64, 0.0_real64, 7340032.0_real64, 7340032.0_real64, 7340032.0_real64)
    call set_metric(results(2), metric_memory_peak_resident, [3670016.0_real64], &
         3670016.0_real64, 0.0_real64, 3670016.0_real64, 3670016.0_real64, 3670016.0_real64)
    expected = '| Command | Mean Memory [MiB] | Change | Factor |' // &
               achar(10) // '|:---|---:|---:|:---|' // achar(10) // &
               '| `large` | 7.0 |  |  |' // achar(10) // &
               '| `small` | 3.5 | -50.0% | (2.0x less) |' // achar(10)
    actual = format_markdown(results, metric_memory_peak_resident)
    call check_eq(actual, expected, 'markdown memory primary less direction')

    deallocate(results)
    allocate(results(2))
    results(1)%command_text = 'one'
    results(2)%command_text = 'two'
    call set_metric(results(1), metric_cpu, [0.005_real64], &
         0.005_real64, 0.0_real64, 0.005_real64, 0.005_real64, 0.005_real64)
    call set_metric(results(2), metric_cpu, [0.015_real64], &
         0.015_real64, 0.0_real64, 0.015_real64, 0.015_real64, 0.015_real64)
    expected = '| Command | Mean CPU time [ms] | Change | Factor |' // &
               achar(10) // '|:---|---:|---:|:---|' // achar(10) // &
               '| `one` | 5.0 |  |  |' // achar(10) // &
               '| `two` | 15.0 | +200.0% | (3.0x slower) |' // achar(10)
    actual = format_markdown(results, metric_cpu)
    call check_eq(actual, expected, 'markdown cpu primary header values and slower')
  end subroutine test_markdown_metric_primary

  subroutine test_selected_csv_and_json()
    type(command_result_t), allocatable :: results(:)
    type(metric_selection_t), allocatable :: selection(:)
    character(len=:), allocatable :: json_text, csv_text, expected_csv, message
    integer :: status

    allocate(results(1))
    results(1)%command_text = 'cmd'
    call set_metric(results(1), metric_memory_peak_resident, [2048.0_real64], &
         2048.0_real64, 0.0_real64, 2048.0_real64, 2048.0_real64, 2048.0_real64)
    call set_metric(results(1), metric_wall_clock, [0.5_real64], &
         0.5_real64, 0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)
    call set_metric(results(1), metric_cpu, [0.25_real64], &
         0.25_real64, 0.0_real64, 0.25_real64, 0.25_real64, 0.25_real64)
    call set_metric(results(1), metric_user, [0.2_real64], &
         0.2_real64, 0.0_real64, 0.2_real64, 0.2_real64, 0.2_real64)
    call set_metric(results(1), metric_system, [0.05_real64], &
         0.05_real64, 0.0_real64, 0.05_real64, 0.05_real64, 0.05_real64)

    call parse_metrics_selection('memory_peak_resident,time_wall_clock', &
                                 selection, status, message)
    call check_int(status, 0, 'selected CSV metrics parse status 0')
    csv_text = format_csv(results, selection)
    expected_csv = 'command,memory_peak_resident_unit,memory_peak_resident_mean,' // &
         'memory_peak_resident_stddev,memory_peak_resident_median,' // &
         'memory_peak_resident_min,memory_peak_resident_max,' // &
         'time_wall_clock_unit,time_wall_clock_mean,time_wall_clock_stddev,' // &
         'time_wall_clock_median,time_wall_clock_min,time_wall_clock_max' // achar(10) // &
         'cmd,B,' // format_display_number(2048.0_real64) // ',,' // &
         format_display_number(2048.0_real64) // ',' // format_display_number(2048.0_real64) // ',' // &
         format_display_number(2048.0_real64) // ',s,' // format_display_number(0.5_real64) // ',,' // &
         format_display_number(0.5_real64) // ',' // format_display_number(0.5_real64) // ',' // &
         format_display_number(0.5_real64) // achar(10)
    call check_eq(csv_text, expected_csv, 'csv selected metrics order and units')

    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64', &
                            metric_memory_peak_resident)
    call check_contains(json_text, '"primary_metric": "memory_peak_resident",', &
                        'json primary metric memory')
    call check_contains(json_text, '"time_wall_clock": {', &
                        'json still emits wall when primary memory')
    call check_contains(json_text, '"time_cpu": {', &
                        'json still emits cpu when primary memory')
    call check_contains(json_text, '"time_user": {', &
                        'json still emits user when primary memory')
    call check_contains(json_text, '"time_system": {', &
                        'json still emits system when primary memory')
    call check_contains(json_text, '"memory_peak_resident": {' // achar(10) // &
         '            "value": ' // format_number(2048.0_real64) // ',' // achar(10) // &
         '            "unit": "byte"', &
         'json memory value and unit when primary memory')
  end subroutine test_selected_csv_and_json

  subroutine test_command_names_exports()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: json_text, csv_text, md_text
    integer :: name_count

    allocate(results(3))
    results(1)%command_text = 'true'
    results(1)%name = 'label'
    results(1)%display_text = 'label (x = 1)'
    allocate(results(1)%parameters(1))
    results(1)%parameters(1)%name = 'x'
    results(1)%parameters(1)%value = '1'
    call set_metrics(results(1), [0.5_real64], &
         0.5_real64, 0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)

    results(2)%command_text = 'sleep 1'
    results(2)%name = 'sleep 1'
    results(2)%display_text = 'sleep 1'
    call set_metrics(results(2), [1.0_real64], &
         1.0_real64, 0.0_real64, 1.0_real64, 1.0_real64, 1.0_real64)

    results(3)%command_text = 'echo hi'
    results(3)%display_text = 'echo hi (x = 3)'
    allocate(results(3)%parameters(1))
    results(3)%parameters(1)%name = 'x'
    results(3)%parameters(1)%value = '3'
    call set_metrics(results(3), [0.25_real64], &
         0.25_real64, 0.0_real64, 0.25_real64, 0.25_real64, 0.25_real64)

    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    call check_contains(json_text, &
         '"command": "true",' // achar(10) // &
         '      "name": "label",' // achar(10) // &
         '      "measurements": [', &
         'json name follows command before measurements')
    call check_contains(json_text, &
         '"command": "sleep 1",' // achar(10) // &
         '      "measurements": [', &
         'json omits name when name equals command')
    name_count = count_occurrences(json_text, '      "name": ')
    call check_int(name_count, 1, 'json emits name only for differing named result')
    call check_contains(json_text, &
         '"command": "echo hi",' // achar(10) // &
         '      "measurements": [', &
         'json omits name for unnamed result')

    csv_text = format_csv(results)
    call check_contains(csv_text, 'command,time_wall_clock_unit,', 'named csv header')
    call check_contains(csv_text, achar(10) // 'label,s,', 'csv named first column uses name')
    call check_contains(csv_text, achar(10) // 'sleep 1,s,', &
                        'csv equal name first column uses name')
    call check_contains(csv_text, achar(10) // 'echo hi,s,', &
                        'csv unnamed first column uses command')

    md_text = format_markdown(results)
    call check_contains(md_text, '| `label (x = 1)` |', 'markdown named display cell')
    call check_contains(md_text, '| `sleep 1` |', 'markdown equal name display cell')
    call check_contains(md_text, '| `echo hi (x = 3)` |', &
                        'markdown unnamed display cell')
  end subroutine test_command_names_exports

  subroutine test_environment_exports()
    type(command_result_t), allocatable :: results(:), plain(:)
    character(len=:), allocatable :: json_text, csv_text, md_text

    allocate(results(2))
    results(1)%command_text = 'true'
    results(1)%name = 'A=1 B=two true'
    results(1)%display_text = 'A=1 B=two true (x = 1)'
    allocate(results(1)%environment(2))
    results(1)%environment(1)%name = 'B'
    results(1)%environment(1)%value = 'two'
    results(1)%environment(2)%name = 'A'
    results(1)%environment(2)%value = '1'
    call set_metrics(results(1), [0.5_real64], &
         0.5_real64, 0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)

    results(2)%command_text = 'sleep 0.01'
    results(2)%name = 'label'
    results(2)%display_text = 'label'
    allocate(results(2)%environment(1))
    results(2)%environment(1)%name = 'A'
    results(2)%environment(1)%value = 'x y'
    call set_metrics(results(2), [0.4_real64], &
         0.4_real64, 0.0_real64, 0.4_real64, 0.4_real64, 0.4_real64)

    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    call check_contains(json_text, &
         '"command": "true",' // achar(10) // &
         '      "name": "A=1 B=two true",' // achar(10) // &
         '      "measurements": [', &
         'json environment-prefixed name follows command')
    call check_contains(json_text, &
         '      "environment": {' // achar(10) // &
         '        "A": "1",' // achar(10) // &
         '        "B": "two"' // achar(10) // &
         '      },' // achar(10) // &
         '      "summary": {', &
         'json environment object sorted before summary')
    call check_contains(json_text, &
         '"command": "sleep 0.01",' // achar(10) // &
         '      "name": "label",' // achar(10) // &
         '      "measurements": [', &
         'json explicit name with environment differs from command')
    call check_int(count_occurrences(json_text, '      "environment": '), 2, &
                   'json emits environment for both commands')

    csv_text = format_csv(results)
    call check_contains(csv_text, achar(10) // 'A=1 B=two true,s,', &
                        'csv first column uses environment-prefixed base name')
    call check_false_contains(csv_text, '(x = 1)', &
                              'csv omits unused suffix')
    call check_contains(csv_text, achar(10) // 'label,s,', &
                        'csv explicit name without environment prefix')

    md_text = format_markdown(results)
    call check_contains(md_text, '| `A=1 B=two true (x = 1)` |', &
                        'markdown uses environment display name with suffix')
    call check_contains(md_text, '| `label` |', &
                        'markdown explicit name omits environment prefix')

    allocate(plain(1))
    plain(1)%command_text = 'true'
    call set_metrics(plain(1), [0.5_real64], &
         0.5_real64, 0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)
    json_text = format_json(plain, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    call check_false_contains(json_text, '"environment"', &
                              'json omits environment when empty')
    call check_false_contains(json_text, '"name"', &
                              'json omits name when equal to command')
  end subroutine test_environment_exports

  subroutine test_special_character_exports()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: unicode_text, quoted_special, bare_special
    character(len=:), allocatable :: equal_special, suffix_text, display_special
    character(len=:), allocatable :: quoted_escaped, bare_escaped, equal_escaped
    character(len=:), allocatable :: json_text, csv_text, md_text, adoc_text, org_text
    character(len=:), allocatable :: expected_csv, expected_md, expected_adoc, expected_org
    character(len=:), allocatable :: expected_json
    character(len=1) :: tab, lf, cr, ctrl1, ctrl31, del
    integer :: name_count

    tab = achar(9)
    lf = achar(10)
    cr = achar(13)
    ctrl1 = achar(1)
    ctrl31 = achar(31)
    del = achar(127)
    unicode_text = 'caf' // char(195) // char(169) // ' ' // &
         char(240) // char(159) // char(152) // char(128)
    quoted_special = unicode_text // ' "q",b\s|t``x=y' // tab // lf // cr // &
         ctrl1 // ctrl31 // del
    bare_special = unicode_text // '\s|t`x=y' // tab // ctrl1 // ctrl31 // del
    equal_special = 'eq"c,b\s|`=' // tab // ctrl1 // ctrl31 // del // unicode_text

    allocate(results(3))
    results(1)%command_text = 'sleep 0.1'
    results(1)%name = quoted_special
    allocate(results(1)%parameters(3))
    results(1)%parameters(1)%name = 'A,b'
    results(1)%parameters(1)%value = 'p,1"' // '\' // lf
    results(1)%parameters(2)%name = 'B"q\s'
    results(1)%parameters(2)%value = 'v\s' // tab // ctrl1 // ctrl31 // del // &
         unicode_text
    results(1)%parameters(3)%name = 'c' // unicode_text // tab // ctrl1 // &
         ctrl31 // del
    results(1)%parameters(3)%value = 'x"y\z,c' // cr
    allocate(results(1)%environment(2))
    results(1)%environment(1)%name = 'B'
    results(1)%environment(1)%value = 'e"1,b\s' // lf // unicode_text // tab // &
         ctrl1 // ctrl31 // del
    results(1)%environment(2)%name = 'A'
    results(1)%environment(2)%value = 'a\b"c,d' // cr // unicode_text // tab // &
         ctrl1 // ctrl31 // del
    suffix_text = ' (' // results(1)%parameters(1)%name // ' = ' // &
         results(1)%parameters(1)%value // ', ' // &
         results(1)%parameters(2)%name // ' = ' // &
         results(1)%parameters(2)%value // ', ' // &
         results(1)%parameters(3)%name // ' = ' // &
         results(1)%parameters(3)%value // ')'
    results(1)%display_text = quoted_special // suffix_text
    call set_metrics(results(1), [1.0_real64], 1.0_real64, 0.0_real64, &
         1.0_real64, 1.0_real64, 1.0_real64)

    results(2)%command_text = bare_special
    call set_metrics(results(2), [1.0_real64], 1.0_real64, 0.0_real64, &
         1.0_real64, 1.0_real64, 1.0_real64)

    results(3)%command_text = equal_special
    results(3)%name = equal_special
    call set_metrics(results(3), [1.0_real64], 1.0_real64, 0.0_real64, &
         1.0_real64, 1.0_real64, 1.0_real64)

    quoted_escaped = unicode_text // ' "q",b\s\|t``x=y' // tab // lf // cr // &
         ctrl1 // ctrl31 // del
    bare_escaped = unicode_text // '\s\|t`x=y' // tab // ctrl1 // ctrl31 // del
    equal_escaped = 'eq"c,b\s\|`=' // tab // ctrl1 // ctrl31 // del // unicode_text
    display_special = quoted_escaped // suffix_text

    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    expected_json = unicode_text // ' \"q\",b\\s|t``x=y\t\n\r\u0001\u001F' // del
    call check_contains(json_text, &
         '"command": "sleep 0.1",' // lf // &
         '      "name": "' // expected_json // '",' // lf // &
         '      "measurements": [', &
         'special json explicit name escaping')
    call check_contains(json_text, &
         '      "parameters": {' // lf // &
         '        "A,b": {' // lf // &
         '          "value": "p,1\"\\\n"' // lf // &
         '        },' // lf // &
         '        "B\"q\\s": {' // lf // &
         '          "value": "v\\s\t\u0001\u001F' // del // unicode_text // &
         '"' // lf // &
         '        },' // lf // &
         '        "c' // unicode_text // '\t\u0001\u001F' // del // '": {' // lf // &
         '          "value": "x\"y\\z,c\r"' // lf // &
         '        }' // lf // &
         '      },', &
         'special json parameter keys and values escaping')
    call check_contains(json_text, &
         '      "environment": {' // lf // &
         '        "A": "a\\b\"c,d\r' // unicode_text // '\t\u0001\u001F' // &
         del // '",' // lf // &
         '        "B": "e\"1,b\\s\n' // unicode_text // '\t\u0001\u001F' // &
         del // '"' // lf // &
         '      },' // lf // &
         '      "summary": {', &
         'special json sorted environment escaping')
    expected_json = unicode_text // '\\s|t`x=y\t\u0001\u001F' // del
    call check_contains(json_text, &
         '"command": "' // expected_json // '",' // lf // &
         '      "measurements": [', &
         'special json unnamed command escaping')
    expected_json = 'eq\"c,b\\s|`=\t\u0001\u001F' // del // unicode_text
    call check_contains(json_text, &
         '"command": "' // expected_json // '",' // lf // &
         '      "measurements": [', &
         'special json equal name omitted and command escaping')
    name_count = count_occurrences(json_text, '      "name": ')
    call check_int(name_count, 1, 'special json emits name only for differing result')

    expected_csv = 'command,time_wall_clock_unit,time_wall_clock_mean,' // &
         'time_wall_clock_stddev,time_wall_clock_median,' // &
         'time_wall_clock_min,time_wall_clock_max,' // &
         'memory_peak_resident_unit,memory_peak_resident_mean,' // &
         'memory_peak_resident_stddev,memory_peak_resident_median,' // &
         'memory_peak_resident_min,memory_peak_resident_max,' // &
         '"parameter_A,b","parameter_B""q\s",parameter_c' // unicode_text // &
         tab // ctrl1 // ctrl31 // del // lf // &
         '"' // unicode_text // ' ""q"",b\s|t``x=y' // tab // lf // cr // &
         ctrl1 // ctrl31 // del // '",s,1,,1,1,1,B,1,,1,1,1,' // &
         '"p,1""\' // lf // '",' // &
         'v\s' // tab // ctrl1 // ctrl31 // del // unicode_text // ',' // &
         '"x""y\z,c' // cr // '"' // lf // &
         bare_special // ',s,1,,1,1,1,B,1,,1,1,1,,,' // lf // &
         '"eq""c,b\s|`=' // tab // ctrl1 // ctrl31 // del // unicode_text // &
         '",s,1,,1,1,1,B,1,,1,1,1,,,' // lf
    csv_text = format_csv(results)
    call check_eq(csv_text, expected_csv, 'special character CSV exact bytes')

    expected_md = '| Command | Mean Wall Time [s] | Change | Factor |' // lf // &
         '|:---|---:|---:|:---|' // lf // &
         '| ``` ' // display_special // ' ``` | 1.000 |  |  |' // lf // &
         '| `` ' // bare_escaped // ' `` | 1.000 | 0.0% |  |' // lf // &
         '| `` ' // equal_escaped // ' `` | 1.000 | 0.0% |  |' // lf
    md_text = format_markdown(results)
    call check_eq(md_text, expected_md, 'special character markdown exact rows')

    expected_adoc = '[cols="<,>,>,<"]' // lf // &
         '|===' // lf // &
         '| Command' // lf // &
         '| Mean Wall Time [s]' // lf // &
         '| Change' // lf // &
         '| Factor' // lf // &
         lf // &
         '| `' // display_special // '`' // lf // &
         '| 1.000' // lf // &
         '|' // lf // &
         '|' // lf // &
         lf // &
         '| `' // bare_escaped // '`' // lf // &
         '| 1.000' // lf // &
         '| 0.0%' // lf // &
         '|' // lf // &
         lf // &
         '| `' // equal_escaped // '`' // lf // &
         '| 1.000' // lf // &
         '| 0.0%' // lf // &
         '|' // lf // &
         '|===' // lf
    adoc_text = format_asciidoc(results)
    call check_eq(adoc_text, expected_adoc, 'special character asciidoc exact rows')

    expected_org = '| Command  |  Mean Wall Time [s] |  Change |  Factor |' // lf // &
         '|--+--+--+--|' // lf // &
         '| =' // display_special // '=  |  1.000 |   |   |' // lf // &
         '| =' // bare_escaped // '=  |  1.000 |  0.0% |   |' // lf // &
         '| =' // equal_escaped // '=  |  1.000 |  0.0% |   |' // lf
    org_text = format_orgmode(results)
    call check_eq(org_text, expected_org, 'special character orgmode exact rows')
  end subroutine test_special_character_exports

  subroutine test_unit_scaled_csv()
    type(command_result_t), allocatable :: results(:)
    type(metric_selection_t), allocatable :: selection(:)
    character(len=:), allocatable :: csv_text, expected_csv, json_text, message
    real(real64) :: wall_mean, wall_stddev, wall_median, wall_min, wall_max
    real(real64) :: mem_mean, mem_stddev, mem_median, mem_min, mem_max
    integer :: status

    allocate(results(1))
    results(1)%command_text = 'cmd'
    wall_mean = 0.123456789_real64
    wall_stddev = 0.000111_real64
    wall_median = 0.123_real64
    wall_min = 0.120_real64
    wall_max = 0.130_real64
    mem_mean = 3670016.0_real64
    mem_stddev = 524288.0_real64
    mem_median = 3670016.0_real64
    mem_min = 3145728.0_real64
    mem_max = 4194304.0_real64

    call set_metric(results(1), metric_wall_clock, [0.12_real64, 0.13_real64], &
         wall_mean, wall_stddev, wall_median, wall_min, wall_max)
    call set_metric(results(1), metric_memory_peak_resident, &
         [3145728.0_real64, 4194304.0_real64], &
         mem_mean, mem_stddev, mem_median, mem_min, mem_max)
    call set_metric(results(1), metric_cpu, [0.1_real64, 0.2_real64], &
         0.15_real64, 0.01_real64, 0.15_real64, 0.1_real64, 0.2_real64)
    call set_metric(results(1), metric_user, [0.05_real64, 0.1_real64], &
         0.075_real64, 0.005_real64, 0.075_real64, 0.05_real64, 0.1_real64)
    call set_metric(results(1), metric_system, [0.05_real64, 0.1_real64], &
         0.075_real64, 0.005_real64, 0.075_real64, 0.05_real64, 0.1_real64)

    call parse_metrics_selection('time_wall_clock:ms,memory_peak_resident:MiB', &
                                 selection, status, message)
    call check_int(status, 0, 'unit CSV selection parse status 0')
    csv_text = format_csv(results, selection)
    expected_csv = 'command,time_wall_clock_unit,time_wall_clock_mean,' // &
         'time_wall_clock_stddev,time_wall_clock_median,' // &
         'time_wall_clock_min,time_wall_clock_max,' // &
         'memory_peak_resident_unit,memory_peak_resident_mean,' // &
         'memory_peak_resident_stddev,memory_peak_resident_median,' // &
         'memory_peak_resident_min,memory_peak_resident_max' // achar(10) // &
         'cmd,ms,' // format_display_number(wall_mean / 1.0e-3_real64) // ',' // &
         format_display_number(wall_stddev / 1.0e-3_real64) // ',' // &
         format_display_number(wall_median / 1.0e-3_real64) // ',' // &
         format_display_number(wall_min / 1.0e-3_real64) // ',' // &
         format_display_number(wall_max / 1.0e-3_real64) // &
         ',MiB,' // format_display_number(mem_mean / 1048576.0_real64) // ',' // &
         format_display_number(mem_stddev / 1048576.0_real64) // ',' // &
         format_display_number(mem_median / 1048576.0_real64) // ',' // &
         format_display_number(mem_min / 1048576.0_real64) // ',' // &
         format_display_number(mem_max / 1048576.0_real64) // achar(10)
    call check_eq(csv_text, expected_csv, 'csv unit scaling and unit symbols')

    call parse_metrics_selection('time_wall_clock:us', selection, status, message)
    call check_int(status, 0, 'us CSV selection parse status 0')
    csv_text = format_csv(results, selection)
    call check_contains(csv_text, 'command,time_wall_clock_unit,', 'us csv header')
    call check_contains(csv_text, achar(10) // 'cmd,' // char(194) // char(181) // 's,' // &
         format_display_number(wall_mean / 1.0e-6_real64), &
         'csv ascii us canonical symbol and value')

    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    call check_contains(json_text, &
         '"time_wall_clock": {' // achar(10) // &
         '            "value": ' // format_number(0.12_real64) // ',' // achar(10) // &
         '            "unit": "second"', &
         'json wall stays canonical seconds despite unit suffix')
    call check_contains(json_text, &
         '"memory_peak_resident": {' // achar(10) // &
         '            "value": ' // format_number(3145728.0_real64) // ',' // achar(10) // &
         '            "unit": "byte"', &
         'json memory stays canonical bytes despite unit suffix')
    call check_contains(json_text, &
         '"time_wall_clock": {' // achar(10) // &
         '          "unit": "second",' // achar(10) // &
         '          "count": 2,' // achar(10) // &
         '          "mean": ' // format_number(wall_mean) // ',', &
         'json wall summary stays canonical seconds despite unit suffix')
    call check_contains(json_text, &
         '"memory_peak_resident": {' // achar(10) // &
         '          "unit": "byte",' // achar(10) // &
         '          "count": 2,' // achar(10) // &
         '          "mean": ' // format_number(mem_mean) // ',', &
         'json memory summary stays canonical bytes despite unit suffix')
  end subroutine test_unit_scaled_csv

  subroutine test_unit_scaled_markdown()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: expected, actual

    allocate(results(2))
    results(1)%command_text = 'one'
    results(2)%command_text = 'two'
    call set_metric(results(1), metric_wall_clock, [1.0_real64], &
         1.0_real64, 0.0_real64, 1.0_real64, 1.0_real64, 1.0_real64)
    call set_metric(results(2), metric_wall_clock, [2.0_real64], &
         2.0_real64, 0.0_real64, 2.0_real64, 2.0_real64, 2.0_real64)
    expected = '| Command | Mean Wall Time [ms] | Change | Factor |' // achar(10) // &
         '|:---|---:|---:|:---|' // achar(10) // &
         '| `one` | 1000.0 |  |  |' // achar(10) // &
         '| `two` | 2000.0 | +100.0% | (2.0x slower) |' // achar(10)
    actual = format_markdown(results, metric_wall_clock, 'ms')
    call check_eq(actual, expected, 'markdown explicit ms overrides auto unit')

    deallocate(results)
    allocate(results(2))
    results(1)%command_text = 'small'
    results(2)%command_text = 'larger'
    call set_metric(results(1), metric_wall_clock, [0.05_real64], &
         0.05_real64, 0.0_real64, 0.05_real64, 0.05_real64, 0.05_real64)
    call set_metric(results(2), metric_wall_clock, [0.1_real64], &
         0.1_real64, 0.0_real64, 0.1_real64, 0.1_real64, 0.1_real64)
    expected = '| Command | Mean Wall Time [s] | Change | Factor |' // achar(10) // &
         '|:---|---:|---:|:---|' // achar(10) // &
         '| `small` | 0.050 |  |  |' // achar(10) // &
         '| `larger` | 0.100 | +100.0% | (2.0x slower) |' // achar(10)
    actual = format_markdown(results, metric_wall_clock, 's')
    call check_eq(actual, expected, 'markdown explicit s uses three decimals')

    deallocate(results)
    allocate(results(2))
    results(1)%command_text = 'small'
    results(2)%command_text = 'larger'
    call set_metric(results(1), metric_memory_peak_resident, [1048576.0_real64], &
         1048576.0_real64, 0.0_real64, 1048576.0_real64, &
         1048576.0_real64, 1048576.0_real64)
    call set_metric(results(2), metric_memory_peak_resident, [2097152.0_real64], &
         2097152.0_real64, 0.0_real64, 2097152.0_real64, &
         2097152.0_real64, 2097152.0_real64)
    expected = '| Command | Mean Memory [KiB] | Change | Factor |' // &
         achar(10) // '|:---|---:|---:|:---|' // achar(10) // &
         '| `small` | 1024.0 |  |  |' // achar(10) // &
         '| `larger` | 2048.0 | +100.0% | (2.0x more) |' // achar(10)
    actual = format_markdown(results, metric_memory_peak_resident, 'KiB')
    call check_eq(actual, expected, 'markdown explicit memory KiB and more direction')
  end subroutine test_unit_scaled_markdown

  subroutine fill_report_fixture(result)
    type(command_result_t), intent(inout) :: result

    result%command_text = 'cmd'
    result%display_text = 'label (x = 1)'
    call set_metric(result, metric_wall_clock, [0.05_real64, 0.051_real64], &
         0.050123_real64, 0.000456_real64, 0.050100_real64, &
         0.049900_real64, 0.050700_real64)
    result%metrics(metric_wall_clock)%outliers = 1
    call set_metric(result, metric_memory_peak_resident, &
         [3145728.0_real64, 4194304.0_real64], &
         3670016.0_real64, 524288.0_real64, 3670016.0_real64, &
         3145728.0_real64, 4194304.0_real64)
    result%metrics(metric_memory_peak_resident)%outliers = 2
    call set_metric(result, metric_cpu, [0.05_real64, 0.051_real64], &
         0.050123_real64, 0.000456_real64, 0.050100_real64, &
         0.049900_real64, 0.050700_real64)
    call set_metric(result, metric_user, [0.04_real64, 0.041_real64], &
         0.040123_real64, 0.000456_real64, 0.040100_real64, &
         0.039900_real64, 0.040700_real64)
    call set_metric(result, metric_system, [0.01_real64, 0.011_real64], &
         0.010123_real64, 0.000456_real64, 0.010100_real64, &
         0.009900_real64, 0.010700_real64)
    result%ci_valid = .true.
    result%ci_lower = 0.0495_real64
    result%ci_upper = 0.0507_real64
  end subroutine fill_report_fixture

  subroutine test_unit_scaled_report()
    type(command_result_t), allocatable :: results(:)
    type(metric_selection_t), allocatable :: selection(:)
    character(len=:), allocatable :: expected, actual, message
    integer :: status

    allocate(results(1))
    call fill_report_fixture(results(1))
    call parse_metrics_selection('time_wall_clock:ms,memory_peak_resident:MiB', &
                                 selection, status, message)
    call check_int(status, 0, 'report unit selection parse status 0')
    call capture_report(results, text=actual, selection=selection)
    expected = 'Benchmark 1: label (x = 1) (2 runs)' // achar(10) // &
         '                mean     ' // char(194) // char(177) // '       ' // &
         char(207) // char(131) // '          min     ' // char(226) // char(128) // &
         char(166) // '     max' // achar(10) // &
         '  Wall Time     50.1 ms  ' // char(194) // char(177) // &
         '     0.5 ms      49.9 ms  ' // char(226) // char(128) // &
         char(166) // '    50.7 ms' // achar(10) // &
         '  Memory         3.5 MiB ' // char(194) // char(177) // &
         '     0.5 MiB      3.0 MiB ' // char(226) // char(128) // &
         char(166) // '     4.0 MiB' // achar(10) // &
         'Outliers: Wall Time 1, Memory 2' // achar(10) // &
         '95% CI [ms]: 49.500000 .. 50.700000' // achar(10) // &
         ' ' // achar(10)
    call check_eq(actual, expected, 'report unit scaling and formatting snippet')

    deallocate(results)
    allocate(results(2))
    call fill_report_fixture(results(1))
    call fill_report_fixture(results(2))
    results(2)%effect_valid = .true.
    results(2)%effect_size = 2.5_real64
    call capture_report(results, text=actual, selection=selection)
    call check_contains(actual, "Effect size vs first (Cohen's d): +2.50", &
                        'report Cohen effect size unchanged by unit scaling')
    call check_contains(actual, '95% CI [ms]: 49.500000 .. 50.700000', &
                        'report CI bounds scaled to ms units')
    call check_true(index(actual, 'Benchmark 2: label (x = 1) (2 runs)') > &
                    index(actual, '95% CI [ms]: 49.500000 .. 50.700000'), &
                    'second benchmark report follows first separator')
    call check_true(index(actual, 'Effect size vs first (Cohen''s d): +2.50') > &
                    index(actual, '95% CI [ms]: 49.500000 .. 50.700000'), &
                    'effect line follows CI line')
  end subroutine test_unit_scaled_report

  subroutine test_default_report_bytes()
    type(command_result_t), allocatable :: results(:)
    type(metric_selection_t), allocatable :: selection(:)
    character(len=:), allocatable :: expected, actual, actual_no_selection, message
    integer :: status

    allocate(results(1))
    call fill_report_fixture(results(1))
    call parse_metrics_selection('default', selection, status, message)
    call check_int(status, 0, 'default report selection parse status 0')
    call capture_report(results, text=actual, selection=selection)
    expected = 'Benchmark 1: label (x = 1) (2 runs)' // achar(10) // &
         '                mean     ' // char(194) // char(177) // '       ' // &
         char(207) // char(131) // '          min     ' // char(226) // char(128) // &
         char(166) // '     max' // achar(10) // &
         '  Wall Time     50.1 ms  ' // char(194) // char(177) // &
         '     0.5 ms      49.9 ms  ' // char(226) // char(128) // &
         char(166) // '    50.7 ms' // achar(10) // &
         '  Memory         3.5 MiB ' // char(194) // char(177) // &
         '     0.5 MiB      3.0 MiB ' // char(226) // char(128) // &
         char(166) // '     4.0 MiB' // achar(10) // &
         'Outliers: Wall Time 1, Memory 2' // achar(10) // &
         '95% CI [ms]: 49.500000 .. 50.700000' // achar(10) // &
         ' ' // achar(10)
    call check_eq(actual, expected, 'default report bytes unchanged')
    call capture_report(results, text=actual_no_selection)
    call check_eq(actual_no_selection, expected, 'report without selection argument unchanged')
  end subroutine test_default_report_bytes

  subroutine test_report_table_retained_and_warnings()
    type(command_result_t), allocatable :: results(:), single(:)
    type(metric_selection_t), allocatable :: selection(:), counter_sel(:), cpu_sel(:)
    character(len=:), allocatable :: actual, expected, msg, text
    integer :: status
    integer(int64) :: raw(5)
    logical :: flag

    allocate(results(3))
    results(1)%command_text = 'first'
    results(1)%display_text = 'first'
    call set_metric(results(1), metric_wall_clock, [0.01_real64, 0.01_real64], &
         0.01_real64, 0.0_real64, 0.01_real64, 0.01_real64, 0.01_real64)
    call set_metric(results(1), metric_memory_peak_resident, [1024.0_real64, 1024.0_real64], &
         1024.0_real64, 0.0_real64, 1024.0_real64, 1024.0_real64, 1024.0_real64)
    results(2)%command_text = 'second'
    results(2)%display_text = 'second'
    call set_metric(results(2), metric_wall_clock, [0.02_real64, 0.02_real64], &
         0.02_real64, 0.0_real64, 0.02_real64, 0.02_real64, 0.02_real64)
    call set_metric(results(2), metric_memory_peak_resident, [2048.0_real64, 2048.0_real64], &
         2048.0_real64, 0.0_real64, 2048.0_real64, 2048.0_real64, 2048.0_real64)
    results(2)%ci_valid = .true.
    results(2)%ci_lower = 0.02_real64
    results(2)%ci_upper = 0.02_real64
    results(2)%effect_valid = .true.
    results(2)%effect_size = 1.25_real64
    results(3)%command_text = 'third'
    results(3)%display_text = 'third'
    call set_metric(results(3), metric_wall_clock, [0.005_real64, 0.005_real64], &
         0.005_real64, 0.0_real64, 0.005_real64, 0.005_real64, 0.005_real64)
    call set_metric(results(3), metric_memory_peak_resident, [512.0_real64, 512.0_real64], &
         512.0_real64, 0.0_real64, 512.0_real64, 512.0_real64, 512.0_real64)
    results(3)%effect_valid = .false.

    call parse_metrics_selection('time_wall_clock:ms', selection, status, msg)
    call check_int(status, 0, 'report comparison selection parse status 0')
    call capture_report(results, text=actual, selection=selection)
    call check_contains(actual, 'Benchmark 2: second (2 runs)', &
                        'report comparison second title')
    call check_contains(actual, 'Wall Time     20.0 ms', &
                        'report comparison second wall value')
    call check_contains(actual, '+100.0%', 'report comparison positive change')
    call check_contains(actual, '(2.0x slower)', 'report comparison slower factor')
    call check_contains(actual, '95% CI [ms]: 20.000000 .. 20.000000', &
                        'report comparison CI in ms')
    call check_contains(actual, "Effect size vs first (Cohen's d): +1.25", &
                        'report comparison signed Cohen d')
    call check_contains(actual, 'Benchmark 3: third (2 runs)', &
                        'report comparison third title')
    call check_contains(actual, '-50.0%', 'report comparison negative change')
    call check_contains(actual, '(2.0x faster)', 'report comparison faster factor')
    call check_contains(actual, "Effect size vs first (Cohen's d): N/A", &
                        'report comparison N/A Cohen d')
    call check_contains(actual, ' ' // achar(10), 'report trailing separator')

    call check_eq(format_change_value(0.0_real64, 0.0_real64), 'N/A', &
                  'change N/A when baseline mean zero')
    call check_eq(format_change_value(0.01_real64, 0.01_real64), '0.0%', &
                  'change rounded zero normalized')
    call check_eq(format_factor_value(0.01_real64, 0.0_real64, metric_wall_clock), '', &
                  'factor empty when baseline mean zero')
    call check_eq(format_factor_value(0.01_real64, 0.01_real64, metric_wall_clock), '', &
                  'factor empty below threshold')
    call check_eq(format_factor_value(0.0_real64, 1.0_real64, metric_wall_clock), &
                  '(' // char(226) // char(136) // char(158) // 'x faster)', &
                  'factor infinite ratio uses infinity symbol')

    allocate(single(1))
    single(1)%command_text = 'single'
    single(1)%display_text = 'single'
    call set_metric(single(1), metric_wall_clock, [0.0001234_real64], &
         0.0001234_real64, 0.0_real64, 0.0001234_real64, 0.0001234_real64, &
         0.0001234_real64)
    call set_metric(single(1), metric_memory_peak_resident, [1048576.0_real64], &
         1048576.0_real64, 0.0_real64, 1048576.0_real64, 1048576.0_real64, &
         1048576.0_real64)
    call parse_metrics_selection('default', selection, status, msg)
    call capture_report(single, text=actual, selection=selection)
    expected = 'Benchmark 1: single (1 run)' // achar(10) // &
         '               Value' // achar(10) // &
         '  Wall Time    123.4 ' // char(194) // char(181) // 's' // achar(10) // &
         '  Memory         1.0 MiB' // achar(10) // &
         'Outliers: Wall Time 0, Memory 0' // achar(10) // &
         '95% CI [' // char(194) // char(181) // 's]: N/A' // achar(10) // &
         ' ' // achar(10)
    call check_eq(actual, expected, 'single-run table and retained lines exact')
    results(1)%metrics(metric_wall_clock)%outliers = 0
    results(1)%metrics(metric_memory_peak_resident)%outliers = 0
    call capture_report(results(1:1), text=actual, selection=selection, &
                        color_enabled=.true.)
    call check_contains(actual, char(27) // '[1mBenchmark 1' // char(27) // '[0m', &
                        'colored report bold benchmark title')
    call check_contains(actual, char(27) // '[1;37mfirst' // char(27) // '[0m', &
                        'colored report white bold display name')
    call check_contains(actual, char(27) // '[2m(2 runs)' // char(27) // '[0m', &
                        'colored report dimmed run count')
    call check_contains(actual, char(27) // '[32mmean' // char(27) // '[0m', &
                        'colored report green mean header')
    call check_contains(actual, char(27) // '[1mWall Time', &
                        'colored report first row bold start')
    call check_contains(actual, char(27) // '[1m' // char(27) // '[0m', &
                        'colored report first row bold internal reset handling')

    call capture_report(results(1:1), text=actual, selection=selection, &
                        compact=.true.)
    call check_contains(actual, 'Wall Time [ms]', 'compact report label includes unit')
    call check_contains(actual, 'Memory [KiB]', 'compact report memory label includes unit')
    call check_false_contains(actual, '10.0 ms', 'compact report omits value unit suffix')
    call check_false_contains(actual, char(27), 'uncolored report has no ANSI escapes')

    allocate(counter_sel(1))
    raw = [500_int64, 0_int64, 0_int64, 0_int64, 0_int64]
    deallocate(single)
    allocate(single(1))
    single(1)%command_text = 'counter'
    single(1)%display_text = 'counter'
    call set_counter_fixture(single(1), raw, [.true.])
    call set_metric(single(1), metric_wall_clock, [0.5_real64], 0.5_real64, &
         0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)
    single(1)%metrics(metric_cpu_cycles)%mean = 500.0_real64
    single(1)%metrics(metric_cpu_cycles)%stddev = 0.0_real64
    single(1)%metrics(metric_cpu_cycles)%minimum = 500.0_real64
    single(1)%metrics(metric_cpu_cycles)%maximum = 500.0_real64
    single(1)%ci_valid = .true.
    single(1)%ci_lower = 400.0_real64
    single(1)%ci_upper = 600.0_real64
    call parse_metrics_selection('cpu_cycles', counter_sel, status, msg)
    call capture_report(single, text=actual, selection=counter_sel)
    call check_contains(actual, 'CPU cycles', 'counter report label reference style')
    call check_contains(actual, '500.0', 'counter report auto count value')
    call check_false_contains(actual, '500.0 count', 'counter base count suffix omitted')
    call check_contains(actual, '95% CI [count]: 400.0 .. 600.0', &
                        'counter count retained CI bracket and precision')

    call parse_metrics_selection('time_cpu', cpu_sel, status, msg)
    call check_eq(format_display_value(cpu_sel(1), 0.5_real64), '500.0 ms', &
                  'display value auto unit for warning')
    call check_eq(format_display_value(counter_sel(1), 1234.0_real64), '1.2 k', &
                  'display value counter auto unit for warning')

    call check_true(should_warn_fast_shell(.true., .true., .false., 0.004999_real64), &
                    'fast shell warning below threshold')
    call check_true(.not. should_warn_fast_shell(.true., .true., .false., 0.005_real64), &
                    'fast shell threshold strict at 0.005')
    call check_true(.not. should_warn_fast_shell(.false., .true., .false., 0.001_real64), &
                    'fast shell warning requires wall metric')
    call check_true(.not. should_warn_fast_shell(.true., .false., .false., 0.001_real64), &
                    'fast shell warning requires shell mode')
    call check_true(.not. should_warn_fast_shell(.true., .true., .true., 0.001_real64), &
                    'fast shell warning excludes debug mode')
    call check_true(.not. should_warn_ignored_failure(0), &
                    'ignored warning absent without recorded failures')
    call check_true(should_warn_ignored_failure(1), &
                    'ignored warning for recorded failure')
    call check_true(should_warn_ignored_failure(2), &
                    'ignored warning for multiple recorded failures')

    call check_eq(warning_fast_shell_message(), &
         'Command took less than 5 ms to complete. Note that the wall-clock ' // &
         'measurements might be inaccurate because hyperfine can not calibrate ' // &
         'the shell startup time much more precise than this limit. You can try ' // &
         'to use the `-N`/`--shell=none` option to disable the shell completely.', &
         'fast shell warning exact text')
    call check_eq(warning_ignored_failure_message(), 'Ignoring non-zero exit code.', &
                  'ignored failure warning exact text')
    call check_eq(format_warning_line('Ignoring non-zero exit code.', .false.), &
                  '  Warning: Ignoring non-zero exit code.', &
                  'warning line plain prefix')
    call check_eq(format_warning_line('Ignoring non-zero exit code.', .true.), &
                  '  ' // char(27) // '[33mWarning' // char(27) // '[0m: ' // &
                  'Ignoring non-zero exit code.', 'warning line yellow prefix')

    msg = warning_initial_outlier_message(cpu_sel(1), 0.5_real64, .false., .false.)
    call check_eq(msg, &
         "The first benchmarking run for this command had an unusually high value " // &
         "for the primary 'time_cpu' metric (500.0 ms) compared with the rest.", &
         'initial outlier non-wall warning exact text')

    call parse_metrics_selection('time_wall_clock', selection, status, msg)
    msg = warning_initial_outlier_message(selection(1), 0.2_real64, .false., .false.)
    call check_contains(msg, '(200.0 ms)', 'initial outlier wall time display value')
    call check_contains(msg, 'You should consider using the ''--warmup'' option', &
                        'initial outlier hints neither')
    msg = warning_initial_outlier_message(selection(1), 0.2_real64, .true., .false.)
    call check_contains(msg, 'You are already using the ''--warmup'' option which helps', &
                        'initial outlier hints warmup only')
    msg = warning_initial_outlier_message(selection(1), 0.2_real64, .false., .true.)
    call check_contains(msg, 'You are already using the ''--prepare'' option which can be', &
                        'initial outlier hints prepare only')
    msg = warning_initial_outlier_message(selection(1), 0.2_real64, .true., .true.)
    call check_contains(msg, 'You are already using both the ''--warmup'' option as well as', &
                        'initial outlier hints both')

    flag = .false.
    deallocate(single, results)
    allocate(single(1))
    single(1)%command_text = 'missing'
    single(1)%display_text = 'missing'
    call set_metric(single(1), metric_wall_clock, [0.5_real64], 0.5_real64, &
         0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)
    call set_metric(single(1), metric_cpu_cycles, [10.0_real64], 0.0_real64, &
         0.0_real64, 0.0_real64, 0.0_real64, 0.0_real64)
    allocate(single(1)%metric_present(1, metric_count))
    single(1)%metric_present = .true.
    single(1)%metric_present(1, metric_cpu_cycles) = .false.
    call parse_metrics_selection('cpu_cycles', counter_sel, status, msg)
    call render_report(single(1), text, selection=counter_sel, status=status, &
                       message=msg)
    call check_int(status, 1, 'report unavailable metric fails when skip not set')
    call check_eq(msg, "Metric 'cpu_cycles' is unavailable for 'missing'", &
                  'report unavailable metric message')
    flag = .true.
    call check_true(flag, 'report warning test completed')
  end subroutine test_report_table_retained_and_warnings

  subroutine set_counter_fixture(result, raw_values, present_flags)
    type(command_result_t), intent(inout) :: result
    integer(int64), intent(in) :: raw_values(:)
    logical, intent(in) :: present_flags(:)
    integer :: k, metric, run_index
    real(real64) :: value

    allocate(result%counter_samples(size(present_flags), 5))
    allocate(result%metric_present(size(present_flags), metric_count))
    result%metric_present = .true.
    do run_index = 1, size(present_flags)
       result%counter_samples(run_index, :) = raw_values(1:5)
       result%metric_present(run_index, metric_cpu_cycles:metric_branch_misses) = &
            present_flags(run_index)
    end do
    do k = 1, 5
       metric = metric_cpu_cycles + k - 1
       value = real(raw_values(k), real64)
       call set_metric(result, metric, [value], value, 0.0_real64, value, value, value)
       result%metrics(metric)%outliers = 0
    end do
  end subroutine set_counter_fixture

  subroutine test_counter_json_schema()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: json_text
    integer(int64), parameter :: raw(5) = [1234567890123456789_int64, 2000_int64, &
         3000000_int64, 4000000000_int64, 5_int64]
    integer :: pos_memory, pos_counter, pos_exit

    allocate(results(1))
    results(1)%command_text = 'cmd'
    call set_metric(results(1), metric_wall_clock, [0.5_real64], 0.5_real64, &
         0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)
    call set_metric(results(1), metric_memory_peak_resident, [1024.0_real64], &
         1024.0_real64, 0.0_real64, 1024.0_real64, 1024.0_real64, 1024.0_real64)
    call set_counter_fixture(results(1), raw, [.true.])

    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    call check_contains(json_text, &
         '          "cpu_cycles": {' // achar(10) // &
         '            "value": 1234567890123456789' // achar(10) // &
         '          },', 'json counter measurement integer literal')
    call check_contains(json_text, &
         '          "instructions": {' // achar(10) // &
         '            "value": 2000' // achar(10) // &
         '          },', 'json instructions measurement integer literal')
    call check_contains(json_text, &
         '        "cpu_cycles": {' // achar(10) // &
         '          "count": 1,', 'json counter summary omits unit')
    call check_false_contains(json_text, '"unit": "count"', &
                              'json counter entries have no unit')
    pos_memory = index(json_text, '"memory_peak_resident": {')
    pos_counter = index(json_text, '"cpu_cycles": {')
    pos_exit = index(json_text, '"exit_code":')
    call check_true(pos_memory > 0 .and. pos_counter > pos_memory .and. &
                    pos_exit > pos_counter, &
                    'json counters appear after memory and before exit_code')
    call check_int(count_occurrences(json_text, '"cpu_cycles": {'), 2, &
                   'json cpu_cycles measurement and summary')
    call check_int(count_occurrences(json_text, '"branch_misses": {'), 2, &
                   'json branch_misses measurement and summary')
    call check_contains(json_text, '"value": 5' // achar(10), &
                        'json branch_misses integer value')
    call check_true(summary_keys_sorted(json_text), &
                    'json summary keys sorted alphabetically')
    call check_contains(json_text, '"instructions": {' // achar(10) // &
         '          "count": 1,' // achar(10) // &
         '          "mean": 2000.0,', &
         'json counter summary mean is decimal float')
  end subroutine test_counter_json_schema

  subroutine test_counter_csv_columns()
    type(command_result_t), allocatable :: results(:)
    type(metric_selection_t), allocatable :: selection(:)
    character(len=:), allocatable :: csv_text, header, row, message
    integer(int64), parameter :: raw(5) = [1000_int64, 2000_int64, 3000000_int64, &
         4000000000_int64, 5_int64]
    integer :: status

    allocate(results(1))
    results(1)%command_text = 'cmd'
    call set_metric(results(1), metric_wall_clock, [0.5_real64], 0.5_real64, &
         0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)
    call set_metric(results(1), metric_memory_peak_resident, [1024.0_real64], &
         1024.0_real64, 0.0_real64, 1024.0_real64, 1024.0_real64, 1024.0_real64)
    call set_counter_fixture(results(1), raw, [.true.])

    call parse_metrics_selection('cpu_cycles:count,instructions:k,' // &
         'cache_references:M,cache_misses:B', selection, status, message)
    call check_int(status, 0, 'counter CSV selection parse status 0')
    csv_text = format_csv(results, selection)
    header = 'command,cpu_cycles_unit,cpu_cycles_mean,cpu_cycles_stddev,' // &
         'cpu_cycles_median,cpu_cycles_min,cpu_cycles_max,' // &
         'instructions_unit,instructions_mean,instructions_stddev,' // &
         'instructions_median,instructions_min,instructions_max,' // &
         'cache_references_unit,cache_references_mean,cache_references_stddev,' // &
         'cache_references_median,cache_references_min,cache_references_max,' // &
         'cache_misses_unit,cache_misses_mean,cache_misses_stddev,' // &
         'cache_misses_median,cache_misses_min,cache_misses_max' // achar(10)
    call check_contains(csv_text, header, 'counter CSV header order and columns')
    row = 'cmd,count,' // trim(format_display_number(1000.0_real64)) // ',,' // &
         trim(format_display_number(1000.0_real64)) // ',' // &
         trim(format_display_number(1000.0_real64)) // ',' // &
         trim(format_display_number(1000.0_real64)) // ',k,' // &
         trim(format_display_number(2.0_real64)) // ',,' // &
         trim(format_display_number(2.0_real64)) // ',' // &
         trim(format_display_number(2.0_real64)) // ',' // &
         trim(format_display_number(2.0_real64)) // ',M,' // &
         trim(format_display_number(3.0_real64)) // ',,' // &
         trim(format_display_number(3.0_real64)) // ',' // &
         trim(format_display_number(3.0_real64)) // ',' // &
         trim(format_display_number(3.0_real64)) // ',B,' // &
         trim(format_display_number(4.0_real64)) // ',,' // &
         trim(format_display_number(4.0_real64)) // ',' // &
         trim(format_display_number(4.0_real64)) // ',' // &
         trim(format_display_number(4.0_real64)) // achar(10)
    call check_contains(csv_text, row, 'counter CSV units and scaled values')
  end subroutine test_counter_csv_columns

  subroutine test_counter_incomplete_exports()
    type(command_result_t), allocatable :: results(:)
    type(metric_selection_t), allocatable :: selection(:)
    character(len=:), allocatable :: json_text, csv_text, message
    integer(int64), parameter :: raw(5) = [1000_int64, 2000_int64, 3000_int64, &
         4000_int64, 5000_int64]
    integer :: status

    allocate(results(2))
    results(1)%command_text = 'complete'
    call set_metric(results(1), metric_wall_clock, [0.5_real64], 0.5_real64, &
         0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)
    call set_counter_fixture(results(1), raw, [.true., .true.])
    results(2)%command_text = 'missing'
    call set_metric(results(2), metric_wall_clock, [0.6_real64], 0.6_real64, &
         0.0_real64, 0.6_real64, 0.6_real64, 0.6_real64)
    call set_counter_fixture(results(2), raw, [.false., .false.])

    call parse_metrics_selection('time_wall_clock,cpu_cycles', selection, status, message)
    call check_int(status, 0, 'incomplete CSV selection parse status 0')
    csv_text = format_csv(results, selection)
    call check_contains(csv_text, 'cpu_cycles_unit,cpu_cycles_mean,', &
                        'csv keeps metric complete in some result')
    call check_contains(csv_text, achar(10) // 'missing,s,' // &
         trim(format_display_number(0.6_real64)) // ',,' // &
         trim(format_display_number(0.6_real64)) // ',' // &
         trim(format_display_number(0.6_real64)) // ',' // &
         trim(format_display_number(0.6_real64)) // ',count,,,,,' // achar(10), &
         'csv incomplete command emits unit and empty counter fields')

    deallocate(results)
    allocate(results(1))
    results(1)%command_text = 'missing'
    call set_metric(results(1), metric_wall_clock, [0.6_real64], 0.6_real64, &
         0.0_real64, 0.6_real64, 0.6_real64, 0.6_real64)
    call set_counter_fixture(results(1), raw, [.false., .false.])
    csv_text = format_csv(results, selection)
    call check_false_contains(csv_text, 'cpu_cycles_unit', &
                              'csv omits metric unavailable across all results')
    call check_contains(csv_text, 'command,time_wall_clock_unit,', &
                        'csv retains time metric when counter unavailable')

    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    call check_false_contains(json_text, '"cpu_cycles": {', &
                              'json omits incomplete counter from measurements and summary')
    call check_false_contains(json_text, '"instructions": {', &
                              'json omits all incomplete counters')

    deallocate(results)
    allocate(results(1))
    results(1)%command_text = 'partial'
    call set_metric(results(1), metric_wall_clock, [0.4_real64, 0.5_real64], &
         0.45_real64, 0.07071067811865475_real64, 0.45_real64, 0.4_real64, 0.5_real64)
    call set_counter_fixture(results(1), raw, [.true., .false.])
    json_text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
    call check_int(count_occurrences(json_text, '"cpu_cycles": {'), 1, &
                   'json partial counter appears only in present measurement')
    call check_contains(json_text, '"value": 5000' // achar(10) // &
         '          },' // achar(10) // &
         '          "exit_code": 0', &
         'json measurement omits absent counter and keeps exit_code')
  end subroutine test_counter_incomplete_exports

  subroutine test_counter_report_and_markdown()
    type(command_result_t), allocatable :: results(:)
    type(metric_selection_t), allocatable :: selection(:)
    character(len=:), allocatable :: actual, message
    integer(int64), parameter :: raw(5) = [150000_int64, 200000_int64, 300000_int64, &
         400000_int64, 500000_int64]
    integer :: status

    allocate(results(2))
    results(1)%command_text = 'one'
    call set_counter_fixture(results(1), raw, [.true.])
    call set_metric(results(1), metric_wall_clock, [0.5_real64], 0.5_real64, &
         0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)
    results(1)%metrics(metric_cpu_cycles)%mean = 150000.0_real64
    results(1)%metrics(metric_cpu_cycles)%median = 150000.0_real64
    results(1)%metrics(metric_cpu_cycles)%minimum = 150000.0_real64
    results(1)%metrics(metric_cpu_cycles)%maximum = 150000.0_real64

    call parse_metrics_selection('cpu_cycles', selection, status, message)
    call check_int(status, 0, 'counter report selection parse status 0')
    call capture_report(results(1:1), text=actual, selection=selection)
    call check_contains(actual, '  CPU cycles    150.0 k', &
                        'report counter auto k row')
    call check_contains(actual, 'Outliers: CPU cycles 0', &
                        'report counter outlier retained line')
    call check_contains(actual, '95% CI [k]: N/A', &
                        'report counter auto k CI line')

    call parse_metrics_selection('cpu_cycles:count', selection, status, message)
    call capture_report(results(1:1), text=actual, selection=selection)
    call check_contains(actual, '  CPU cycles  150000.0', &
                        'report counter explicit count row')
    call check_contains(actual, '95% CI [count]: N/A', &
                        'report counter count CI bracket omits suffix in table only')
    call check_false_contains(actual, '150000.0 count', &
                              'report counter base count omits unit suffix')

    results(1)%metric_present(:, metric_cpu_cycles) = .false.
    call capture_report(results(1:1), text=actual, selection=selection, skip_unavailable=.true.)
    call check_false_contains(actual, 'CPU cycles', &
                              'report skips unavailable counter when skip set')
    call check_contains(actual, 'Outliers: ' // achar(10), &
                        'report retained outliers line when primary skipped')

    results(1)%metric_present(:, metric_cpu_cycles) = .true.
    results(2)%command_text = 'two'
    call set_counter_fixture(results(2), raw, [.true.])
    call set_metric(results(2), metric_wall_clock, [0.5_real64], 0.5_real64, &
         0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)
    results(2)%metrics(metric_cpu_cycles)%mean = 300000.0_real64
    results(2)%metrics(metric_cpu_cycles)%median = 300000.0_real64
    results(2)%metrics(metric_cpu_cycles)%minimum = 300000.0_real64
    results(2)%metrics(metric_cpu_cycles)%maximum = 300000.0_real64
    call check_eq(format_markdown(results, metric_cpu_cycles), &
         '| Command | Mean CPU cycles [k] | Change | Factor |' // achar(10) // &
         '|:---|---:|---:|:---|' // achar(10) // &
         '| `one` | 150.0 |  |  |' // achar(10) // &
         '| `two` | 300.0 | +100.0% | (2.0x more) |' // achar(10), &
         'markdown counter primary label auto unit and more direction')
  end subroutine test_counter_report_and_markdown

  subroutine test_asciidoc_orgmode_tables()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: expected, actual, message
    integer :: status

    allocate(results(2))
    results(1)%command_text = 'sleep 0.1'
    results(1)%display_text = 'sleep 0.1'
    call set_metrics(results(1), [0.09_real64, 0.10_real64, 0.14_real64], &
         0.11_real64, 0.026457513110645905_real64, 0.10_real64, 0.09_real64, 0.14_real64)
    results(2)%command_text = 'sleep | `2`'
    results(2)%display_text = 'sleep | `2`'
    call set_metrics(results(2), [2.0_real64, 3.0_real64, 4.0_real64], &
         3.0_real64, 1.0_real64, 3.0_real64, 2.0_real64, 4.0_real64)

    expected = '[cols="<,>,>,<"]' // achar(10) // &
         '|===' // achar(10) // &
         '| Command' // achar(10) // &
         '| Mean Wall Time [ms]' // achar(10) // &
         '| Change' // achar(10) // &
         '| Factor' // achar(10) // &
         achar(10) // &
         '| `sleep 0.1`' // achar(10) // &
         '| 110.0 ' // char(194) // char(177) // ' 26.5' // achar(10) // &
         '|' // achar(10) // &
         '|' // achar(10) // &
         achar(10) // &
         '| `sleep \| `2``' // achar(10) // &
         '| 3000.0 ' // char(194) // char(177) // ' 1000.0' // achar(10) // &
         '| +2627.3%' // achar(10) // &
         '| (27.3x slower)' // achar(10) // &
         '|===' // achar(10)
    actual = format_asciidoc(results, status=status, message=message)
    call check_int(status, 0, 'asciidoc two-command status 0')
    call check_eq(actual, expected, 'asciidoc two-command table layout')

    expected = '| Command  |  Mean Wall Time [ms] |  Change |  Factor |' // achar(10) // &
         '|--+--+--+--|' // achar(10) // &
         '| =sleep 0.1=  |  110.0 ' // char(194) // char(177) // ' 26.5 |   |   |' // &
         achar(10) // &
         '| =sleep \| `2`=  |  3000.0 ' // char(194) // char(177) // &
         ' 1000.0 |  +2627.3% |  (27.3x slower) |' // achar(10)
    actual = format_orgmode(results, status=status, message=message)
    call check_int(status, 0, 'orgmode two-command status 0')
    call check_eq(actual, expected, 'orgmode two-command table layout')

    deallocate(results)
    allocate(results(1))
    results(1)%command_text = 'true'
    results(1)%display_text = 'true'
    call set_metric(results(1), metric_wall_clock, [0.000123_real64], &
         0.000123_real64, 0.0_real64, 0.000123_real64, &
         0.000123_real64, 0.000123_real64)
    call set_metric(results(1), metric_memory_peak_resident, [3670016.0_real64], &
         3670016.0_real64, 0.0_real64, 3670016.0_real64, &
         3670016.0_real64, 3670016.0_real64)

    expected = '[cols="<,>,>,<"]' // achar(10) // &
         '|===' // achar(10) // &
         '| Command' // achar(10) // &
         '| Mean Wall Time [' // char(194) // char(181) // 's]' // achar(10) // &
         '| Change' // achar(10) // &
         '| Factor' // achar(10) // &
         achar(10) // &
         '| `true`' // achar(10) // &
         '| 123.0' // achar(10) // &
         '|' // achar(10) // &
         '|' // achar(10) // &
         '|===' // achar(10)
    actual = format_asciidoc(results, status=status, message=message)
    call check_int(status, 0, 'asciidoc auto unit status 0')
    call check_eq(actual, expected, 'asciidoc auto micro unit single run')

    expected = '| Command  |  Mean Wall Time [' // char(194) // char(181) // &
         's] |  Change |  Factor |' // achar(10) // &
         '|--+--+--+--|' // achar(10) // &
         '| =true=  |  123.0 |   |   |' // achar(10)
    actual = format_orgmode(results, status=status, message=message)
    call check_eq(actual, expected, 'orgmode auto micro unit single run')

    actual = format_asciidoc(results, metric_wall_clock, 'ms', status, message)
    call check_contains(actual, '| Mean Wall Time [ms]' // achar(10), &
                        'asciidoc explicit unit')
    call check_contains(actual, '| 0.1' // achar(10), 'asciidoc explicit unit value')
    actual = format_orgmode(results, metric_wall_clock, 'ms', status, message)
    call check_contains(actual, '| Command  |  Mean Wall Time [ms] |  Change |  Factor |', &
                        'orgmode explicit unit')

    expected = '[cols="<,>,>,<"]' // achar(10) // &
         '|===' // achar(10) // &
         '| Command' // achar(10) // &
         '| Mean Memory [MiB]' // achar(10) // &
         '| Change' // achar(10) // &
         '| Factor' // achar(10) // &
         achar(10) // &
         '| `true`' // achar(10) // &
         '| 3.5' // achar(10) // &
         '|' // achar(10) // &
         '|' // achar(10) // &
         '|===' // achar(10)
    actual = format_asciidoc(results, metric_memory_peak_resident, status=status, message=message)
    call check_eq(actual, expected, 'asciidoc memory primary label and unit')
  end subroutine test_asciidoc_orgmode_tables

  subroutine test_markup_unavailable()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: text, message
    integer :: status

    allocate(results(1))
    results(1)%command_text = 'cmd'
    results(1)%name = 'alias'
    call set_metric(results(1), metric_wall_clock, [0.5_real64], &
         0.5_real64, 0.0_real64, 0.5_real64, 0.5_real64, 0.5_real64)
    allocate(results(1)%metric_present(1, metric_count))
    results(1)%metric_present = .false.
    results(1)%metric_present(1, metric_wall_clock) = .true.

    text = format_asciidoc(results, metric_cpu_cycles, status=status, message=message)
    call check_int(status, 1, 'asciidoc unavailable primary status 1')
    call check_eq(message, "Metric 'cpu_cycles' is unavailable for 'alias'", &
                  'asciidoc unavailable primary diagnostic')
    call check_eq(text, '', 'asciidoc unavailable primary emits no table')
    text = format_orgmode(results, metric_cpu_cycles, status=status, message=message)
    call check_int(status, 1, 'orgmode unavailable primary status 1')
    call check_eq(message, "Metric 'cpu_cycles' is unavailable for 'alias'", &
                  'orgmode unavailable primary diagnostic')
    text = format_markdown(results, metric_cpu_cycles, status=status, message=message)
    call check_int(status, 1, 'markdown unavailable primary status 1')
    call check_eq(message, "Metric 'cpu_cycles' is unavailable for 'alias'", &
                  'markdown unavailable primary diagnostic')
  end subroutine test_markup_unavailable

  subroutine test_number_notation()
    real(real64) :: negative_zero, smallest_subnormal

    negative_zero = ieee_value(0.0_real64, ieee_negative_zero)
    smallest_subnormal = transfer(1_int64, 0.0_real64)

    call check_eq(format_number(0.30000000000000004_real64), &
         '0.30000000000000004', 'json shortest roundtrip decimal')
    call check_eq(format_number(2.6457513110645907_real64), &
         '2.6457513110645907', 'json square root shortest decimal')
    call check_eq(format_number(1.0e-7_real64), '1e-7', 'json ryu small exponent')
    call check_eq(format_number(1.0e16_real64), '1e+16', 'json ryu large exponent')
    call check_eq(format_number(-0.5_real64), '-0.5', 'json negative decimal')
    call check_eq(format_display_number(0.30000000000000004_real64), &
         '0.30000000000000004', 'csv shortest roundtrip decimal')
    call check_eq(format_display_number(1.0e20_real64), &
         '100000000000000000000', 'csv large integral without exponent')
    call check_eq(format_display_number(1.0e-7_real64), '0.0000001', &
         'csv small decimal without exponent')
    call check_eq(format_display_number(-1024.0_real64), '-1024', &
         'csv negative integral')
    call check_true(ieee_signbit(negative_zero), 'negative zero sign bit')
    call check_eq(format_number(negative_zero), '-0.0', &
                  'json negative zero')
    call check_eq(format_display_number(negative_zero), '-0', &
                  'csv negative zero')
    call check_eq(format_number(smallest_subnormal), '5e-324', &
                  'json smallest subnormal')
    call check_eq(format_display_number(smallest_subnormal), &
                  '0.' // repeat('0', 323) // '5', 'csv smallest subnormal')
  end subroutine test_number_notation

  subroutine test_number_notation_formats()
    type(command_result_t), allocatable :: results(:)
    real(real64) :: negative_zero, values(11), parsed
    character(len=32) :: commands(11)
    character(len=40) :: expected_json(11)
    character(len=360) :: expected_csv(11)
    character(len=:), allocatable :: text, expected, expected_md, expected_adoc
    character(len=:), allocatable :: expected_org, fixed_text
    character(len=1) :: nl
    integer :: i, ios

    nl = achar(10)
    negative_zero = ieee_value(0.0_real64, ieee_negative_zero)
    values = [negative_zero, transfer(1_int64, 0.0_real64), &
         1.7976931348623157e308_real64, 1.0e-7_real64, 1.0e16_real64, &
         1.0e20_real64, 0.5_real64, 9.6_real64, &
         6.84940421565126e-195_real64, 9.999999999999998_real64, &
         0.9999999999999999_real64]
    commands = [character(len=32) :: 'negzero', 'subnormal', 'maxdouble', &
         'powten-small', 'powten-large', 'powten-e20', 'p1-half', 'p2-cross', &
         'p15-power', 'p16-cross', 'p16-under1']
    expected_json = [character(len=40) :: '-0.0', '5e-324', &
         '1.7976931348623157e+308', '1e-7', '1e+16', '1e+20', '0.5', '9.6', &
         '6.84940421565126e-195', '9.999999999999998', '0.9999999999999999']
    expected_csv(1) = '-0'
    expected_csv(2) = '0.' // repeat('0', 323) // '5'
    expected_csv(3) = '17976931348623157' // repeat('0', 292)
    expected_csv(4) = '0.0000001'
    expected_csv(5) = '10000000000000000'
    expected_csv(6) = '1' // repeat('0', 20)
    expected_csv(7) = '0.5'
    expected_csv(8) = '9.6'
    expected_csv(9) = '0.' // repeat('0', 194) // '684940421565126'
    expected_csv(10) = '9.999999999999998'
    expected_csv(11) = '0.9999999999999999'

    do i = 1, 11
       allocate(results(1))
       results(1)%command_text = trim(commands(i))
       results(1)%display_text = trim(commands(i))
       if (i == 1) then
          call set_metric(results(1), metric_wall_clock, [values(i)], &
               0.0_real64, 0.0_real64, values(i), values(i), values(i))
       else
          call set_metric(results(1), metric_wall_clock, [values(i)], &
               values(i), 0.0_real64, values(i), values(i), values(i))
       end if

       call check_eq(format_number(values(i)), trim(expected_json(i)), &
                     'json edge notation ' // trim(commands(i)))
       call check_eq(format_display_number(values(i)), trim(expected_csv(i)), &
                     'csv edge notation ' // trim(commands(i)))
       if (i /= 1) then
          read(expected_json(i), *, iostat=ios) parsed
          call check_true(ios == 0 .and. &
               transfer(parsed, 0_int64) == transfer(values(i), 0_int64), &
               'json edge roundtrip ' // trim(commands(i)))
          read(expected_csv(i), *, iostat=ios) parsed
          call check_true(ios == 0 .and. &
               transfer(parsed, 0_int64) == transfer(values(i), 0_int64), &
               'csv edge roundtrip ' // trim(commands(i)))
       end if

       text = format_json(results, '2026-01-01T00:00:00Z', 'Linux', 'x86_64')
       call check_contains(text, '"value": ' // trim(expected_json(i)) // ',', &
            'json export value notation ' // trim(commands(i)))
       if (i == 1) then
          call check_contains(text, '"mean": 0.0,', &
               'json export mean notation ' // trim(commands(i)))
       else
          call check_contains(text, '"mean": ' // trim(expected_json(i)) // ',', &
               'json export mean notation ' // trim(commands(i)))
       end if
       call check_contains(text, '"median": ' // trim(expected_json(i)) // ',', &
            'json export median notation ' // trim(commands(i)))
       call check_contains(text, '"min": ' // trim(expected_json(i)) // ',', &
            'json export min notation ' // trim(commands(i)))
       call check_contains(text, '"max": ' // trim(expected_json(i)) // nl, &
            'json export max notation ' // trim(commands(i)))

       text = format_csv(results)
       if (i == 1) then
          expected = trim(commands(i)) // ',s,0,,-0,-0,-0' // nl
       else
          expected = trim(commands(i)) // ',s,' // trim(expected_csv(i)) // &
               ',,' // trim(expected_csv(i)) // ',' // trim(expected_csv(i)) // &
               ',' // trim(expected_csv(i)) // nl
       end if
       call check_eq(text, 'command,time_wall_clock_unit,time_wall_clock_mean,' // &
            'time_wall_clock_stddev,time_wall_clock_median,time_wall_clock_min,' // &
            'time_wall_clock_max' // nl // expected, &
            'csv export row notation ' // trim(commands(i)))

       if (i == 1) then
          fixed_text = expected_fixed3(0.0_real64)
       else
          fixed_text = expected_fixed3(values(i))
       end if
       expected_md = '| Command | Mean Wall Time [s] | Change | Factor |' // nl // &
            '|:---|---:|---:|:---|' // nl // &
            '| `' // trim(commands(i)) // '` | ' // fixed_text // ' |  |  |' // nl
       text = format_markdown(results, metric_wall_clock, 's')
       call check_eq(text, expected_md, &
                     'markdown export notation ' // trim(commands(i)))

       expected_adoc = '[cols="<,>,>,<"]' // nl // '|===' // nl // &
            '| Command' // nl // '| Mean Wall Time [s]' // nl // &
            '| Change' // nl // '| Factor' // nl // nl // &
            '| `' // trim(commands(i)) // '`' // nl // &
            '| ' // fixed_text // nl // '|' // nl // '|' // nl // &
            '|===' // nl
       text = format_asciidoc(results, metric_wall_clock, 's')
       call check_eq(text, expected_adoc, &
                     'asciidoc export notation ' // trim(commands(i)))

       expected_org = '| Command  |  Mean Wall Time [s] |  Change |  Factor |' // nl // &
            '|--+--+--+--|' // nl // &
            '| =' // trim(commands(i)) // '=  |  ' // fixed_text // &
            ' |   |   |' // nl
       text = format_orgmode(results, metric_wall_clock, 's')
       call check_eq(text, expected_org, &
                     'orgmode export notation ' // trim(commands(i)))
       deallocate(results)
    end do
  end subroutine test_number_notation_formats

  subroutine test_decimal_property_corpus()
    integer, parameter :: random_count = 2048
    integer, parameter :: edge_count = 32
    real(real64) :: edges(edge_count), value
    integer(int64) :: state, bits
    integer :: i, count, negative_count, corpus_failures

    edges(1) = ieee_value(0.0_real64, ieee_negative_zero)
    edges(2) = transfer(1_int64, 0.0_real64)
    edges(3) = transfer(ibset(1_int64, 63), 0.0_real64)
    edges(4) = transfer(4503599627370496_int64, 0.0_real64)
    edges(5) = transfer(ibset(4503599627370496_int64, 63), 0.0_real64)
    edges(6) = transfer(9218868437227405311_int64, 0.0_real64)
    edges(7) = transfer(ibset(9218868437227405311_int64, 63), 0.0_real64)
    edges(8) = 9.6_real64
    edges(9) = 9.999999999999998_real64
    edges(10) = 0.9999999999999999_real64
    edges(11) = 1.0e-7_real64
    edges(12) = 1.0e16_real64
    edges(13) = 1.0e20_real64
    edges(14) = transfer(ishft(378_int64, 52), 0.0_real64)
    edges(15) = transfer(ibset(ishft(378_int64, 52), 63), 0.0_real64)
    edges(16) = 1.0e-5_real64
    edges(17) = nearest(1.0e-5_real64, -1.0_real64)
    edges(18) = nearest(1.0e-5_real64, 1.0_real64)
    edges(19) = nearest(1.0e16_real64, -1.0_real64)
    edges(20) = nearest(1.0e16_real64, 1.0_real64)
    edges(21) = 1.0e15_real64
    edges(22) = 1.0e-6_real64
    edges(23) = 1.0e-4_real64
    edges(24) = 0.000000000001_real64
    edges(25) = 0.123456789012_real64
    edges(26) = 0.123456789013_real64
    edges(27) = 0.999999999999_real64
    edges(28) = 1.000000000001_real64
    edges(29) = -0.123456789012_real64
    edges(30) = 9.999999999999_real64
    edges(31) = 0.0_real64
    edges(32) = 1.0_real64

    corpus_failures = 0
    count = 0
    do i = 1, edge_count
       value = edges(i)
       call check_decimal_value(value, count, corpus_failures)
    end do

    state = 88172645463325252_int64
    negative_count = 0
    do while (count < edge_count + random_count)
       state = ieor(state, ishft(state, 13))
       state = ieor(state, ishft(state, -7))
       state = ieor(state, ishft(state, 17))
       bits = state
       value = transfer(bits, 0.0_real64)
       if (.not. ieee_is_finite(value)) cycle
       if (ieee_signbit(value)) negative_count = negative_count + 1
       call check_decimal_value(value, count, corpus_failures)
    end do

    if (negative_count == 0 .or. negative_count >= random_count) then
       corpus_failures = corpus_failures + 1
       write(error_unit, '(A,I0)') &
            'FAIL: decimal property random sign coverage negative_count=', negative_count
    end if
    if (corpus_failures == 0) then
       write(output_unit, '(A,I0,A,I0,A,I0,A,I0,A)') &
            'ok: decimal property corpus: xorshift64 seed 88172645463325252, ', &
            count, ' values (', edge_count, ' explicit + ', random_count, &
            ' random finite binary64 patterns), ', negative_count, &
            ' negative random values'
    else
       failures = failures + corpus_failures
    end if
  end subroutine test_decimal_property_corpus

  subroutine check_decimal_value(value, count, corpus_failures)
    real(real64), intent(in) :: value
    integer, intent(inout) :: count, corpus_failures
    real(real64) :: parsed
    integer(int64) :: bits
    integer :: ios
    character(len=:), allocatable :: json_text, display_text
    character(len=256) :: detail
    logical :: ok, json_grammar, display_grammar, json_roundtrip, display_roundtrip
    logical :: json_policy, display_policy, sign_ok

    count = count + 1
    bits = transfer(value, 0_int64)
    json_text = format_number(value)
    display_text = format_display_number(value)

    json_grammar = is_json_number(json_text)
    display_grammar = is_plain_decimal(display_text)
    json_policy = json_notation_policy_ok(json_text)

    sign_ok = .true.
    if (bits == 0_int64 .or. bits == ibset(0_int64, 63)) then
       if (ieee_signbit(value)) then
          sign_ok = len(json_text) > 0 .and. json_text(1:1) == '-' .and. &
               len(display_text) > 0 .and. display_text(1:1) == '-'
          json_policy = json_text == '-0.0'
       else
          sign_ok = json_text == '0.0' .and. display_text == '0'
       end if
    else if (ieee_signbit(value)) then
       sign_ok = json_text(1:1) == '-' .and. display_text(1:1) == '-'
    else
       sign_ok = json_text(1:1) /= '-' .and. display_text(1:1) /= '-'
    end if

    display_policy = display_grammar .and. sign_ok .and. &
         index(display_text, 'e') == 0 .and. index(display_text, 'E') == 0 .and. &
         index(display_text, 'NaN') == 0 .and. index(display_text, 'Inf') == 0

    read(json_text, *, iostat=ios) parsed
    json_roundtrip = ios == 0 .and. transfer(parsed, 0_int64) == bits
    read(display_text, *, iostat=ios) parsed
    display_roundtrip = ios == 0 .and. transfer(parsed, 0_int64) == bits

    ok = ieee_is_finite(value) .and. json_grammar .and. display_grammar .and. &
         json_policy .and. display_policy .and. json_roundtrip .and. &
         display_roundtrip .and. index(json_text, 'D') == 0 .and. &
         index(json_text, 'E') == 0 .and. index(json_text, 'NaN') == 0 .and. &
         index(json_text, 'Inf') == 0 .and. &
         .not. (len(json_text) > 0 .and. json_text(1:1) == '+')
    if (.not. ok) then
       corpus_failures = corpus_failures + 1
       if (corpus_failures <= 5) then
          write(detail, '(A,Z16.16,A,L1,A,L1,A,L1,A,L1,A,L1,A,L1)') &
               'FAIL: decimal property bits ', bits, ' grammar=', json_grammar, &
               '/', display_grammar, ' policy=', json_policy, '/', &
               display_policy, ' roundtrip=', json_roundtrip, '/', &
               display_roundtrip
          write(error_unit, '(A)') trim(detail)
          write(error_unit, '(A,A,A)') '  json=[', json_text, ']'
          write(error_unit, '(A,A,A)') '  display=[', display_text, ']'
       end if
    end if
  end subroutine check_decimal_value

  pure logical function is_json_number(text) result(valid)
    character(len=*), intent(in) :: text
    integer :: i, n

    valid = .false.
    n = len(text)
    if (n == 0) return
    i = 1
    if (text(1:1) == '-') i = 2
    if (i > n) return
    if (text(i:i) == '0') then
       i = i + 1
    else if (text(i:i) >= '1' .and. text(i:i) <= '9') then
       do while (i <= n)
          if (text(i:i) < '0' .or. text(i:i) > '9') exit
          i = i + 1
       end do
    else
       return
    end if
    if (i <= n) then
       if (text(i:i) == '.') then
          i = i + 1
          if (i > n) return
          if (text(i:i) < '0' .or. text(i:i) > '9') return
          do while (i <= n)
             if (text(i:i) < '0' .or. text(i:i) > '9') exit
             i = i + 1
          end do
       end if
    end if
    if (i <= n) then
       if (text(i:i) == 'e') then
          i = i + 1
          if (i <= n) then
             if (text(i:i) == '+' .or. text(i:i) == '-') i = i + 1
          end if
          if (i > n) return
          if (text(i:i) < '0' .or. text(i:i) > '9') return
          do while (i <= n)
             if (text(i:i) < '0' .or. text(i:i) > '9') exit
             i = i + 1
          end do
       end if
    end if
    valid = i > n
  end function is_json_number

  pure logical function is_plain_decimal(text) result(valid)
    character(len=*), intent(in) :: text
    integer :: i, n

    valid = .false.
    n = len(text)
    if (n == 0) return
    i = 1
    if (text(1:1) == '-') i = 2
    if (i > n) return
    if (text(i:i) < '0' .or. text(i:i) > '9') return
    do while (i <= n)
       if (text(i:i) < '0' .or. text(i:i) > '9') exit
       i = i + 1
    end do
    if (i <= n) then
       if (text(i:i) /= '.') return
       i = i + 1
       if (i > n) return
       if (text(i:i) < '0' .or. text(i:i) > '9') return
       do while (i <= n)
          if (text(i:i) < '0' .or. text(i:i) > '9') exit
          i = i + 1
       end do
    end if
    valid = i > n
  end function is_plain_decimal

  pure logical function all_zero_chars(text, start, finish) result(all_zero)
    character(len=*), intent(in) :: text
    integer, intent(in) :: start, finish
    integer :: i

    all_zero = .true.
    if (finish < start) return
    do i = start, finish
       if (text(i:i) /= '0') then
          all_zero = .false.
          return
       end if
    end do
  end function all_zero_chars

  pure logical function json_notation_policy_ok(text) result(ok)
    character(len=*), intent(in) :: text
    integer :: epos, i, n, start, dotpos, first, exp10, exp_digits
    logical :: negative_exp

    ok = .true.
    n = len(text)
    epos = index(text, 'e')
    if (epos > 0) then
       i = epos + 1
       negative_exp = .false.
       if (i <= n) then
          if (text(i:i) == '-') then
             negative_exp = .true.
             i = i + 1
          else if (text(i:i) == '+') then
             i = i + 1
          end if
       end if
       exp10 = 0
       exp_digits = 0
       do while (i <= n)
          if (text(i:i) < '0' .or. text(i:i) > '9') exit
          exp10 = exp10 * 10 + iachar(text(i:i)) - iachar('0')
          exp_digits = exp_digits + 1
          i = i + 1
       end do
       if (exp_digits == 0) then
          ok = .false.
          return
       end if
       if (negative_exp) exp10 = -exp10
       ok = exp10 < -5 .or. exp10 >= 16
       return
    end if
    start = 1
    if (text(1:1) == '-') start = 2
    if (all_zero_chars(text, start, n) .or. &
        (start < n .and. text(start:start) == '0' .and. &
         text(start+1:start+1) == '.' .and. &
         all_zero_chars(text, start+2, n))) then
       ok = .true.
       return
    end if
    dotpos = index(text, '.')
    if (dotpos == 0) then
       exp10 = n - start
    else if (start < dotpos) then
       exp10 = dotpos - start - 1
    else
       first = dotpos + 1
       do while (first <= n)
          if (text(first:first) /= '0') exit
          first = first + 1
       end do
       if (first > n) then
          ok = .true.
          return
       end if
       exp10 = -(first - dotpos)
    end if
    ok = exp10 >= -5 .and. exp10 < 16
  end function json_notation_policy_ok

  function expected_fixed3(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=512) :: buffer

    write(buffer, '(F0.3)') value
    text = trim(adjustl(buffer))
    if (len(text) >= 1) then
       if (text(1:1) == '.') text = '0' // text
    end if
  end function expected_fixed3

  subroutine test_export_release_cycles()
    type(command_result_t), allocatable :: results(:)
    character(len=:), allocatable :: path, missing_path, text, message
    integer :: fd_before, status, i
    logical :: cycles_ok, csv_ok, open_errors_ok, messages_ok, ok

    allocate(results(1))
    results(1)%command_text = 'true'
    call set_metrics(results(1), [0.1_real64], 0.1_real64, 0.0_real64, &
         0.1_real64, 0.1_real64, 0.1_real64)
    path = temp_export_path()
    missing_path = path // '.missing/out.json'

    fd_before = count_open_fds()
    cycles_ok = .true.
    do i = 1, 50
       call write_json_export(results, 0_int64, path, status, message)
       if (status /= 0) cycles_ok = .false.
       call read_text_file(path, text, ok)
       if (.not. ok) cycles_ok = .false.
       if (len(text) == 0) cycles_ok = .false.
       call remove_file(path)
       call create_export_file(path, status, message)
       if (status /= 0) cycles_ok = .false.
       call remove_file(path)
    end do
    call check_true(cycles_ok, 'export release: repeated json and create cycles succeed')
    call check_int(count_open_fds(), fd_before, &
         'export release: descriptors unchanged after write cycles')

    csv_ok = .true.
    do i = 1, 20
       call write_csv_export(results, path, status, message)
       if (status /= 0) csv_ok = .false.
       call remove_file(path)
    end do
    call check_true(csv_ok, 'export release: repeated csv write cycles succeed')
    call check_int(count_open_fds(), fd_before, &
         'export release: descriptors unchanged after csv cycles')

    open_errors_ok = .true.
    messages_ok = .true.
    do i = 1, 50
       call write_json_export(results, 0_int64, missing_path, status, message)
       if (status /= 1) open_errors_ok = .false.
       if (index(message, 'Could not create export file') == 0) messages_ok = .false.
       call create_export_file(missing_path, status, message)
       if (status /= 1) open_errors_ok = .false.
       if (index(message, 'Could not create export file') == 0) messages_ok = .false.
    end do
    call check_true(open_errors_ok, 'export release: repeated open errors return status 1')
    call check_true(messages_ok, 'export release: repeated open errors keep diagnostic')
    call check_int(count_open_fds(), fd_before, &
         'export release: descriptors unchanged after open errors')

    if (path_exists('/dev/full')) then
       call write_csv_export(results, '/dev/full', status, message)
       call check_int(status, 1, 'export release: /dev/full write error status')
       call check_true(index(message, 'Failed to export results') > 0, &
            'export release: /dev/full write error diagnostic')
       call check_int(count_open_fds(), fd_before, &
            'export release: descriptors unchanged after write error')
    else
       write(output_unit, '(A)') 'skip: export release /dev/full write error (device absent)'
    end if
    deallocate(results)
  end subroutine test_export_release_cycles

  function count_open_fds() result(count)
    integer :: count, fd

    count = 0
    do fd = 0, 1023
       if (c_fcntl_getfd(int(fd, c_int), 1_c_int) /= -1_c_int) count = count + 1
    end do
  end function count_open_fds

  pure function summary_keys_sorted(json_text) result(sorted)
    character(len=*), intent(in) :: json_text
    logical :: sorted
    character(len=24), parameter :: names(10) = [character(len=24) :: &
         'branch_misses', 'cache_misses', 'cache_references', 'cpu_cycles', &
         'instructions', 'memory_peak_resident', 'time_cpu', 'time_system', &
         'time_user', 'time_wall_clock']
    integer :: start, pos, previous, k

    sorted = .false.
    start = index(json_text, '"summary": {')
    if (start == 0) return
    previous = 0
    do k = 1, 10
       pos = index(json_text(start:), '"' // trim(names(k)) // '": {')
       if (pos <= 0 .or. pos <= previous) return
       previous = pos
    end do
    sorted = .true.
  end function summary_keys_sorted

  subroutine capture_report(results, text, selection, skip_unavailable, &
                             color_enabled, compact)
    type(command_result_t), intent(in) :: results(:)
    character(len=:), allocatable, intent(out) :: text
    type(metric_selection_t), intent(in), optional :: selection(:)
    logical, intent(in), optional :: skip_unavailable, color_enabled, compact
    character(len=:), allocatable :: chunk, err_message
    integer :: i, report_status

    text = ''
    do i = 1, size(results)
       if (present(selection)) then
          if (i > 1) then
             call render_report(results(i), chunk, selection=selection, index=i, &
                  reference=results(1), skip_unavailable=skip_unavailable, &
                  color_enabled=color_enabled, compact=compact, &
                  include_separator=.true., status=report_status, message=err_message)
          else
             call render_report(results(i), chunk, selection=selection, index=i, &
                  skip_unavailable=skip_unavailable, color_enabled=color_enabled, &
                  compact=compact, include_separator=.true., &
                  status=report_status, message=err_message)
          end if
       else
          if (i > 1) then
             call render_report(results(i), chunk, index=i, reference=results(1), &
                  skip_unavailable=skip_unavailable, color_enabled=color_enabled, &
                  compact=compact, include_separator=.true., &
                  status=report_status, message=err_message)
          else
             call render_report(results(i), chunk, index=i, &
                  skip_unavailable=skip_unavailable, color_enabled=color_enabled, &
                  compact=compact, include_separator=.true., &
                  status=report_status, message=err_message)
          end if
       end if
       if (report_status /= 0) then
          text = text // err_message
          return
       end if
       text = text // chunk
    end do
  end subroutine capture_report

  subroutine set_metric(result, metric, samples, mean_value, stddev_value, &
                        median_value, min_value, max_value)
    type(command_result_t), intent(inout) :: result
    integer, intent(in) :: metric
    real(real64), intent(in) :: samples(:)
    real(real64), intent(in) :: mean_value, stddev_value, median_value, min_value, max_value

    allocate(result%metrics(metric)%samples(size(samples)))
    result%metrics(metric)%samples = samples
    call set_metric_stats(result, metric, mean_value, stddev_value, median_value, &
                          min_value, max_value)
  end subroutine set_metric

  subroutine set_metric_stats(result, metric, mean_value, stddev_value, &
                              median_value, min_value, max_value)
    type(command_result_t), intent(inout) :: result
    integer, intent(in) :: metric
    real(real64), intent(in) :: mean_value, stddev_value, median_value, min_value, max_value

    result%metrics(metric)%mean = mean_value
    result%metrics(metric)%stddev = stddev_value
    result%metrics(metric)%median = median_value
    result%metrics(metric)%minimum = min_value
    result%metrics(metric)%maximum = max_value
  end subroutine set_metric_stats

  subroutine set_metrics(result, samples, mean_value, stddev_value, &
                         median_value, min_value, max_value)
    type(command_result_t), intent(inout) :: result
    real(real64), intent(in) :: samples(:)
    real(real64), intent(in) :: mean_value, stddev_value, median_value, min_value, max_value
    integer :: metric

    do metric = 1, metric_count
       call set_metric(result, metric, samples, mean_value, stddev_value, &
                       median_value, min_value, max_value)
    end do
  end subroutine set_metrics

  pure function expected_measurement(value, exit_text) result(text)
    real(real64), intent(in) :: value
    character(len=*), intent(in) :: exit_text
    character(len=:), allocatable :: text

    text = achar(10) // &
         '        {' // achar(10) // &
         '          "time_wall_clock": {' // achar(10) // &
         '            "value": ' // format_number(value) // ',' // achar(10) // &
         '            "unit": "second"' // achar(10) // &
         '          },' // achar(10) // &
         '          "time_cpu": {' // achar(10) // &
         '            "value": ' // format_number(value) // ',' // achar(10) // &
         '            "unit": "second"' // achar(10) // &
         '          },' // achar(10) // &
         '          "time_user": {' // achar(10) // &
         '            "value": ' // format_number(value) // ',' // achar(10) // &
         '            "unit": "second"' // achar(10) // &
         '          },' // achar(10) // &
         '          "time_system": {' // achar(10) // &
         '            "value": ' // format_number(value) // ',' // achar(10) // &
         '            "unit": "second"' // achar(10) // &
         '          },' // achar(10) // &
         '          "memory_peak_resident": {' // achar(10) // &
         '            "value": ' // format_number(value) // ',' // achar(10) // &
         '            "unit": "byte"' // achar(10) // &
         '          },' // achar(10) // &
         '          "exit_code": ' // exit_text // achar(10) // &
         '        }'
  end function expected_measurement

  subroutine fill_long_results(results)
    type(command_result_t), intent(inout) :: results(:)
    integer :: i

    results(1)%command_text = 'echo "a"\path|`tick`' // achar(10) // 'x' // achar(1) // &
         char(195) // char(169) // ',b'
    results(1)%exit_codes = [0, 5, 137]
    call set_metrics(results(1), [0.5_real64, 1.5_real64, 2.25_real64], &
         1.4166666666666667_real64, 0.8793934148226055_real64, 1.5_real64, &
         0.5_real64, 2.25_real64)

    results(2)%command_text = 'cmd,b "quoted"'
    call set_metrics(results(2), [2.0_real64], &
         2.0_real64, 0.0_real64, 2.0_real64, 2.0_real64, 2.0_real64)
    allocate(results(2)%parameters(2))
    results(2)%parameters(1)%name = 'z'
    results(2)%parameters(1)%value = 'a"b' // achar(10) // 'c'
    results(2)%parameters(2)%name = 'a'
    results(2)%parameters(2)%value = '1,2'
    results(2)%display_text = 'cmd,b "quoted" (z = a"b, a = 1,2)'

    results(3)%command_text = 'many'
    allocate(results(3)%metrics(metric_wall_clock)%samples(1000))
    do i = 1, 1000
       results(3)%metrics(metric_wall_clock)%samples(i) = real(i, real64) * 1.0e-4_real64
    end do
    call set_metric_stats(results(3), metric_wall_clock, &
         0.05005_real64, 0.028868_real64, 0.05005_real64, 0.0001_real64, 0.1_real64)
    do i = 2, metric_count
       allocate(results(3)%metrics(i)%samples(1000))
       results(3)%metrics(i)%samples = results(3)%metrics(metric_wall_clock)%samples
       call set_metric_stats(results(3), i, &
            0.05005_real64, 0.028868_real64, 0.05005_real64, 0.0001_real64, 0.1_real64)
    end do
  end subroutine fill_long_results

  pure function count_occurrences(text, needle) result(count)
    character(len=*), intent(in) :: text, needle
    integer :: count, position, offset

    count = 0
    if (len(needle) == 0) return
    position = 1
    do while (position <= len(text) - len(needle) + 1)
       offset = index(text(position:), needle)
       if (offset == 0) exit
       count = count + 1
       position = position + offset - 1 + len(needle)
    end do
  end function count_occurrences

  function temp_export_path() result(path)
    character(len=:), allocatable :: path
    character(len=256) :: tmpdir
    integer :: length, status

    call get_environment_variable('TMPDIR', tmpdir, length=length, status=status)
    if (status == 0 .and. length > 0) then
       path = tmpdir(1:length) // '/hyperfart-test-export-15.json'
    else
       path = '/tmp/hyperfart-test-export-15.json'
    end if
  end function temp_export_path

  subroutine read_text_file(path, text, ok)
    character(len=*), intent(in) :: path
    character(len=:), allocatable, intent(out) :: text
    logical, intent(out) :: ok
    integer :: unit_number, ios
    integer(int64) :: file_size

    text = ''
    ok = .false.
    open(newunit=unit_number, file=path, status='old', action='read', &
         access='stream', form='unformatted', iostat=ios)
    if (ios /= 0) return
    inquire(unit=unit_number, size=file_size)
    if (file_size < 0_int64) then
       close(unit_number)
       return
    end if
    if (allocated(text)) deallocate(text)
    allocate(character(len=int(file_size)) :: text)
    if (file_size > 0_int64) then
       read(unit_number, iostat=ios) text
       if (ios /= 0) then
          close(unit_number)
          text = ''
          return
       end if
    end if
    close(unit_number, iostat=ios)
    if (ios /= 0) then
       text = ''
       return
    end if
    ok = .true.
  end subroutine read_text_file

  subroutine remove_file(path)
    character(len=*), intent(in) :: path
    integer :: unit_number, ios

    open(newunit=unit_number, file=path, status='old', iostat=ios)
    if (ios == 0) close(unit_number, status='delete', iostat=ios)
  end subroutine remove_file

  subroutine check_false_contains(text, needle, label)
    character(len=*), intent(in) :: text, needle, label
    if (index(text, needle) == 0) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,A,A)') 'FAIL: ', label, ' found [', needle, ']'
       failures = failures + 1
    end if
  end subroutine check_false_contains

  subroutine check_eq(actual, expected, label)
    character(len=*), intent(in) :: actual, expected, label
    if (actual == expected) then
       call pass(label)
    else
       write(error_unit, '(A,A)') 'FAIL: ', label
       write(error_unit, '(A,A,A)') '  actual  = [', actual, ']'
       write(error_unit, '(A,A,A)') '  expected= [', expected, ']'
       failures = failures + 1
    end if
  end subroutine check_eq

  subroutine check_contains(text, needle, label)
    character(len=*), intent(in) :: text, needle, label
    if (index(text, needle) > 0) then
       call pass(label)
    else
       write(error_unit, '(A,A,A,A)') 'FAIL: ', label, ' missing [', needle // ']'
       failures = failures + 1
    end if
  end subroutine check_contains

  subroutine check_true(condition, label)
    logical, intent(in) :: condition
    character(len=*), intent(in) :: label
    if (condition) then
       call pass(label)
    else
       call fail(label)
    end if
  end subroutine check_true

  subroutine check_int(actual, expected, label)
    integer, intent(in) :: actual, expected
    character(len=*), intent(in) :: label
    if (actual == expected) then
       call pass(label)
    else
       write(error_unit, '(A,A,A,I0,A,I0)') 'FAIL: ', label, &
             ' actual=', actual, ' expected=', expected
       failures = failures + 1
    end if
  end subroutine check_int

  subroutine pass(label)
    character(len=*), intent(in) :: label
    write(output_unit, '(A)') 'ok: ' // label
  end subroutine pass

  subroutine fail(label)
    character(len=*), intent(in) :: label
    write(error_unit, '(A,A)') 'FAIL: ', label
    failures = failures + 1
  end subroutine fail

end program test_export
