program test_plot
  use, intrinsic :: iso_fortran_env, only: real64, int64, output_unit, error_unit
  use, intrinsic :: ieee_arithmetic, only: ieee_value, ieee_quiet_nan, &
                                          ieee_positive_inf
  use display_width_mod, only: unicode_display_width
  use plot_json_mod, only: plot_document_t, parse_export_json, &
                           read_text_file, result_display_name, json_max_depth
  use plot_stats_mod, only: summary_stats_t, welch_result_t, compute_summary, &
                            welch_t_test, student_t_two_sided_p, &
                            regularized_incomplete_beta, cohens_d_effect, &
                            is_time_metric, convert_time_value, &
                            moving_average_width_min, moving_average_width_max, &
                            default_moving_average_width, compute_moving_average, &
                            percentiles_t, compute_percentiles, &
                            whisker_t, compute_whisker, stable_median_order, &
                            histogram_lower_bound_valid, &
                            histogram_upper_bound_valid, &
                            histogram_range_valid, &
                            comparison_data_t, comparison_label_t, &
                            comparison_bar_width, comparison_svg_y, &
                            split_label_list, label_item_t, label_list_ok, &
                            label_list_empty, label_list_empty_element, &
                            label_list_duplicate, &
                            parametrized_data_t, &
                            parametrized_terminal_column, &
                            parametrized_svg_x, parametrized_svg_y, &
                            parametrized_file_label, file_basename, &
                            reference_metric_count, reference_metric_info, &
                            reference_metric_axis_label, &
                            reference_metric_scale, &
                            reference_metric_scale_values
  use plot_render_mod, only: histogram_t, command_histogram_t, &
                             compute_histogram, render_terminal_histogram, &
                             render_svg_histogram, histogram_log_bar, &
                             xml_escape, progression_t, &
                             command_progression_t, &
                             render_terminal_progression, &
                             render_svg_progression, command_whisker_t, &
                             render_terminal_whisker, render_svg_whisker, &
                             render_terminal_comparison, &
                             render_svg_comparison, &
                             render_terminal_parametrized, &
                             render_svg_parametrized, &
                             render_html_document, &
                             parametrized_plot_width, &
                             parametrized_cap_half_width, &
                             json_escape, json_string, json_number, &
                             json_integer, json_optional_number, &
                             json_command_record, json_file_record, &
                             json_comparison_member, &
                             json_parametrized_member, &
                             json_summary_document, &
                             summary_table_row_t, render_summary_table, &
                             render_command_summary_table, &
                             format_human_number, summary_unit_suffix, &
                             format_summary_real_cell
  implicit none

  integer :: failures

  failures = 0

  call test_json_hyperfine()
  call test_json_hyperfart()
  call test_result_display_name()
  call test_json_rejections()
  call test_json_adversarial()
  call test_statistics()
  call test_welch()
  call test_welch_properties()
  call test_beta_properties()
  call test_summary_properties()
  call test_render()
  call test_histogram_lower_bound()
  call test_histogram_upper_bound()
  call test_html_render()
  call test_moving_average()
  call test_progression_render()
  call test_whisker_stats()
  call test_percentiles()
  call test_median_order()
  call test_time_unit_helpers()
  call test_whisker_render()
  call test_whisker_svg_layout()
  call test_labels_render()
  call test_label_list_parser()
  call test_comparison_render()
  call test_comparison_file_labels_render()
  call test_title_render()
  call test_histogram_log_count()
  call test_parametrized_json()
  call test_parametrized_render()
  call test_parametrized_file_titles()
  call test_parametrized_log_x()
  call test_parametrized_log_y()
  call test_reference_metric_table()
  call test_summary_json_helpers()
  call test_summary_tables()
  call test_svg_labels_and_axes()

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, &
          ' plot assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') &
       'passed: plot json, statistics, welch, and render tests'

contains

  subroutine test_json_hyperfine()
    type(plot_document_t) :: doc
    character(len=:), allocatable :: text, errmsg
    logical :: ok

    text = hyperfine_fixture()
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'hyperfine fixture parses')
    if (.not. ok) then
       write(error_unit, '(A,A)') 'hyperfine diagnostic: ', errmsg
       return
    end if
    call check_int(doc%schema_version, 2, 'hyperfine schema version 2')
    call check_text(doc%version_key, 'hyperfine_version', &
                    'hyperfine metadata version key')
    call check_text(doc%version_value, '2.0.0', 'hyperfine metadata version value')
    call check_text(doc%primary_metric, 'time_wall_clock', &
                    'hyperfine primary metric')
    call check_text(doc%metric, 'time_wall_clock', &
                    'hyperfine default selected metric')
    call check_int(size(doc%results), 2, 'hyperfine result count')
    call check_text(doc%results(1)%command, 'a "quoted" \ command', &
                    'hyperfine escaped command')
    call check_true(doc%results(1)%has_name, 'hyperfine name presence recorded')
    call check_text(doc%results(1)%name, 'escaped', 'hyperfine parsed name')
    call check_text(result_display_name(doc%results(1)), 'escaped', &
                    'hyperfine display name uses name')
    call check_true(.not. doc%results(2)%has_name, &
                    'hyperfine absent name not recorded')
    call check_text(result_display_name(doc%results(2)), &
                    doc%results(2)%command, &
                    'hyperfine display name falls back to command')
    call check_close(doc%results(1)%values(1), 1.5e-3_real64, 1.0e-15_real64, &
                     'hyperfine exponent lowercase value')
    call check_close(doc%results(1)%values(2), 2.5e-3_real64, 1.0e-15_real64, &
                     'hyperfine exponent uppercase value')
    call check_text(doc%results(2)%command, &
         'line1' // achar(10) // 'line2' // achar(9) // '\' // '/' // &
         'caf' // char(195) // char(169), &
         'hyperfine escape sequence command')
    call check_close(doc%results(2)%values(1), -100.0_real64, 1.0e-12_real64, &
                     'hyperfine negative exponent value')
    call check_close(doc%results(2)%values(2), 0.0_real64, 1.0e-12_real64, &
                     'hyperfine zero value')
  end subroutine test_json_hyperfine

  subroutine test_json_hyperfart()
    type(plot_document_t) :: doc, time_doc
    character(len=:), allocatable :: text, errmsg
    logical :: ok

    text = hyperfart_fixture()
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'hyperfart fixture parses')
    if (.not. ok) then
       write(error_unit, '(A,A)') 'hyperfart diagnostic: ', errmsg
       return
    end if
    call check_text(doc%version_key, 'hyperfart_version', &
                    'hyperfart metadata version key')
    call check_text(doc%version_value, '0.1.0', 'hyperfart metadata version value')
    call check_text(doc%primary_metric, 'memory_peak_resident', &
                    'hyperfart primary metric')
    call check_text(doc%metric, 'memory_peak_resident', &
                    'hyperfart default selected metric')
    call check_int(size(doc%results), 2, 'hyperfart result count')
    call check_text(doc%results(1)%command, &
         'emoji ' // char(240) // char(159) // char(152) // char(128) // ' A', &
         'hyperfart surrogate pair and unicode escape command')
    call check_close(doc%results(1)%values(1), 1024.0_real64, 1.0e-12_real64, &
                     'hyperfart default metric first value')
    call check_close(doc%results(1)%values(2), 4096.0_real64, 1.0e-12_real64, &
                     'hyperfart default metric second value')
    call check_close(doc%results(2)%values(1), 2048.0_real64, 1.0e-12_real64, &
                     'hyperfart default metric third value')
    call check_close(doc%results(2)%values(2), 3072.0_real64, 1.0e-12_real64, &
                     'hyperfart default metric fourth value')

    call parse_export_json(text, 'time_wall_clock', time_doc, ok, errmsg)
    call check_true(ok, 'hyperfart explicit metric parses')
    if (ok) then
       call check_text(time_doc%metric, 'time_wall_clock', &
                       'hyperfart explicit selected metric')
       call check_close(time_doc%results(1)%values(1), 0.1_real64, 1.0e-12_real64, &
                        'hyperfart explicit metric value 1')
       call check_close(time_doc%results(1)%values(2), 0.3_real64, 1.0e-12_real64, &
                        'hyperfart explicit metric value 2')
    end if
  end subroutine test_json_hyperfart

  subroutine test_result_display_name()
    type(plot_document_t) :: doc
    character(len=:), allocatable :: text, errmsg
    logical :: ok

    text = '{"schema_version": 2, ' // &
         '"metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", ' // &
         '"results": [' // &
         '{"command": "raw-one", "name": "  named display  ", ' // &
         '"measurements": [{"time_wall_clock": {"value": 1.0}}]}, ' // &
         '{"command": "raw-two", ' // &
         '"measurements": [{"time_wall_clock": {"value": 2.0}}]}, ' // &
         '{"command": "raw-three", "name": "", ' // &
         '"measurements": [{"time_wall_clock": {"value": 3.0}}]}' // &
         ']}'
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'display name fixture parses')
    if (.not. ok) then
       write(error_unit, '(A,A)') 'display name diagnostic: ', errmsg
       return
    end if
    call check_true(doc%results(1)%has_name, 'named result has name flag')
    call check_text(doc%results(1)%command, 'raw-one', &
                    'named result keeps raw command')
    call check_text(result_display_name(doc%results(1)), &
                    '  named display  ', &
                    'display name returns name without trimming')
    call check_true(.not. doc%results(2)%has_name, &
                    'unnamed result has no name flag')
    call check_text(result_display_name(doc%results(2)), 'raw-two', &
                    'display name falls back to command')
    call check_true(doc%results(3)%has_name, 'empty name result has name flag')
    call check_text(result_display_name(doc%results(3)), '', &
                    'empty name is used as display name')
  end subroutine test_result_display_name

  subroutine test_json_rejections()
    character(len=:), allocatable :: text, errmsg
    type(plot_document_t) :: doc
    logical :: ok
    character(len=:), allocatable :: nest

    call expect_failure('', '', 'unexpected end', 'empty document')
    call expect_failure('{', '', 'unexpected end', 'truncated object')
    call expect_failure('[]', '', 'top-level JSON value must be an object', &
                        'array root')
    call expect_failure('{"schema_version": 2,}', '', &
                        'expected string member name', 'object trailing comma')
    call expect_failure('{"schema_version": [2,]}', '', 'trailing comma', &
                        'array trailing comma')
    call expect_failure('{"a": "unterminated}', '', 'unterminated string', &
                        'unterminated string')
    call expect_failure('{"a": "bad \q"}', '', 'invalid escape', &
                        'invalid escape sequence')
    call expect_failure('{"a": 01}', '', 'leading zero', 'leading zero number')
    call expect_failure('{"a": 1.}', '', 'invalid number fraction', &
                        'empty fraction')
    call expect_failure('{"a": +1}', '', 'unexpected character', &
                        'leading plus sign')
    call expect_failure('{"a": 1e999}', '', 'number', 'overflowing number')
    call expect_failure('{"a": truex}', '', "expected ',' or '}'", &
                        'literal trailing character')
    call expect_failure('{"a": 1} trailing', '', 'trailing data', &
                        'trailing data')
    call expect_failure('{"a": "\uD800"}', '', 'surrogate', &
                        'unpaired high surrogate')
    call expect_failure('{"a": "\uDC00"}', '', 'surrogate', &
                        'unpaired low surrogate')

    call expect_failure(minimal_export('1'), '', 'unsupported schema_version', &
                        'schema version 1')
    call expect_failure(minimal_export('3'), '', 'unsupported schema_version', &
                        'schema version 3')
    call expect_failure(minimal_export('"2"'), '', &
                        "field 'schema_version' must be a number", &
                        'non-numeric schema version')
    call expect_failure( &
         '{"metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": []}', '', &
         "missing required field 'schema_version'", 'missing schema version')
    call expect_failure( &
         '{"schema_version": 2, "primary_metric": "time_wall_clock", ' // &
         '"results": []}', '', "missing required field 'metadata'", &
         'missing metadata')
    call expect_failure( &
         '{"schema_version": 2, "metadata": [], "primary_metric": "time_wall_clock", ' // &
         '"results": []}', '', "field 'metadata' must be an object", &
         'non-object metadata')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {}, "primary_metric": "time_wall_clock", ' // &
         '"results": []}', '', 'missing required metadata field', &
         'missing metadata version')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": 2}, ' // &
         '"primary_metric": "time_wall_clock", "results": []}', '', &
         'must be a string', 'non-string metadata version')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": ""}, ' // &
         '"primary_metric": "time_wall_clock", "results": []}', '', &
         'must not be empty', 'empty metadata version')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"results": []}', '', "missing required field 'primary_metric'", &
         'missing primary metric')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": 7, "results": []}', '', &
         "field 'primary_metric' must be a string", 'non-string primary metric')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock"}', '', &
         "missing required field 'results'", 'missing results')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": {}}', '', &
         "field 'results' must be an array", 'non-array results')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": []}', '', &
         'must contain at least one result', 'empty results')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [1]}', '', &
         'result 1 must be an object', 'non-object result')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"measurements": []}]}', &
         '', "missing required field 'command'", 'missing command')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"command": 1, ' // &
         '"measurements": []}]}', '', "field 'command' must be a string", &
         'non-string command')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"command": "a", ' // &
         '"name": 7, "measurements": [{"time_wall_clock": {"value": 1.0}}]}]}', &
         '', "field 'name' must be a string", 'non-string name number')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"command": "a", ' // &
         '"name": null, "measurements": [{"time_wall_clock": {"value": 1.0}}]}]}', &
         '', "field 'name' must be a string", 'non-string name null')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"command": "a"}]}', &
         '', "missing required field 'measurements'", 'missing measurements')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"command": "a", ' // &
         '"measurements": {}}]}', '', &
         "field 'measurements' must be an array", 'non-array measurements')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"command": "a", ' // &
         '"measurements": []}]}', '', 'has no measurements', &
         'empty measurements')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"command": "a", ' // &
         '"measurements": [1]}]}', '', 'measurement 1 must be an object', &
         'non-object measurement')
    call expect_failure(minimal_export('2'), 'missing_metric', &
                        "missing metric 'missing_metric'", 'missing metric')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"command": "a", ' // &
         '"measurements": [{"time_wall_clock": 1.0}]}]}', '', &
         'must be an object', 'non-object metric')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"command": "a", ' // &
         '"measurements": [{"time_wall_clock": {"unit": "second"}}]}]}', '', &
         "missing field 'value'", 'metric missing value')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"command": "a", ' // &
         '"measurements": [{"time_wall_clock": {"value": "fast"}}]}]}', '', &
         'non-numeric value', 'non-numeric metric string value')
    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": [{"command": "a", ' // &
         '"measurements": [{"time_wall_clock": {"value": null}}]}]}', '', &
         'non-numeric value', 'non-numeric metric null value')

    nest = repeat('[', 70) // repeat(']', 70)
    text = minimal_export_with_extra(nest)
    call expect_failure(text, '', 'maximum nesting depth exceeded', &
                        'excessive nesting depth')
    nest = repeat('[', 60) // repeat(']', 60)
    text = minimal_export_with_extra(nest)
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'nesting depth 61 containers accepted')
    call check_true(json_max_depth == 64, 'documented nesting bound is 64')

    text = minimal_export_with_extra('true')
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'boolean unknown field accepted')
    call check_true(.not. read_missing_file(), 'missing file read fails')
  end subroutine test_json_rejections

  subroutine test_json_adversarial()
    type(plot_document_t) :: doc
    character(len=:), allocatable :: text, errmsg, token, expected
    character(len=64) :: label
    integer :: code
    logical :: ok

    text = minimal_export_with_extra(repeat('[', 63) // '1' // repeat(']', 63))
    call expect_success(text, 'depth 64 arrays')
    text = minimal_export_with_extra(repeat('[', 64) // '1' // repeat(']', 64))
    call expect_failure(text, '', 'maximum nesting depth exceeded', &
                        'depth 65 arrays')
    text = minimal_export_with_extra(repeat('{"a":', 63) // '1' // &
                                     repeat('}', 63))
    call expect_success(text, 'depth 64 objects')
    text = minimal_export_with_extra(repeat('{"a":', 64) // '1' // &
                                     repeat('}', 64))
    call expect_failure(text, '', 'maximum nesting depth exceeded', &
                        'depth 65 objects')
    text = minimal_export_with_extra(mixed_nested(63))
    call expect_success(text, 'depth 64 mixed containers')
    text = minimal_export_with_extra(mixed_nested(64))
    call expect_failure(text, '', 'maximum nesting depth exceeded', &
                        'depth 65 mixed containers')

    do code = 0, 31
       write(label, '(A,I0)') 'unescaped control byte ', code
       text = minimal_export_with_extra('"' // char(code) // '"')
       call expect_failure(text, '', 'unescaped control character in string', &
                           trim(label))
    end do
    text = export_with_command('"DEL' // char(127) // '"')
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'DEL byte accepted')
    if (ok) call check_text(doc%results(1)%command, 'DEL' // char(127), &
                            'DEL byte preserved')

    call expect_failure('{"a" 1}', '', &
                        "expected ':' after object member name", &
                        'missing colon')
    call expect_failure('{"a": 1 "b": 2}', '', &
                        "expected ',' or '}' in object", &
                        'missing comma in object')
    call expect_failure('{"a": [1 2]}', '', &
                        "expected ',' or ']' in array", &
                        'missing comma in array')
    call expect_failure('{"a": 1', '', 'unexpected end of input in object', &
                        'EOF inside object')
    call expect_failure('{"a": [1', '', 'unexpected end of input in array', &
                        'EOF inside array')
    call expect_failure('{"a": "x\', '', 'unterminated escape sequence', &
                        'unterminated escape sequence')
    call expect_failure('{"a": "\u12', '', &
                        'incomplete unicode escape in string', &
                        'incomplete unicode escape')
    call expect_failure('{"a": "\u12g4"}', '', &
                        'invalid unicode escape in string', &
                        'invalid unicode escape hex')
    call expect_failure('{"a": "\uD800x"}', '', &
                        'unpaired high surrogate in string', &
                        'high surrogate followed by non-low')
    call expect_failure('{"a": "\uD800\uZZZZ"}', '', &
                        'invalid unicode escape in string', &
                        'high surrogate followed by invalid low escape')
    call expect_failure('{"a": "\uD800\u0041"}', '', &
                        'invalid low surrogate in string', &
                        'high surrogate followed by non-surrogate low')
    call expect_failure('{"a": "\uD800', '', &
                        'incomplete surrogate pair in string', &
                        'high surrogate at EOF')
    call expect_failure('{"a": tru}', '', 'invalid literal', &
                        'truncated true literal')
    call expect_failure('{"a": fals}', '', 'invalid literal', &
                        'truncated false literal')
    call expect_failure('{"a": nul}', '', 'invalid literal', &
                        'truncated null literal')

    call expect_failure('', '', 'unexpected end of input', &
                        'empty document adversarial')
    call expect_failure(' ' // achar(9) // achar(10) // achar(13), '', &
                        'unexpected end of input', 'whitespace-only document')
    call expect_failure('1', '', 'top-level JSON value must be an object', &
                        'top-level numeric primitive')
    call expect_failure('true', '', 'top-level JSON value must be an object', &
                        'top-level boolean primitive')
    call expect_failure('"x"', '', 'top-level JSON value must be an object', &
                        'top-level string primitive')
    call expect_failure(char(239) // char(187) // char(191) // &
                        minimal_export('2'), '', 'unexpected character', &
                        'UTF-8 BOM')
    text = minimal_export('2') // minimal_export('2')
    call expect_failure(text, '', 'trailing data after JSON value', &
                        'trailing second JSON value')

    token = '"\"\\\/\b\f\n\r\t\u0000\u001F\u00e9\u00E9' // &
         '\uD83D\uDE00' // char(195) // char(169) // char(233) // &
         char(255) // '"'
    text = export_with_command(token)
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'all escapes command string parses')
    if (ok) then
       expected = '"' // '\' // '/' // achar(8) // achar(12) // &
            achar(10) // achar(13) // achar(9) // achar(0) // achar(31) // &
            char(195) // char(169) // char(195) // char(169) // &
            char(240) // char(159) // char(152) // char(128) // &
            char(195) // char(169) // char(233) // char(255)
       call check_text(doc%results(1)%command, expected, &
                       'all escapes command exact decoded value')
       call check_int(len(doc%results(1)%command), len(expected), &
                      'all escapes command decoded length')
    end if

    call expect_failure(minimal_export_with_extra('-'), '', &
                        'invalid number', 'lone minus number')
    call expect_failure(minimal_export_with_extra('1e'), '', &
                        'invalid number exponent', 'exponent missing digits')
    call expect_failure(minimal_export_with_extra('1e+'), '', &
                        'invalid number exponent', 'exponent sign only')
    call expect_failure(minimal_export_with_extra('.5'), '', &
                        'unexpected character', 'leading-dot number')
    call expect_failure(minimal_export_with_extra('1.'), '', &
                        'invalid number fraction', 'trailing-dot number')
    call expect_failure(minimal_export_with_extra('1.e2'), '', &
                        'invalid number fraction', &
                        'empty fraction before exponent')
    call expect_failure(minimal_export_with_extra('-1e999'), '', &
                        'non-finite number', 'negative overflowing number')
    call expect_failure(minimal_export_with_extra('NaN'), '', &
                        'unexpected character', 'bare NaN token')
    call expect_failure(minimal_export_with_extra('Infinity'), '', &
                        'unexpected character', 'bare Infinity token')
    call expect_failure(export_with_metric_value('1.7976931348623159e308'), &
                        '', 'non-finite number', &
                        'number above maximum finite')

    text = export_with_metric_value('1e-999')
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'underflow number')
    if (ok) call check_close(doc%results(1)%values(1), 0.0_real64, &
                             0.0_real64, 'underflow number decodes to zero')
    text = export_with_metric_value('-0')
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'negative zero integer')
    if (ok) call check_close(doc%results(1)%values(1), 0.0_real64, &
                             0.0_real64, 'negative zero integer value')
    text = export_with_metric_value('-0.0')
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'negative zero decimal')
    if (ok) call check_close(doc%results(1)%values(1), 0.0_real64, &
                             0.0_real64, 'negative zero decimal value')
    text = export_with_metric_value('1.7976931348623157e308')
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'maximum finite number')
    if (ok) call check_rel(doc%results(1)%values(1), huge(1.0_real64), &
                           1.0e-15_real64, 'maximum finite number value')

    call expect_success(minimal_export('2.0'), 'schema version 2.0')
    call expect_success(minimal_export('2e0'), 'schema version 2e0')
    call expect_failure(minimal_export('2.000000000000001'), '', &
                        'unsupported schema_version', &
                        'schema version 2.000000000000001')
    call expect_failure(minimal_export('0'), '', 'unsupported schema_version', &
                        'schema version 0')
    call expect_failure(minimal_export('-2'), '', 'unsupported schema_version', &
                        'schema version -2')
    call expect_failure(minimal_export('true'), '', &
                        "field 'schema_version' must be a number", &
                        'schema version boolean')
    call expect_failure(minimal_export('null'), '', &
                        "field 'schema_version' must be a number", &
                        'schema version null')

    call expect_failure( &
         '{"schema_version": 2, "metadata": {"hyperfart_version": null}, ' // &
         '"primary_metric": "time_wall_clock", "results": []}', '', &
         "metadata field 'hyperfart_version' must be a string", &
         'null hyperfart_version')
    call expect_failure( &
         '{"schema_version": 2, ' // &
         '"metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": null, "results": []}', '', &
         "field 'primary_metric' must be a string", &
         'null primary_metric')
    call expect_failure(export_with_command('null'), '', &
                        "result 1 field 'command' must be a string", &
                        'null command')
    call expect_failure( &
         '{"schema_version": 2, ' // &
         '"metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", "results": null}', '', &
         "field 'results' must be an array", 'null results')
    call expect_failure( &
         '{"schema_version": 2, ' // &
         '"metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", ' // &
         '"results": [{"command": "a", "measurements": null}]}', '', &
         "result 1 field 'measurements' must be an array", &
         'null measurements')

    call expect_success(minimal_export_with_extra('[]'), &
                        'unknown empty array')
    call expect_success(minimal_export_with_extra('{}'), &
                        'unknown empty object')
    call expect_success(minimal_export_with_extra('null'), 'unknown null')
  end subroutine test_json_adversarial

  logical function read_missing_file()
    character(len=:), allocatable :: text, errmsg
    logical :: ok

    call read_text_file('/nonexistent/hyperfart-plot-test-missing.json', &
                        text, ok, errmsg)
    read_missing_file = ok
  end function read_missing_file

  subroutine expect_failure(text, metric, expected, label, require_parameters)
    character(len=*), intent(in) :: text, metric, expected, label
    logical, intent(in), optional :: require_parameters
    type(plot_document_t) :: doc
    character(len=:), allocatable :: errmsg
    logical :: ok

    if (present(require_parameters)) then
       if (require_parameters) then
          call parse_export_json(text, metric, doc, ok, errmsg, .true.)
       else
          call parse_export_json(text, metric, doc, ok, errmsg)
       end if
    else
       call parse_export_json(text, metric, doc, ok, errmsg)
    end if
    call check_true(.not. ok, label // ' rejected')
    call check_true(len(errmsg) > 0, label // ' has diagnostic')
    if (len(expected) > 0 .and. len(errmsg) > 0) then
       call check_true(index(errmsg, expected) > 0, &
                       label // ' diagnostic mentions ' // expected)
    end if
  end subroutine expect_failure

  subroutine expect_success(text, label)
    character(len=*), intent(in) :: text, label
    type(plot_document_t) :: doc
    character(len=:), allocatable :: errmsg
    logical :: ok

    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, label // ' accepted')
    if (.not. ok) then
       write(error_unit, '(A,A)') 'adversarial diagnostic: ', errmsg
    end if
  end subroutine expect_success

  subroutine test_statistics()
    type(summary_stats_t) :: stats
    real(real64), allocatable :: values(:)
    real(real64) :: expected_half, d_value
    logical :: valid

    allocate(values(3))
    values = [0.09_real64, 0.10_real64, 0.14_real64]
    call compute_summary(values, stats)
    call check_int(stats%count, 3, 'summary count 3')
    call check_close(stats%mean, 0.11_real64, 1.0e-12_real64, 'summary mean')
    call check_close(stats%median, 0.10_real64, 1.0e-12_real64, 'summary median')
    call check_close(stats%stddev, 0.026457513110645905_real64, 1.0e-12_real64, &
                     'summary sample stddev')
    call check_close(stats%minimum, 0.09_real64, 1.0e-12_real64, 'summary min')
    call check_close(stats%maximum, 0.14_real64, 1.0e-12_real64, 'summary max')
    call check_true(stats%ci_valid, 'summary CI valid')
    expected_half = 4.3027_real64 * 0.026457513110645905_real64 / sqrt(3.0_real64)
    call check_close(stats%ci_lower, 0.11_real64 - expected_half, 1.0e-9_real64, &
                     'summary CI lower')
    call check_close(stats%ci_upper, 0.11_real64 + expected_half, 1.0e-9_real64, &
                     'summary CI upper')
    call check_int(stats%outliers, 0, 'summary outliers zero')
    deallocate(values)

    allocate(values(4))
    values = [4.0_real64, 0.0_real64, 0.2_real64, -0.2_real64]
    call compute_summary(values, stats)
    call check_int(stats%outliers, 1, 'summary outlier fixture count 1')
    deallocate(values)

    allocate(values(1))
    values = [0.7_real64]
    call compute_summary(values, stats)
    call check_int(stats%count, 1, 'summary single count')
    call check_close(stats%stddev, 0.0_real64, 1.0e-12_real64, &
                     'summary single stddev zero')
    call check_true(.not. stats%ci_valid, 'summary single CI unavailable')
    deallocate(values)

    call cohens_d_effect([2.0_real64, 3.0_real64, 4.0_real64], &
                         [0.09_real64, 0.10_real64, 0.14_real64], d_value, valid)
    call check_true(valid, "Cohen's d fixture valid")
    call check_close(d_value, 2.89_real64 / sqrt(0.50035_real64), &
                     1.0e-9_real64, "Cohen's d fixture")
    call cohens_d_effect([1.0_real64], [2.0_real64, 3.0_real64], d_value, valid)
    call check_true(.not. valid, "Cohen's d n<2 unavailable")
    call cohens_d_effect([1.0_real64, 1.0_real64], [2.0_real64, 2.0_real64], &
                         d_value, valid)
    call check_true(.not. valid, "Cohen's d zero pooled variance unavailable")
    call check_close(regularized_incomplete_beta(0.5_real64, 1.0_real64, 1.0_real64), &
                     0.5_real64, 1.0e-14_real64, 'regularized incomplete beta 0.5')
  end subroutine test_statistics

  subroutine test_welch()
    type(welch_result_t) :: result
    real(real64) :: p, expected_p, pi
    logical :: valid
    real(real64), parameter :: t_ref(5) = [2.0_real64, 2.5_real64, 2.086_real64, &
                                           3.0_real64, 1.0_real64]
    real(real64), parameter :: df_ref(5) = [4.0_real64, 7.0_real64, 20.0_real64, &
                                            30.0_real64, 10.0_real64]
    real(real64), parameter :: p_ref(5) = [0.11611652351681558_real64, &
                                           0.04099221858575289_real64, &
                                           0.049996354457440204_real64, &
                                           0.005389964065651945_real64, &
                                           0.34089313230206_real64]
    real(real64) :: p_pos, p_neg, p_ten, p_fifty, p_huge
    logical :: valid_neg
    integer :: i

    call welch_t_test([1.0_real64, 1.0_real64], [2.0_real64, 4.0_real64], result)
    call check_true(result%valid, 'Welch df=1 fixture valid')
    call check_close(result%t, -2.0_real64, 1.0e-12_real64, 'Welch df=1 t')
    call check_close(result%df, 1.0_real64, 1.0e-12_real64, 'Welch df=1 df')
    pi = acos(-1.0_real64)
    expected_p = (2.0_real64 / pi) * atan(0.5_real64)
    call check_rel(result%p, expected_p, 1.0e-9_real64, &
                   'Welch df=1 analytic p relative')

    call welch_t_test([0.0_real64, 2.0_real64], [3.0_real64, 5.0_real64], result)
    call check_true(result%valid, 'Welch df=2 fixture valid')
    call check_close(result%t, -3.0_real64 / sqrt(2.0_real64), 1.0e-12_real64, &
                     'Welch df=2 t')
    call check_close(result%df, 2.0_real64, 1.0e-12_real64, 'Welch df=2 df')
    expected_p = 1.0_real64 - 3.0_real64 / sqrt(13.0_real64)
    call check_rel(result%p, expected_p, 1.0e-9_real64, &
                   'Welch df=2 analytic p relative')

    call welch_t_test([1.0_real64], [2.0_real64, 3.0_real64], result)
    call check_true(.not. result%valid, 'Welch n<2 sample unavailable')
    call welch_t_test([1.0_real64, 2.0_real64], [3.0_real64], result)
    call check_true(.not. result%valid, 'Welch n<2 reference unavailable')
    call welch_t_test([1.0_real64, 1.0_real64], [2.0_real64, 2.0_real64], result)
    call check_true(.not. result%valid, 'Welch zero denominator unavailable')

    do i = 1, size(t_ref)
       call student_t_two_sided_p(t_ref(i), df_ref(i), valid, p)
       call check_true(valid, 'Welch reference p valid')
       call check_abs(p, p_ref(i), 1.0e-4_real64, 'Welch reference p absolute')
    end do

    call student_t_two_sided_p(2.5_real64, 7.0_real64, valid, p_pos)
    call student_t_two_sided_p(-2.5_real64, 7.0_real64, valid_neg, p_neg)
    call check_true(valid .and. valid_neg, 'Welch symmetry p valid')
    call check_abs(p_pos, p_neg, 1.0e-14_real64, 'Welch symmetry p(t)=p(-t)')
    call student_t_two_sided_p(0.0_real64, 7.0_real64, valid, p)
    call check_true(valid, 'Welch p(0) valid')
    call check_close(p, 1.0_real64, 1.0e-14_real64, 'Welch p(0)=1')
    call student_t_two_sided_p(10.0_real64, 10.0_real64, valid, p_ten)
    call student_t_two_sided_p(50.0_real64, 10.0_real64, valid, p_fifty)
    call check_true(valid, 'Welch large t valid')
    call check_true(p_fifty < p_ten, 'Welch p decreases with large t')
    call check_true(p_fifty > 0.0_real64 .and. p_fifty < 1.0e-12_real64, &
                    'Welch t=50 p small and positive')
    call student_t_two_sided_p(-1.0e6_real64, 10.0_real64, valid, p_huge)
    call check_true(valid, 'Welch huge t valid')
    call check_true(p_huge >= 0.0_real64 .and. p_huge <= 1.0e-12_real64, &
                    'Welch huge t p in [0, 1e-12]')
    call student_t_two_sided_p(1.0_real64, 0.0_real64, valid, p)
    call check_true(.not. valid, 'Welch non-positive df unavailable')
  end subroutine test_welch

  subroutine test_welch_properties()
    integer(int64), parameter :: seed_start = 777001337_int64
    real(real64), parameter :: sample_shift = 0.5_real64
    real(real64), parameter :: translation = 3.25_real64
    real(real64), parameter :: scale = 2.5_real64
    real(real64), parameter :: relative_tolerance = 1.0e-9_real64
    real(real64), parameter :: p_absolute_tolerance = 1.0e-14_real64
    real(real64), parameter :: t_grid(8) = [0.1_real64, 0.25_real64, 0.5_real64, &
         1.0_real64, 1.5_real64, 2.0_real64, 3.0_real64, 5.0_real64]
    real(real64), parameter :: df_grid(8) = [0.5_real64, 1.0_real64, 1.5_real64, &
         2.0_real64, 3.0_real64, 5.0_real64, 10.0_real64, 30.0_real64]
    real(real64), parameter :: t_ref(5) = [1.5_real64, 0.75_real64, 4.0_real64, &
         2.5_real64, 1.25_real64]
    real(real64), parameter :: df_ref(5) = [3.0_real64, 5.0_real64, 12.0_real64, &
         25.0_real64, 50.0_real64]
    real(real64), parameter :: p_ref(5) = [0.23058386524482302_real64, &
         0.48702424805930977_real64, 0.0017616962443950193_real64, &
         0.019343127569942626_real64, 0.21711863845255486_real64]
    integer :: k, n1, n2, i, j
    integer :: violations_valid, violations_anti, violations_df_equal
    integer :: violations_p_symmetry, violations_df_bounds, violations_p_range
    integer :: violations_translate, violations_scale
    integer :: violations_grid_bounds, violations_grid_symmetry
    integer :: violations_t_monotonic, violations_df_monotonic
    integer :: violations_zero, violations_closed_df1
    integer :: violations_closed_df2, violations_closed_df4
    integer :: violations_additional_ref, violations_seeded_bounds
    integer :: violations_seeded_symmetry, violations_seeded_t
    integer :: violations_seeded_df
    integer(int64) :: seed
    real(real64), allocatable :: a(:), b(:), a_t(:), b_t(:), a_s(:), b_s(:), empty(:)
    real(real64) :: p, p_neg, p_prev, p_prev_df, p2, p3, expected, pi
    real(real64) :: t_value, df_value, u, df_tolerance
    real(real64) :: nan_value, inf_value
    logical :: valid, valid_neg, valid2, valid3
    type(welch_result_t) :: forward, reverse, translated, scaled, equal_result

    violations_valid = 0
    violations_anti = 0
    violations_df_equal = 0
    violations_p_symmetry = 0
    violations_df_bounds = 0
    violations_p_range = 0
    violations_translate = 0
    violations_scale = 0
    seed = seed_start
    do k = 1, 128
       n1 = 2 + mod(k - 1, 39)
       n2 = 2 + mod(3 * k + 5, 39)
       allocate(a(n1), b(n2))
       call fill_seeded_plot(a, seed)
       call fill_seeded_plot(b, seed)
       b = b + sample_shift
       call welch_t_test(a, b, forward)
       call welch_t_test(b, a, reverse)
       if (.not. (forward%valid .and. reverse%valid)) &
            violations_valid = violations_valid + 1
       if (abs(forward%t + reverse%t) > &
            relative_tolerance * max(1.0_real64, abs(forward%t))) &
            violations_anti = violations_anti + 1
       if (abs(forward%df - reverse%df) > &
            relative_tolerance * max(1.0_real64, abs(forward%df))) &
            violations_df_equal = violations_df_equal + 1
       if (abs(forward%p - reverse%p) > &
            relative_tolerance * max(abs(forward%p), abs(reverse%p)) + &
            p_absolute_tolerance) &
            violations_p_symmetry = violations_p_symmetry + 1
       df_tolerance = relative_tolerance * max(1.0_real64, abs(forward%df))
       if (forward%df <= 0.0_real64 .or. &
           forward%df < real(min(n1 - 1, n2 - 1), real64) - df_tolerance .or. &
           forward%df > real(n1 + n2 - 2, real64) + df_tolerance) &
            violations_df_bounds = violations_df_bounds + 1
       if (forward%p < 0.0_real64 .or. forward%p > 1.0_real64) &
            violations_p_range = violations_p_range + 1

       allocate(a_t(n1), b_t(n2), a_s(n1), b_s(n2))
       a_t = a + translation
       b_t = b + translation
       call welch_t_test(a_t, b_t, translated)
       if (.not. translated%valid) violations_valid = violations_valid + 1
       if (abs(translated%t - forward%t) > &
            relative_tolerance * max(1.0_real64, abs(forward%t))) &
            violations_translate = violations_translate + 1
       if (abs(translated%df - forward%df) > &
            relative_tolerance * max(1.0_real64, abs(forward%df))) &
            violations_translate = violations_translate + 1
       if (abs(translated%p - forward%p) > &
            relative_tolerance * max(abs(forward%p), abs(translated%p)) + &
            p_absolute_tolerance) &
            violations_translate = violations_translate + 1
       a_s = a * scale
       b_s = b * scale
       call welch_t_test(a_s, b_s, scaled)
       if (.not. scaled%valid) violations_valid = violations_valid + 1
       if (abs(scaled%t - forward%t) > &
            relative_tolerance * max(1.0_real64, abs(forward%t))) &
            violations_scale = violations_scale + 1
       if (abs(scaled%df - forward%df) > &
            relative_tolerance * max(1.0_real64, abs(forward%df))) &
            violations_scale = violations_scale + 1
       if (abs(scaled%p - forward%p) > &
            relative_tolerance * max(abs(forward%p), abs(scaled%p)) + &
            p_absolute_tolerance) &
            violations_scale = violations_scale + 1
       deallocate(a, b, a_t, b_t, a_s, b_s)
    end do
    call check_true(violations_valid == 0, &
         'Welch property: 128 seeded pairs valid')
    call check_true(violations_anti == 0, &
         'Welch property: t(A,B) == -t(B,A) for 128 seeded pairs')
    call check_true(violations_df_equal == 0, &
         'Welch property: df symmetric for 128 seeded pairs')
    call check_true(violations_p_symmetry == 0, &
         'Welch property: p symmetric for 128 seeded pairs')
    call check_true(violations_df_bounds == 0, &
         'Welch property: df bounds hold for 128 seeded pairs')
    call check_true(violations_p_range == 0, &
         'Welch property: p in [0,1] for 128 seeded pairs')
    call check_true(violations_translate == 0, &
         'Welch property: t, df, p invariant under common translation')
    call check_true(violations_scale == 0, &
         'Welch property: t, df, p invariant under common positive scale')

    call welch_t_test([0.0_real64, 2.0_real64], [0.5_real64, 1.5_real64], &
         equal_result)
    call check_true(equal_result%valid, 'Welch property: equal-mean fixture 1 valid')
    call check_close(equal_result%t, 0.0_real64, 1.0e-15_real64, &
         'Welch property: equal-mean fixture 1 t zero')
    call check_close(equal_result%p, 1.0_real64, 1.0e-14_real64, &
         'Welch property: equal-mean fixture 1 p one')
    call welch_t_test([1.0_real64, 3.0_real64, 5.0_real64], &
         [2.0_real64, 3.0_real64, 4.0_real64], equal_result)
    call check_true(equal_result%valid, 'Welch property: equal-mean fixture 2 valid')
    call check_close(equal_result%t, 0.0_real64, 1.0e-15_real64, &
         'Welch property: equal-mean fixture 2 t zero')
    call check_close(equal_result%p, 1.0_real64, 1.0e-14_real64, &
         'Welch property: equal-mean fixture 2 p one')
    allocate(a(9))
    seed = seed_start + 17_int64
    call fill_seeded_plot(a, seed)
    call welch_t_test(a, a, equal_result)
    call check_true(equal_result%valid, 'Welch property: seeded identical pair valid')
    call check_close(equal_result%t, 0.0_real64, 1.0e-15_real64, &
         'Welch property: seeded identical pair t zero')
    call check_close(equal_result%p, 1.0_real64, 1.0e-14_real64, &
         'Welch property: seeded identical pair p one')
    deallocate(a)

    nan_value = ieee_value(0.0_real64, ieee_quiet_nan)
    inf_value = ieee_value(0.0_real64, ieee_positive_inf)
    allocate(empty(0))
    call welch_t_test(empty, [1.0_real64, 2.0_real64], forward)
    call check_true(.not. forward%valid, 'Welch property: empty sample invalid')
    call check_close(forward%t, 0.0_real64, 1.0e-12_real64, &
         'Welch property: empty sample t zero')
    call check_close(forward%df, 0.0_real64, 1.0e-12_real64, &
         'Welch property: empty sample df zero')
    call check_close(forward%p, 0.0_real64, 1.0e-12_real64, &
         'Welch property: empty sample p zero')
    call welch_t_test([1.0_real64, 2.0_real64], empty, forward)
    call check_true(.not. forward%valid, 'Welch property: empty reference invalid')
    call check_close(forward%t, 0.0_real64, 1.0e-12_real64, &
         'Welch property: empty reference t zero')
    call check_close(forward%df, 0.0_real64, 1.0e-12_real64, &
         'Welch property: empty reference df zero')
    call check_close(forward%p, 0.0_real64, 1.0e-12_real64, &
         'Welch property: empty reference p zero')
    call welch_t_test([1.0_real64, 1.0_real64, 1.0_real64], &
         [2.0_real64, 2.0_real64, 2.0_real64], forward)
    call check_true(.not. forward%valid, 'Welch property: constant samples invalid')
    call welch_t_test([nan_value, 1.0_real64], [1.0_real64, 2.0_real64], &
         forward)
    call check_true(.not. forward%valid, 'Welch property: NaN sample invalid')
    call check_close(forward%t, 0.0_real64, 1.0e-12_real64, &
         'Welch property: NaN sample t zero')
    call check_close(forward%df, 0.0_real64, 1.0e-12_real64, &
         'Welch property: NaN sample df zero')
    call check_close(forward%p, 0.0_real64, 1.0e-12_real64, &
         'Welch property: NaN sample p zero')
    call welch_t_test([1.0_real64, 2.0_real64], [inf_value, 1.0_real64], &
         forward)
    call check_true(.not. forward%valid, &
         'Welch property: infinite reference invalid')
    call check_close(forward%p, 0.0_real64, 1.0e-12_real64, &
         'Welch property: infinite reference p zero')
    deallocate(empty)

    violations_grid_bounds = 0
    violations_grid_symmetry = 0
    violations_t_monotonic = 0
    violations_df_monotonic = 0
    violations_zero = 0
    do j = 1, size(df_grid)
       call student_t_two_sided_p(0.0_real64, df_grid(j), valid, p)
       if (.not. valid .or. abs(p - 1.0_real64) > 1.0e-14_real64) &
            violations_zero = violations_zero + 1
       do i = 1, size(t_grid)
          call student_t_two_sided_p(t_grid(i), df_grid(j), valid, p)
          call student_t_two_sided_p(-t_grid(i), df_grid(j), valid_neg, p_neg)
          if (.not. (valid .and. valid_neg)) &
               violations_grid_bounds = violations_grid_bounds + 1
          if (p < 0.0_real64 .or. p > 1.0_real64) &
               violations_grid_bounds = violations_grid_bounds + 1
          if (abs(p - p_neg) > 1.0e-14_real64) &
               violations_grid_symmetry = violations_grid_symmetry + 1
          if (i > 1) then
             if (.not. (p < p_prev)) &
                  violations_t_monotonic = violations_t_monotonic + 1
          end if
          p_prev = p
       end do
    end do
    do i = 1, size(t_grid)
       do j = 1, size(df_grid)
          call student_t_two_sided_p(t_grid(i), df_grid(j), valid, p)
          if (.not. valid) violations_grid_bounds = violations_grid_bounds + 1
          if (j > 1) then
             if (p > p_prev_df + 1.0e-12_real64) &
                  violations_df_monotonic = violations_df_monotonic + 1
          end if
          p_prev_df = p
       end do
    end do

    violations_closed_df1 = 0
    violations_closed_df2 = 0
    violations_closed_df4 = 0
    pi = acos(-1.0_real64)
    do i = 1, size(t_grid)
       call student_t_two_sided_p(t_grid(i), 1.0_real64, valid, p)
       expected = 1.0_real64 - (2.0_real64 / pi) * atan(t_grid(i))
       if (.not. valid .or. abs(p - expected) > 1.0e-9_real64) &
            violations_closed_df1 = violations_closed_df1 + 1
       call student_t_two_sided_p(t_grid(i), 2.0_real64, valid, p)
       expected = 1.0_real64 - t_grid(i) / &
            sqrt(t_grid(i) * t_grid(i) + 2.0_real64)
       if (.not. valid .or. abs(p - expected) > 1.0e-9_real64) &
            violations_closed_df2 = violations_closed_df2 + 1
       call student_t_two_sided_p(t_grid(i), 4.0_real64, valid, p)
       expected = t_grid(i) / sqrt(4.0_real64 + t_grid(i) * t_grid(i))
       expected = 1.0_real64 - 1.5_real64 * expected + &
            0.5_real64 * expected * expected * expected
       if (.not. valid .or. abs(p - expected) > 1.0e-9_real64) &
            violations_closed_df4 = violations_closed_df4 + 1
    end do

    violations_additional_ref = 0
    do i = 1, size(t_ref)
       call student_t_two_sided_p(t_ref(i), df_ref(i), valid, p)
       if (.not. valid .or. abs(p - p_ref(i)) > 1.0e-6_real64) then
          violations_additional_ref = violations_additional_ref + 1
          write(error_unit, '(A,ES16.8,A,ES16.8)') &
               'FAIL: student t additional reference actual=', p, &
               ' expected=', p_ref(i)
       end if
    end do

    seed = seed_start + 91_int64
    violations_seeded_bounds = 0
    violations_seeded_symmetry = 0
    violations_seeded_t = 0
    violations_seeded_df = 0
    do k = 1, 64
       call next_seeded_value(seed, u)
       t_value = 0.25_real64 + abs(u - 0.5_real64) * 6.0_real64
       call next_seeded_value(seed, u)
       df_value = 0.5_real64 + u * 30.0_real64
       call student_t_two_sided_p(t_value, df_value, valid, p)
       call student_t_two_sided_p(-t_value, df_value, valid_neg, p_neg)
       call student_t_two_sided_p(2.0_real64 * t_value, df_value, valid2, p2)
       call student_t_two_sided_p(t_value, 2.0_real64 * df_value, valid3, p3)
       if (.not. (valid .and. valid_neg .and. valid2 .and. valid3)) &
            violations_seeded_bounds = violations_seeded_bounds + 1
       if (p < 0.0_real64 .or. p > 1.0_real64) &
            violations_seeded_bounds = violations_seeded_bounds + 1
       if (abs(p - p_neg) > 1.0e-14_real64) &
            violations_seeded_symmetry = violations_seeded_symmetry + 1
       if (.not. (p2 < p)) violations_seeded_t = violations_seeded_t + 1
       if (p3 > p + 1.0e-12_real64) &
            violations_seeded_df = violations_seeded_df + 1
    end do

    call check_true(violations_grid_bounds == 0, &
         'student t property: grid p in [0,1] and valid')
    call check_true(violations_grid_symmetry == 0, &
         'student t property: grid symmetry p(t,df) = p(-t,df)')
    call check_true(violations_t_monotonic == 0, &
         'student t property: grid p strictly decreases with |t|')
    call check_true(violations_df_monotonic == 0, &
         'student t property: grid p does not increase with df at fixed |t|')
    call check_true(violations_zero == 0, &
         'student t property: p(0,df) = 1 across df grid')
    call check_true(violations_closed_df1 == 0, &
         'student t property: df=1 closed form matches across t grid')
    call check_true(violations_closed_df2 == 0, &
         'student t property: df=2 closed form matches across t grid')
    call check_true(violations_closed_df4 == 0, &
         'student t property: df=4 closed form matches across t grid')
    call check_true(violations_additional_ref == 0, &
         'student t property: additional independent references match')
    call check_true(violations_seeded_bounds == 0, &
         'student t property: seeded pairs valid with p in [0,1]')
    call check_true(violations_seeded_symmetry == 0, &
         'student t property: seeded pairs symmetric')
    call check_true(violations_seeded_t == 0, &
         'student t property: seeded p strictly decreases with |t|')
    call check_true(violations_seeded_df == 0, &
         'student t property: seeded p does not increase with df')

    call student_t_two_sided_p(1.0_real64, -1.0_real64, valid, p)
    call check_true(.not. valid, 'student t property: negative df invalid')
    call check_close(p, 0.0_real64, 1.0e-12_real64, &
         'student t property: negative df p zero')
    call student_t_two_sided_p(1.0_real64, nan_value, valid, p)
    call check_true(.not. valid, 'student t property: NaN df invalid')
    call check_close(p, 0.0_real64, 1.0e-12_real64, &
         'student t property: NaN df p zero')
    call student_t_two_sided_p(1.0_real64, inf_value, valid, p)
    call check_true(.not. valid, 'student t property: infinite df invalid')
    call check_close(p, 0.0_real64, 1.0e-12_real64, &
         'student t property: infinite df p zero')
    call student_t_two_sided_p(nan_value, 5.0_real64, valid, p)
    call check_true(.not. valid, 'student t property: NaN t invalid')
    call check_close(p, 0.0_real64, 1.0e-12_real64, &
         'student t property: NaN t p zero')
    call student_t_two_sided_p(inf_value, 5.0_real64, valid, p)
    call check_true(valid, 'student t property: infinite t valid')
    call check_close(p, 0.0_real64, 1.0e-12_real64, &
         'student t property: infinite t p zero')
    call student_t_two_sided_p(-inf_value, 5.0_real64, valid, p)
    call check_true(valid, 'student t property: negative infinite t valid')
    call check_close(p, 0.0_real64, 1.0e-12_real64, &
         'student t property: negative infinite t p zero')
  end subroutine test_welch_properties

  subroutine test_beta_properties()
    real(real64), parameter :: x_grid(7) = [0.01_real64, 0.1_real64, &
         0.25_real64, 0.5_real64, 0.75_real64, 0.9_real64, 0.99_real64]
    real(real64), parameter :: a_grid(8) = [0.5_real64, 1.5_real64, &
         2.5_real64, 0.5_real64, 10.5_real64, 5.5_real64, 25.0_real64, &
         100.0_real64]
    real(real64), parameter :: b_grid(8) = [0.5_real64, 2.5_real64, &
         4.5_real64, 10.5_real64, 0.5_real64, 0.25_real64, 15.0_real64, &
         50.0_real64]
    real(real64), parameter :: symmetry_tolerance = 1.0e-9_real64
    integer :: i, j, violations_range, violations_symmetry
    integer :: violations_monotonic
    real(real64) :: value, mirrored, previous

    violations_range = 0
    violations_symmetry = 0
    violations_monotonic = 0
    do j = 1, size(a_grid)
       previous = -1.0_real64
       do i = 1, size(x_grid)
          value = regularized_incomplete_beta(x_grid(i), a_grid(j), b_grid(j))
          mirrored = regularized_incomplete_beta(1.0_real64 - x_grid(i), &
               b_grid(j), a_grid(j))
          if (value < 0.0_real64 .or. value > 1.0_real64) &
               violations_range = violations_range + 1
          if (abs(value + mirrored - 1.0_real64) > symmetry_tolerance) &
               violations_symmetry = violations_symmetry + 1
          if (i > 1 .and. value < previous - 1.0e-12_real64) &
               violations_monotonic = violations_monotonic + 1
          previous = value
       end do
    end do
    call check_true(violations_range == 0, &
         'incomplete beta property: grid values in [0,1]')
    call check_true(violations_symmetry == 0, &
         'incomplete beta property: symmetry I_x(a,b) + I_1-x(b,a) = 1')
    call check_true(violations_monotonic == 0, &
         'incomplete beta property: grid is nondecreasing in x')
    call check_close(regularized_incomplete_beta(0.0_real64, &
         0.5_real64, 0.5_real64), 0.0_real64, 1.0e-12_real64, &
         'incomplete beta property: x=0 gives zero')
    call check_close(regularized_incomplete_beta(-0.5_real64, &
         0.5_real64, 0.5_real64), 0.0_real64, 1.0e-12_real64, &
         'incomplete beta property: x<0 gives zero')
    call check_close(regularized_incomplete_beta(1.0_real64, &
         0.5_real64, 0.5_real64), 1.0_real64, 1.0e-12_real64, &
         'incomplete beta property: x=1 gives one')
    call check_close(regularized_incomplete_beta(1.5_real64, &
         0.5_real64, 0.5_real64), 1.0_real64, 1.0e-12_real64, &
         'incomplete beta property: x>1 gives one')
    call check_close(regularized_incomplete_beta(0.5_real64, &
         0.0_real64, 1.0_real64), 0.0_real64, 1.0e-12_real64, &
         'incomplete beta property: a=0 gives zero')
    call check_close(regularized_incomplete_beta(0.5_real64, &
         -1.0_real64, 2.0_real64), 0.0_real64, 1.0e-12_real64, &
         'incomplete beta property: a<0 gives zero')
    call check_close(regularized_incomplete_beta(0.5_real64, &
         1.0_real64, 0.0_real64), 0.0_real64, 1.0e-12_real64, &
         'incomplete beta property: b=0 gives zero')
    call check_close(regularized_incomplete_beta(0.5_real64, &
         2.0_real64, -1.0_real64), 0.0_real64, 1.0e-12_real64, &
         'incomplete beta property: b<0 gives zero')
  end subroutine test_beta_properties

  subroutine test_summary_properties()
    integer(int64), parameter :: seed_start = 864200975_int64
    real(real64), parameter :: translation = 7.5_real64
    real(real64), parameter :: scale = 2.5_real64
    integer :: k, n, violations_translation, violations_scale
    integer(int64) :: seed
    real(real64), allocatable :: values(:), translated(:), scaled(:)
    type(summary_stats_t) :: base, shifted, rescaled

    violations_translation = 0
    violations_scale = 0
    seed = seed_start
    do k = 1, 32
       n = 2 + mod(5 * k, 31)
       allocate(values(n), translated(n), scaled(n))
       call fill_seeded_plot(values, seed)
       translated = values + translation
       scaled = values * scale
       call compute_summary(values, base)
       call compute_summary(translated, shifted)
       call compute_summary(scaled, rescaled)
       call compare_summary_shift(base, shifted, translation, &
            violations_translation)
       call compare_summary_scale(base, rescaled, scale, violations_scale)
       deallocate(values, translated, scaled)
    end do
    call check_true(violations_translation == 0, &
         'summary property: translation invariants for 32 seeded samples')
    call check_true(violations_scale == 0, &
         'summary property: positive scale invariants for 32 seeded samples')
  end subroutine test_summary_properties

  subroutine compare_summary_shift(base, shifted, shift, violations)
    type(summary_stats_t), intent(in) :: base, shifted
    real(real64), intent(in) :: shift
    integer, intent(inout) :: violations
    real(real64), parameter :: tol = 1.0e-9_real64
    real(real64) :: tolerance

    if (base%count /= shifted%count) violations = violations + 1
    if (base%ci_valid .neqv. shifted%ci_valid) violations = violations + 1
    if (base%outliers /= shifted%outliers) violations = violations + 1
    if (abs(shifted%stddev - base%stddev) > &
         tol * max(1.0_real64, abs(base%stddev))) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%mean + shift))
    if (abs(shifted%mean - (base%mean + shift)) > tolerance) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%median + shift))
    if (abs(shifted%median - (base%median + shift)) > tolerance) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%minimum + shift))
    if (abs(shifted%minimum - (base%minimum + shift)) > tolerance) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%maximum + shift))
    if (abs(shifted%maximum - (base%maximum + shift)) > tolerance) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%ci_lower + shift))
    if (abs(shifted%ci_lower - (base%ci_lower + shift)) > tolerance) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%ci_upper + shift))
    if (abs(shifted%ci_upper - (base%ci_upper + shift)) > tolerance) &
         violations = violations + 1
  end subroutine compare_summary_shift

  subroutine compare_summary_scale(base, scaled, factor, violations)
    type(summary_stats_t), intent(in) :: base, scaled
    real(real64), intent(in) :: factor
    integer, intent(inout) :: violations
    real(real64), parameter :: tol = 1.0e-9_real64
    real(real64) :: tolerance

    if (base%count /= scaled%count) violations = violations + 1
    if (base%ci_valid .neqv. scaled%ci_valid) violations = violations + 1
    if (base%outliers /= scaled%outliers) violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%mean * factor))
    if (abs(scaled%mean - base%mean * factor) > tolerance) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%median * factor))
    if (abs(scaled%median - base%median * factor) > tolerance) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%stddev * factor))
    if (abs(scaled%stddev - base%stddev * factor) > tolerance) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%minimum * factor))
    if (abs(scaled%minimum - base%minimum * factor) > tolerance) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%maximum * factor))
    if (abs(scaled%maximum - base%maximum * factor) > tolerance) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%ci_lower * factor))
    if (abs(scaled%ci_lower - base%ci_lower * factor) > tolerance) &
         violations = violations + 1
    tolerance = tol * max(1.0_real64, abs(base%ci_upper * factor))
    if (abs(scaled%ci_upper - base%ci_upper * factor) > tolerance) &
         violations = violations + 1
  end subroutine compare_summary_scale

  subroutine next_seeded_value(seed, value)
    integer(int64), intent(inout) :: seed
    real(real64), intent(out) :: value
    seed = mod(1103515245_int64 * seed + 12345_int64, 2147483648_int64)
    value = real(seed, real64) / 2147483648.0_real64
  end subroutine next_seeded_value

  subroutine fill_seeded_plot(values, seed)
    real(real64), intent(out) :: values(:)
    integer(int64), intent(inout) :: seed
    real(real64) :: u
    integer :: i
    do i = 1, size(values)
       call next_seeded_value(seed, u)
       values(i) = 4.0_real64 * u - 2.0_real64
    end do
  end subroutine fill_seeded_plot

  subroutine test_render()
    type(histogram_t) :: hist
    type(command_histogram_t) :: items(2)
    character(len=:), allocatable :: text, svg
    integer :: i, total

    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64, 3.0_real64], &
                           2, hist)
    call check_int(hist%bin_count, 2, 'render bins 2')
    call check_int(hist%sample_count, 4, 'render sample count 4')
    call check_int(hist%counts(1), 2, 'render first bin count 2')
    call check_int(hist%counts(2), 2, 'render second bin count 2')
    call check_int(sum(hist%counts), 4, 'render counts sum 4')

    call compute_histogram([0.0_real64, 10.0_real64], 5, hist)
    call check_int(hist%bin_count, 5, 'render bins 5')
    call check_int(sum(hist%counts), 2, 'render min max counts sum 2')
    call check_int(hist%counts(1), 1, 'render min assigned to first bin')
    call check_int(hist%counts(5), 1, 'render max assigned to last bin')
    call check_int(hist%counts(3), 0, 'render middle bin empty')

    call compute_histogram([-10.0_real64, -5.0_real64, 0.0_real64, &
                            5.0_real64, 10.0_real64], 2, hist)
    call check_int(hist%counts(1), 2, 'render negative first bin count')
    call check_int(hist%counts(2), 3, 'render negative second bin count')
    call check_int(sum(hist%counts), 5, 'render negative counts sum 5')

    call compute_histogram([3.0_real64, 3.0_real64, 3.0_real64], 10, hist)
    call check_true(hist%all_equal, 'render all-equal flagged')
    call check_int(hist%bin_count, 1, 'render all-equal one bin')
    call check_int(hist%counts(1), 3, 'render all-equal count 3')
    call check_close(hist%lows(1), 3.0_real64, 1.0e-12_real64, &
                     'render all-equal low')
    call check_close(hist%highs(1), 3.0_real64, 1.0e-12_real64, &
                     'render all-equal high')

    call compute_histogram([-1.0_real64, 0.0_real64, 1.0_real64], 1, hist)
    call check_int(hist%bin_count, 1, 'render bins 1')
    call check_int(hist%counts(1), 3, 'render bins 1 count 3')

    call compute_histogram([1.0_real64, 2.0_real64, 3.0_real64], 100, hist)
    call check_int(hist%bin_count, 100, 'render bins 100')
    call check_int(sum(hist%counts), 3, 'render bins 100 counts sum 3')

    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64, 3.0_real64], &
                           2, hist)
    text = render_terminal_histogram(1, hist)
    call check_true(index(text, 'Histogram for Command 1') > 0, &
                    'terminal histogram command label')
    call check_true(index(text, 'bins=2') > 0, 'terminal histogram bins label')
    call check_true(index(text, 'samples=4') > 0, &
                    'terminal histogram samples label')
    call check_true(index(text, 'count=2 |') > 0, &
                    'terminal histogram bin count')
    call check_true(all_ascii(text), 'terminal histogram is ASCII only')
    call check_text(render_terminal_histogram(1, hist), text, &
                    'terminal histogram deterministic')

    call compute_histogram([0.0_real64, 10.0_real64], 5, hist)
    text = render_terminal_histogram(2, hist)
    call check_true(index(text, 'count=0 |') > 0, &
                    'terminal histogram empty bin count zero')
    call check_true(index(text, 'bin 5 ') > 0, &
                    'terminal histogram prints last bin')

    call check_text(xml_escape('a & b < c > d " e '' f'), &
         'a &amp; b &lt; c &gt; d &quot; e &apos; f', 'xml escape five chars')
    call check_text(xml_escape(''), '', 'xml escape empty')

    items(1)%command = 'a & <b> "c" ''d'''
    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64, 3.0_real64], &
                           2, items(1)%hist)
    items(2)%command = 'plain'
    call compute_histogram([5.0_real64, 5.0_real64, 5.0_real64], 2, &
                           items(2)%hist)
    svg = render_svg_histogram('time & <metric>', items)
    call check_true(index(svg, '<?xml version="1.0" encoding="UTF-8"?>') == 1, &
                    'svg xml declaration')
    call check_true(index(svg, '<svg xmlns="http://www.w3.org/2000/svg"') > 0, &
                    'svg namespace')
    call check_true(index(svg, 'viewBox="0 0 ') > 0, 'svg viewBox')
    call check_true(index(svg, '<title>') > 0, 'svg title')
    call check_true(index(svg, &
         'a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;') > 0, &
         'svg escaped command')
    call check_true(index(svg, 'time &amp; &lt;metric&gt;') > 0, &
                    'svg escaped metric')
    call check_int(count_substring(svg, '<g>'), 2, 'svg two command panels')
    call check_int(count_substring(svg, '<line '), 4, &
                   'svg axis plus baseline per panel')
    call check_int(count_substring(svg, 'fill="#4c72b0"'), 3, &
                   'svg bar count equals bin count')
    call check_true(index(svg, 'count=') == 0, 'svg no count equals text')
    call check_true(index(svg, '[') == 0, 'svg no bracketed range labels')
    call check_int(count_substring(svg, 'text-anchor="end"'), 6, &
                   'svg y count tick labels')
    call check_true(index(svg, &
         '<text x="34" y="173" font-size="10" fill="#000000" ' // &
         'text-anchor="end">1</text>') > 0, &
         'svg y midpoint count tick mapped position')
    call check_true(index(svg, &
         '<text x="34" y="123" font-size="10" fill="#000000" ' // &
         'text-anchor="end">2</text>') > 0, &
         'svg y max count tick mapped position')
    call check_int(count_substring(svg, &
         'font-size="10" fill="#000000" text-anchor="middle"'), 4, &
         'svg x tick labels including all-equal single tick')
    call check_true(index(svg, &
         '<text x="40" y="236" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">0</text>') > 0, &
         'svg x first boundary tick')
    call check_true(index(svg, &
         '<text x="400" y="236" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">1.5</text>') > 0, &
         'svg x interior boundary tick')
    call check_true(index(svg, &
         '<text x="760" y="236" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">3</text>') > 0, &
         'svg x last boundary tick')
    call check_int(count_substring(svg, '>5</text>'), 1, &
                   'svg all-equal one tick deduplicated')
    call check_int(count_substring(svg, &
         'font-size="9" fill="#000000" text-anchor="middle"'), 3, &
         'svg bar-top count labels')
    call check_true(index(svg, &
         '<text x="219" y="117" font-size="9" fill="#000000" ' // &
         'text-anchor="middle">2</text>') > 0, &
         'svg first bar count label')
    call check_true(index(svg, &
         '<text x="399" y="337" font-size="9" fill="#000000" ' // &
         'text-anchor="middle">3</text>') > 0, &
         'svg all-equal bar count label')
    call check_true(index(svg, '<script') == 0, 'svg no script')
    call check_true(index(svg, 'xlink') == 0, 'svg no xlink')
    call check_true(index(svg, '<image') == 0, 'svg no image')
    call check_true(index(svg, '@import') == 0, 'svg no css import')
    call check_true(index(svg, 'url(') == 0, 'svg no css url')
    call check_true(index(svg, 'font-family') == 0, 'svg no font reference')
    call check_true(index(svg, '<foreignObject') == 0, &
                    'svg no foreignObject')
    call check_true(svg(len(svg):len(svg)) == achar(10), &
                    'svg ends with newline')
    call check_text(render_svg_histogram('time & <metric>', items), svg, &
                    'svg deterministic')
    svg = render_svg_histogram('time_wall_clock', items(1:1))
    call check_true(index(svg, '0 s</text>') > 0, &
                    'svg time first tick unit suffix')
    call check_true(index(svg, '1.5 s</text>') > 0, &
                    'svg time interior tick unit suffix')
    call check_true(index(svg, '3 s</text>') > 0, &
                    'svg time last tick unit suffix')
    svg = render_svg_histogram('memory_peak_resident', items(1:1))
    call check_true(index(svg, '0 B</text>') > 0, &
                    'svg raw memory byte unit suffix')

    total = 0
    do i = 1, size(items(1)%hist%counts)
       total = total + items(1)%hist%counts(i)
    end do
    call check_int(total, 4, 'svg fixture counts sum')
  end subroutine test_render

  subroutine test_histogram_lower_bound()
    type(histogram_t) :: hist, default_hist
    character(len=:), allocatable :: text
    real(real64) :: nan_value, inf_value

    call compute_histogram([-2.0_real64, 0.0_real64, 1.0_real64, &
                            2.0_real64, 3.0_real64, 4.0_real64], 4, hist, &
                            0.0_real64)
    call check_int(hist%sample_count, 6, 'lower bound sample count total')
    call check_int(hist%bin_count, 4, 'lower bound bin count')
    call check_int(sum(hist%counts), 5, 'lower bound excludes below range')
    call check_int(hist%counts(1), 1, 'lower bound endpoint in first bin')
    call check_int(hist%counts(2), 1, 'lower bound second bin count')
    call check_int(hist%counts(3), 1, 'lower bound third bin count')
    call check_int(hist%counts(4), 2, 'lower bound maximum in last bin')
    call check_close(hist%lows(1), 0.0_real64, 1.0e-12_real64, &
                     'lower bound first low')
    call check_close(hist%highs(4), 4.0_real64, 1.0e-12_real64, &
                     'lower bound last high')
    text = render_terminal_histogram(1, hist)
    call check_true(index(text, 'samples=6') > 0, &
                    'lower bound histogram retains total samples')
    call check_true(index(text, &
         '[0.000000E+000, 1.000000E+000)') > 0, &
         'lower bound range label first bin')
    call check_true(index(text, &
         '[3.000000E+000, 4.000000E+000]') > 0, &
         'lower bound range label last bin')

    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64, &
                            3.0_real64], 2, default_hist)
    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64, &
                            3.0_real64], 2, hist, 0.0_real64)
    call check_int(hist%bin_count, 2, &
                   'lower bound equal data minimum bins unchanged')
    call check_int(hist%counts(1), default_hist%counts(1), &
                   'lower bound equal data minimum first count unchanged')
    call check_int(hist%counts(2), default_hist%counts(2), &
                   'lower bound equal data minimum last count unchanged')
    call check_text(render_terminal_histogram(1, hist), &
                    render_terminal_histogram(1, default_hist), &
                    'lower bound equal data minimum output unchanged')

    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64, &
                            3.0_real64], 2, hist, 1.0_real64)
    call check_int(hist%sample_count, 4, 'inside lower bound sample count')
    call check_int(sum(hist%counts), 3, 'inside lower bound in-range sum')
    call check_int(hist%counts(1), 1, 'inside lower bound first bin count')
    call check_int(hist%counts(2), 2, 'inside lower bound second bin count')
    call check_close(hist%lows(1), 1.0_real64, 1.0e-12_real64, &
                     'inside lower bound first low')
    call check_close(hist%highs(2), 3.0_real64, 1.0e-12_real64, &
                     'inside lower bound last high')

    call compute_histogram([10.0_real64, 20.0_real64, 30.0_real64], 4, &
                           hist, 0.0_real64)
    call check_int(sum(hist%counts), 3, 'below data minimum counts sum')
    call check_int(hist%counts(1), 0, 'below data minimum empty lower bin')
    call check_int(hist%counts(4), 1, 'below data minimum last bin count')
    call check_close(hist%lows(1), 0.0_real64, 1.0e-12_real64, &
                     'below data minimum range start')

    call compute_histogram([5.0_real64, 10.0_real64], 5, hist, 0.0_real64)
    call check_int(sum(hist%counts), 2, 'empty lower bins counts sum')
    call check_int(hist%counts(1), 0, 'empty lower bins first zero')
    call check_int(hist%counts(2), 0, 'empty lower bins second zero')
    call check_int(hist%counts(3), 1, 'empty lower bins middle sample')
    call check_int(hist%counts(5), 1, 'empty lower bins maximum')

    call compute_histogram([3.0_real64, 3.0_real64, 3.0_real64], 4, hist, &
                           1.0_real64)
    call check_true(.not. hist%all_equal, &
                    'lower bound all-equal data not one bin')
    call check_int(hist%bin_count, 4, 'lower bound all-equal bin count')
    call check_int(hist%counts(1), 0, 'lower bound all-equal first bin empty')
    call check_int(hist%counts(4), 3, 'lower bound all-equal last bin count')
    call check_int(hist%sample_count, 3, 'lower bound all-equal samples')

    nan_value = ieee_value(0.0_real64, ieee_quiet_nan)
    inf_value = ieee_value(0.0_real64, ieee_positive_inf)
    call check_true(histogram_lower_bound_valid(2.0_real64, 3.0_real64), &
                    'lower bound less than data maximum valid')
    call check_true(.not. histogram_lower_bound_valid(3.0_real64, &
                    3.0_real64), 'lower bound equal data maximum rejected')
    call check_true(.not. histogram_lower_bound_valid(3.5_real64, &
                    3.0_real64), 'lower bound above data maximum rejected')
    call check_true(.not. histogram_lower_bound_valid(nan_value, &
                    3.0_real64), 'lower bound nan rejected')
    call check_true(.not. histogram_lower_bound_valid(1.0_real64, &
                    inf_value), 'data maximum inf rejected')
  end subroutine test_histogram_lower_bound

  subroutine test_histogram_upper_bound()
    type(histogram_t) :: hist, default_hist
    character(len=:), allocatable :: text
    real(real64) :: nan_value, inf_value

    call compute_histogram([-2.0_real64, 0.0_real64, 1.0_real64, &
                            2.0_real64, 3.0_real64, 4.0_real64], 4, hist, &
                            upper_bound=2.0_real64)
    call check_int(hist%sample_count, 6, 'upper bound sample count total')
    call check_int(hist%bin_count, 4, 'upper bound bin count')
    call check_true(.not. hist%all_equal, 'upper bound all-equal flag false')
    call check_int(sum(hist%counts), 4, 'upper bound excludes above range')
    call check_int(hist%counts(1), 1, 'upper bound data minimum in first bin')
    call check_int(hist%counts(2), 0, 'upper bound empty second bin')
    call check_int(hist%counts(3), 1, 'upper bound middle value count')
    call check_int(hist%counts(4), 2, 'upper bound endpoint in last bin')
    call check_close(hist%minimum, -2.0_real64, 1.0e-12_real64, &
                     'upper bound first low')
    call check_close(hist%maximum, 2.0_real64, 1.0e-12_real64, &
                     'upper bound last high')
    call check_close(hist%lows(1), -2.0_real64, 1.0e-12_real64, &
                     'upper bound range label start')
    call check_close(hist%highs(4), 2.0_real64, 1.0e-12_real64, &
                     'upper bound range label end')
    text = render_terminal_histogram(1, hist)
    call check_true(index(text, 'samples=6') > 0, &
                    'upper bound histogram retains total samples')
    call check_true(index(text, &
         '[-2.000000E+000, -1.000000E+000)') > 0, &
         'upper bound range label first bin')
    call check_true(index(text, &
         '[1.000000E+000, 2.000000E+000]') > 0, &
         'upper bound range label last bin')

    call compute_histogram([-2.0_real64, 0.0_real64, 1.0_real64, &
                            2.0_real64, 3.0_real64, 4.0_real64], 3, hist, &
                            lower_bound=0.0_real64, upper_bound=3.0_real64)
    call check_int(hist%sample_count, 6, 'combined range sample count total')
    call check_int(hist%bin_count, 3, 'combined range bin count')
    call check_int(sum(hist%counts), 4, &
                   'combined range excludes below and above')
    call check_int(hist%counts(1), 1, 'combined range lower endpoint included')
    call check_int(hist%counts(2), 1, 'combined range middle count')
    call check_int(hist%counts(3), 2, 'combined range upper endpoint included')
    call check_close(hist%lows(1), 0.0_real64, 1.0e-12_real64, &
                     'combined range first low')
    call check_close(hist%highs(3), 3.0_real64, 1.0e-12_real64, &
                     'combined range last high')
    text = render_terminal_histogram(1, hist)
    call check_true(index(text, &
         '[0.000000E+000, 1.000000E+000)') > 0, &
         'combined range range label first bin')
    call check_true(index(text, &
         '[1.000000E+000, 2.000000E+000)') > 0, &
         'combined range range label middle bin')
    call check_true(index(text, &
         '[2.000000E+000, 3.000000E+000]') > 0, &
         'combined range range label last bin')

    call compute_histogram([0.0_real64, 10.0_real64], 2, hist, &
                            lower_bound=4.0_real64, upper_bound=6.0_real64)
    call check_int(hist%sample_count, 2, 'empty range retains sample count')
    call check_int(hist%bin_count, 2, 'empty range bin count')
    call check_int(hist%counts(1), 0, 'empty range first bin zero')
    call check_int(hist%counts(2), 0, 'empty range second bin zero')
    call check_close(hist%lows(1), 4.0_real64, 1.0e-12_real64, &
                     'empty range first low')
    call check_close(hist%highs(2), 6.0_real64, 1.0e-12_real64, &
                     'empty range last high')
    text = render_terminal_histogram(1, hist)
    call check_true(index(text, 'samples=2') > 0, &
                    'empty range histogram retains total samples')
    call check_true(index(text, &
         '[5.000000E+000, 6.000000E+000]') > 0, &
         'empty range last label spans upper bound')

    call compute_histogram([3.0_real64, 3.0_real64, 3.0_real64], 4, hist, &
                            upper_bound=5.0_real64)
    call check_true(.not. hist%all_equal, &
                    'upper bound all-equal data not one bin')
    call check_int(hist%bin_count, 4, 'upper bound all-equal bin count')
    call check_int(hist%sample_count, 3, 'upper bound all-equal sample count')
    call check_int(hist%counts(1), 3, &
                   'upper bound all-equal lower endpoint first bin')
    call check_int(hist%counts(2), 0, 'upper bound all-equal second bin empty')
    call check_int(hist%counts(4), 0, 'upper bound all-equal last bin empty')
    call check_close(hist%lows(1), 3.0_real64, 1.0e-12_real64, &
                     'upper bound all-equal first low')
    call check_close(hist%highs(4), 5.0_real64, 1.0e-12_real64, &
                     'upper bound all-equal last high')

    call compute_histogram([3.0_real64, 3.0_real64, 3.0_real64], 10, &
                           default_hist)
    call check_true(default_hist%all_equal, &
                    'default all-equal data still one bin')
    call check_int(default_hist%bin_count, 1, &
                   'default all-equal bin count unchanged')
    call check_int(default_hist%counts(1), 3, &
                   'default all-equal count unchanged')
    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64, &
                            3.0_real64], 2, default_hist)
    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64, &
                            3.0_real64], 2, hist, upper_bound=3.0_real64)
    call check_int(hist%bin_count, 2, &
                   'upper bound equal data maximum bins unchanged')
    call check_int(hist%counts(1), default_hist%counts(1), &
                   'upper bound equal data maximum first count unchanged')
    call check_int(hist%counts(2), default_hist%counts(2), &
                   'upper bound equal data maximum last count unchanged')
    call check_text(render_terminal_histogram(1, hist), &
                    render_terminal_histogram(1, default_hist), &
                    'upper bound equal data maximum output unchanged')

    nan_value = ieee_value(0.0_real64, ieee_quiet_nan)
    inf_value = ieee_value(0.0_real64, ieee_positive_inf)
    call check_true(histogram_upper_bound_valid(5.0_real64, 3.0_real64), &
                    'upper bound greater than data minimum valid')
    call check_true(.not. histogram_upper_bound_valid(3.0_real64, &
                    3.0_real64), 'upper bound equal data minimum rejected')
    call check_true(.not. histogram_upper_bound_valid(2.0_real64, &
                    3.0_real64), 'upper bound below data minimum rejected')
    call check_true(.not. histogram_upper_bound_valid(nan_value, &
                    3.0_real64), 'upper bound nan rejected')
    call check_true(.not. histogram_upper_bound_valid(inf_value, &
                    -inf_value), 'upper bound inf rejected')
    call check_true(.not. histogram_upper_bound_valid(5.0_real64, &
                    nan_value), 'data minimum nan rejected')
    call check_true(histogram_range_valid(1.0_real64, 2.0_real64), &
                    'combined range ordered valid')
    call check_true(.not. histogram_range_valid(2.0_real64, &
                    2.0_real64), 'combined range equal rejected')
    call check_true(.not. histogram_range_valid(3.0_real64, &
                    2.0_real64), 'combined range reversed rejected')
    call check_true(.not. histogram_range_valid(nan_value, &
                    2.0_real64), 'combined range nan lower rejected')
    call check_true(.not. histogram_range_valid(1.0_real64, &
                    inf_value), 'combined range inf upper rejected')
  end subroutine test_histogram_upper_bound

  subroutine test_html_render()
    character(len=1), parameter :: nl = achar(10)
    character(len=*), parameter :: declaration = &
         '<?xml version="1.0" encoding="UTF-8"?>'
    character(len=:), allocatable :: svg, inline_svg, html, expected, title
    character(len=:), allocatable :: replacement

    replacement = char(239) // char(191) // char(189)
    inline_svg = '<svg xmlns="http://www.w3.org/2000/svg">' // nl // &
                 '<title>hyperfart-plot histogram: x</title>' // nl // &
                 '</svg>' // nl
    svg = declaration // nl // inline_svg
    title = 'a & b < c > d " e '' f' // achar(1)
    html = render_html_document(title, svg)
    expected = '<!DOCTYPE html>' // nl // &
               '<html lang="en">' // nl // &
               '<head>' // nl // &
               '<meta charset="utf-8">' // nl // &
               '<title>a &amp; b &lt; c &gt; d &quot; e &apos; f' // &
               replacement // '</title>' // nl // &
               '</head>' // nl // &
               '<body>' // nl // &
               inline_svg // &
               '</body>' // nl // &
               '</html>' // nl
    call check_true(index(html, '<!DOCTYPE html>') == 1, &
                    'html document starts with doctype')
    call check_true(html(len(html):len(html)) == nl, &
                    'html document ends with newline')
    call check_text(html, expected, 'html document exact structure')
    call check_true(index(html, '<?xml') == 0, &
                    'html document omits xml declaration')
    call check_true(index(html, inline_svg) > 0, &
                    'html document embeds svg bytes unchanged')
    call check_text(render_html_document(title, svg), html, &
                    'html document deterministic')
    html = render_html_document('plain', inline_svg)
    call check_true(index(html, inline_svg) > 0, &
                    'html renderer leaves declaration-free svg unchanged')
  end subroutine test_html_render

  subroutine test_moving_average()
    real(real64), allocatable :: average(:), values(:)

    call compute_moving_average([1.0_real64, 2.0_real64, 3.0_real64, &
                                 4.0_real64, 5.0_real64], 3, average)
    call check_int(size(average), 5, 'moving average width 3 size')
    call check_close(average(1), 4.0_real64 / 3.0_real64, 1.0e-12_real64, &
                     'moving average width 3 index 1')
    call check_close(average(2), 2.0_real64, 1.0e-12_real64, &
                     'moving average width 3 index 2')
    call check_close(average(3), 3.0_real64, 1.0e-12_real64, &
                     'moving average width 3 index 3')
    call check_close(average(4), 4.0_real64, 1.0e-12_real64, &
                     'moving average width 3 index 4')
    call check_close(average(5), 14.0_real64 / 3.0_real64, 1.0e-12_real64, &
                     'moving average width 3 index 5')

    call compute_moving_average([1.0_real64, 2.0_real64, 3.0_real64, &
                                 4.0_real64, 5.0_real64], 2, average)
    call check_close(average(1), 1.0_real64, 1.0e-12_real64, &
                     'moving average width 2 index 1')
    call check_close(average(2), 1.5_real64, 1.0e-12_real64, &
                     'moving average width 2 index 2')
    call check_close(average(3), 2.5_real64, 1.0e-12_real64, &
                     'moving average width 2 index 3')
    call check_close(average(4), 3.5_real64, 1.0e-12_real64, &
                     'moving average width 2 index 4')
    call check_close(average(5), 4.5_real64, 1.0e-12_real64, &
                     'moving average width 2 index 5')

    values = [1.0_real64, 2.0_real64, 3.0_real64]
    call compute_moving_average(values, 1, average)
    call check_close(average(1), 1.0_real64, 1.0e-12_real64, &
                     'moving average width 1 index 1')
    call check_close(average(2), 2.0_real64, 1.0e-12_real64, &
                     'moving average width 1 index 2')
    call check_close(average(3), 3.0_real64, 1.0e-12_real64, &
                     'moving average width 1 index 3')

    call compute_moving_average(values, 10, average)
    call check_int(size(average), 3, 'moving average width 10 size')
    call check_close(average(1), 1.7_real64, 1.0e-12_real64, &
                     'moving average width 10 index 1')
    call check_close(average(2), 1.9_real64, 1.0e-12_real64, &
                     'moving average width 10 index 2')
    call check_close(average(3), 2.1_real64, 1.0e-12_real64, &
                     'moving average width 10 index 3')

    call check_int(default_moving_average_width(1), 1, &
                   'default moving average width 1 sample')
    call check_int(default_moving_average_width(4), 1, &
                   'default moving average width 4 samples')
    call check_int(default_moving_average_width(5), 1, &
                   'default moving average width 5 samples')
    call check_int(default_moving_average_width(9), 1, &
                   'default moving average width 9 samples')
    call check_int(default_moving_average_width(10), 2, &
                   'default moving average width 10 samples')
    call check_int(moving_average_width_min, 1, 'moving average minimum width')
    call check_int(moving_average_width_max, 10000, &
                   'moving average maximum width')
  end subroutine test_moving_average

  subroutine test_progression_render()
    type(progression_t) :: prog
    type(command_progression_t) :: items(2)
    character(len=:), allocatable :: text, svg, expected, replacement
    character(len=1), parameter :: nl = achar(10)

    replacement = char(239) // char(191) // char(189)
    call build_progression(prog, [1.0_real64, 2.0_real64, 3.0_real64, &
                                  4.0_real64, 5.0_real64], 3, .true.)
    text = render_terminal_progression(1, prog)
    expected = &
         '  Progression for Command 1:' // nl // &
         '    samples=5 moving_average_width=3' // nl // &
         '    min=1.000000E+000 max=5.000000E+000' // nl // &
         '     index          sample      moving_avg |plot' // nl // &
         '         1   1.000000E+000   1.333333E+000 |*.o.............................' // nl // &
         '         2   2.000000E+000   2.000000E+000 |.......*........................' // nl // &
         '         3   3.000000E+000   3.000000E+000 |...............*................' // nl // &
         '         4   4.000000E+000   4.000000E+000 |.......................*........' // nl // &
         '         5   5.000000E+000   4.666667E+000 |............................o..*'
    call check_text(text, expected, 'terminal progression exact layout')
    call check_true(all_ascii(text), 'terminal progression is ASCII only')
    call check_true(max_line_length(text) <= 80, &
                    'terminal progression lines at most 80 columns')
    call check_text(render_terminal_progression(1, prog), text, &
                    'terminal progression deterministic')

    call build_progression(prog, [1.0_real64, 1.0_real64], 1, .true.)
    text = render_terminal_progression(2, prog)
    call check_true(index(text, '|*...') > 0, &
                    'terminal progression collision keeps sample marker')
    call check_true(index(text, '|o') == 0, &
                    'terminal progression collision hides average marker')
    call check_true(all_ascii(text), 'terminal progression collision ASCII only')

    call build_progression(prog, [1.0_real64, 1.0_real64], 1, .false.)
    text = render_terminal_progression(3, prog)
    expected = &
         '  Progression for Command 3:' // nl // &
         '    samples=2 moving_average_width=none' // nl // &
         '    min=1.000000E+000 max=1.000000E+000' // nl // &
         '     index          sample |plot' // nl // &
         '         1   1.000000E+000 |*...............................' // nl // &
         '         2   1.000000E+000 |*...............................'
    call check_text(text, expected, 'terminal progression no moving average layout')
    call check_true(index(text, 'moving_avg') == 0, &
                    'terminal progression omits average column')

    call check_text(xml_escape('a & b < c > d " e '' f'), &
         'a &amp; b &lt; c &gt; d &quot; e &apos; f', 'xml escape five chars')
    call check_text(xml_escape(''), '', 'xml escape empty')
    call check_text(xml_escape('a' // achar(1) // 'b' // achar(9) // &
                               achar(10) // achar(13) // achar(31)), &
         'a' // replacement // 'b' // achar(9) // achar(10) // &
         achar(13) // replacement, 'xml escape control replacement')
    call check_text(xml_escape(achar(0) // achar(8) // achar(11) // &
                               achar(12) // achar(14)), &
         replacement // replacement // replacement // replacement // &
         replacement, 'xml escape C0 boundaries')

    items(1)%command = 'a & <b> "c" ''d''' // achar(1)
    call build_progression(items(1)%prog, [1.0_real64, 2.0_real64, &
                                           3.0_real64], 2, .true.)
    items(2)%command = 'plain'
    call build_progression(items(2)%prog, [5.0_real64, 5.0_real64], 0, .false.)
    svg = render_svg_progression('time & <metric>', items)
    call check_true(index(svg, '<?xml version="1.0" encoding="UTF-8"?>') == 1, &
                    'progression svg xml declaration')
    call check_true(index(svg, '<svg xmlns="http://www.w3.org/2000/svg"') > 0, &
                    'progression svg namespace')
    call check_true(index(svg, 'viewBox="0 0 ') > 0, 'progression svg viewBox')
    call check_true(index(svg, '<title>hyperfart-plot progression: ') > 0, &
                    'progression svg title')
    call check_true(index(svg, &
         'a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;' // replacement) > 0, &
         'progression svg escaped command with replacement')
    call check_true(index(svg, 'time &amp; &lt;metric&gt;') > 0, &
                    'progression svg escaped metric')
    call check_int(count_substring(svg, '<g>'), 2, &
                   'progression svg two command panels')
    call check_int(count_substring(svg, '<circle '), 5, &
                   'progression svg sample markers')
    call check_int(count_substring(svg, '<line '), 4, &
                   'progression svg axis lines')
    call check_int(count_substring(svg, '<polyline '), 1, &
                   'progression svg moving average polyline count')
    call check_true(index(svg, 'moving_average_width=none') > 0, &
                    'progression svg disabled average label')
    call check_true(index(svg, 'samples=3 moving_average_width=2') > 0, &
                    'progression svg counts-only metadata')
    call check_true(index(svg, ' min=') == 0 .and. index(svg, ' max=') == 0, &
                    'progression svg omits min max metadata')
    call check_int(count_substring(svg, &
         '<text x="40" y="116" font-size="10" fill="#333333">'), 1, &
         'progression svg metadata position')
    call check_true(index(svg, &
         '<line x1="40" y1="250" x2="760" y2="250" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'progression svg baseline')
    call check_true(index(svg, &
         '<line x1="40" y1="150" x2="40" y2="250" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'progression svg y axis')
    call check_true(index(svg, &
         '<text x="34" y="253" font-size="10" fill="#000000" ' // &
         'text-anchor="end">1</text>') > 0, &
         'progression svg lower y tick')
    call check_true(index(svg, &
         '<text x="34" y="153" font-size="10" fill="#000000" ' // &
         'text-anchor="end">3</text>') > 0, &
         'progression svg upper y tick')
    call check_true(index(svg, &
         '<text x="34" y="443" font-size="10" fill="#000000" ' // &
         'text-anchor="end">5</text>') > 0, &
         'progression svg zero-span midpoint tick')
    call check_true(index(svg, &
         '<text x="40" y="266" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">1</text>') > 0, &
         'progression svg x tick first index')
    call check_true(index(svg, &
         '<text x="760" y="266" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">3</text>') > 0, &
         'progression svg x tick last index')
    call check_true(index(svg, &
         '<circle cx="40" cy="250" r="3" fill="#4c72b0"/>') > 0, &
         'progression svg first sample mapped')
    call check_true(index(svg, &
         '<circle cx="760" cy="150" r="3" fill="#4c72b0"/>') > 0, &
         'progression svg third sample mapped')
    call check_true(index(svg, '<script') == 0, 'progression svg no script')
    call check_true(index(svg, 'xlink') == 0, 'progression svg no xlink')
    call check_true(index(svg, '<image') == 0, 'progression svg no image')
    call check_true(index(svg, '@import') == 0, 'progression svg no css import')
    call check_true(index(svg, 'url(') == 0, 'progression svg no css url')
    call check_true(index(svg, 'font-family') == 0, &
                    'progression svg no font reference')
    call check_true(index(svg, achar(1)) == 0, &
                    'progression svg no raw control byte')
    call check_true(svg(len(svg):len(svg)) == nl, &
                    'progression svg ends with newline')
    call check_text(render_svg_progression('time & <metric>', items), svg, &
                    'progression svg deterministic')
  end subroutine test_progression_render

  subroutine test_whisker_stats()
    type(whisker_t) :: whisk
    type(summary_stats_t) :: stats

    call compute_whisker([1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64, &
                          5.0_real64], whisk)
    call check_int(whisk%sample_count, 5, 'whisker fixture 1 count')
    call check_close(whisk%minimum, 1.0_real64, 1.0e-12_real64, &
                     'whisker fixture 1 min')
    call check_close(whisk%q1, 2.0_real64, 1.0e-12_real64, &
                     'whisker fixture 1 q1')
    call check_close(whisk%median, 3.0_real64, 1.0e-12_real64, &
                     'whisker fixture 1 median')
    call check_close(whisk%q3, 4.0_real64, 1.0e-12_real64, &
                     'whisker fixture 1 q3')
    call check_close(whisk%maximum, 5.0_real64, 1.0e-12_real64, &
                     'whisker fixture 1 max')
    call check_close(whisk%iqr, 2.0_real64, 1.0e-12_real64, &
                     'whisker fixture 1 iqr')
    call check_close(whisk%lower_fence, -1.0_real64, 1.0e-12_real64, &
                     'whisker fixture 1 lower fence')
    call check_close(whisk%upper_fence, 7.0_real64, 1.0e-12_real64, &
                     'whisker fixture 1 upper fence')
    call check_close(whisk%whisker_low, 1.0_real64, 1.0e-12_real64, &
                     'whisker fixture 1 lower whisker')
    call check_close(whisk%whisker_high, 5.0_real64, 1.0e-12_real64, &
                     'whisker fixture 1 upper whisker')
    call check_int(whisk%flier_count, 0, 'whisker fixture 1 flier count')
    call compute_summary([1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64, &
                          5.0_real64], stats)
    call check_close(whisk%median, stats%median, 1.0e-12_real64, &
                     'whisker median equals summary median odd')
    call compute_whisker([5.0_real64, 1.0_real64, 4.0_real64, 2.0_real64, &
                          3.0_real64], whisk)
    call check_close(whisk%q1, 2.0_real64, 1.0e-12_real64, &
                     'whisker unsorted q1')
    call check_close(whisk%median, 3.0_real64, 1.0e-12_real64, &
                     'whisker unsorted median')
    call check_close(whisk%q3, 4.0_real64, 1.0e-12_real64, &
                     'whisker unsorted q3')

    call compute_whisker([1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64, &
                          100.0_real64], whisk)
    call check_close(whisk%q1, 2.0_real64, 1.0e-12_real64, &
                     'whisker fixture 2 q1')
    call check_close(whisk%median, 3.0_real64, 1.0e-12_real64, &
                     'whisker fixture 2 median')
    call check_close(whisk%q3, 4.0_real64, 1.0e-12_real64, &
                     'whisker fixture 2 q3')
    call check_close(whisk%iqr, 2.0_real64, 1.0e-12_real64, &
                     'whisker fixture 2 iqr')
    call check_close(whisk%upper_fence, 7.0_real64, 1.0e-12_real64, &
                     'whisker fixture 2 upper fence')
    call check_close(whisk%whisker_low, 1.0_real64, 1.0e-12_real64, &
                     'whisker fixture 2 lower whisker')
    call check_close(whisk%whisker_high, 4.0_real64, 1.0e-12_real64, &
                     'whisker fixture 2 upper whisker')
    call check_int(whisk%flier_count, 1, 'whisker fixture 2 flier count')
    call check_close(whisk%fliers(1), 100.0_real64, 1.0e-12_real64, &
                     'whisker fixture 2 flier value')

    call compute_whisker([1.0_real64, 2.0_real64], whisk)
    call check_close(whisk%q1, 1.25_real64, 1.0e-12_real64, &
                     'whisker fixture 3 q1')
    call check_close(whisk%median, 1.5_real64, 1.0e-12_real64, &
                     'whisker fixture 3 median')
    call check_close(whisk%q3, 1.75_real64, 1.0e-12_real64, &
                     'whisker fixture 3 q3')
    call check_close(whisk%iqr, 0.5_real64, 1.0e-12_real64, &
                     'whisker fixture 3 iqr')
    call check_close(whisk%whisker_low, 1.0_real64, 1.0e-12_real64, &
                     'whisker fixture 3 lower whisker')
    call check_close(whisk%whisker_high, 2.0_real64, 1.0e-12_real64, &
                     'whisker fixture 3 upper whisker')
    call check_int(whisk%flier_count, 0, 'whisker fixture 3 flier count')
    call compute_summary([1.0_real64, 2.0_real64], stats)
    call check_close(whisk%median, stats%median, 1.0e-12_real64, &
                     'whisker median equals summary median even')

    call compute_whisker([5.0_real64, 5.0_real64], whisk)
    call check_close(whisk%q1, 5.0_real64, 1.0e-12_real64, &
                     'whisker fixture 4 q1')
    call check_close(whisk%median, 5.0_real64, 1.0e-12_real64, &
                     'whisker fixture 4 median')
    call check_close(whisk%q3, 5.0_real64, 1.0e-12_real64, &
                     'whisker fixture 4 q3')
    call check_close(whisk%whisker_low, 5.0_real64, 1.0e-12_real64, &
                     'whisker fixture 4 lower whisker')
    call check_close(whisk%whisker_high, 5.0_real64, 1.0e-12_real64, &
                     'whisker fixture 4 upper whisker')
    call check_int(whisk%flier_count, 0, 'whisker fixture 4 flier count')

    call compute_whisker([7.0_real64], whisk)
    call check_close(whisk%q1, 7.0_real64, 1.0e-12_real64, &
                     'whisker fixture 5 q1')
    call check_close(whisk%median, 7.0_real64, 1.0e-12_real64, &
                     'whisker fixture 5 median')
    call check_close(whisk%q3, 7.0_real64, 1.0e-12_real64, &
                     'whisker fixture 5 q3')
    call check_close(whisk%whisker_low, 7.0_real64, 1.0e-12_real64, &
                     'whisker fixture 5 lower whisker')
    call check_close(whisk%whisker_high, 7.0_real64, 1.0e-12_real64, &
                     'whisker fixture 5 upper whisker')
    call check_int(whisk%flier_count, 0, 'whisker fixture 5 flier count')

    call compute_whisker([-5.0_real64, -4.0_real64, -3.0_real64], whisk)
    call check_close(whisk%q1, -4.5_real64, 1.0e-12_real64, &
                     'whisker fixture 6 q1')
    call check_close(whisk%median, -4.0_real64, 1.0e-12_real64, &
                     'whisker fixture 6 median')
    call check_close(whisk%q3, -3.5_real64, 1.0e-12_real64, &
                     'whisker fixture 6 q3')
    call check_close(whisk%iqr, 1.0_real64, 1.0e-12_real64, &
                     'whisker fixture 6 iqr')
    call check_close(whisk%lower_fence, -6.0_real64, 1.0e-12_real64, &
                     'whisker fixture 6 lower fence')
    call check_close(whisk%upper_fence, -2.0_real64, 1.0e-12_real64, &
                     'whisker fixture 6 upper fence')
    call check_close(whisk%whisker_low, -5.0_real64, 1.0e-12_real64, &
                     'whisker fixture 6 lower whisker')
    call check_close(whisk%whisker_high, -3.0_real64, 1.0e-12_real64, &
                     'whisker fixture 6 upper whisker')
    call check_int(whisk%flier_count, 0, 'whisker fixture 6 flier count')
  end subroutine test_whisker_stats

  subroutine test_median_order()
    integer, allocatable :: order(:)

    call stable_median_order([3.0_real64, 1.0_real64, 2.0_real64], order)
    call check_int(size(order), 3, 'median order ascending count')
    call check_int(order(1), 2, 'median order ascending first')
    call check_int(order(2), 3, 'median order ascending second')
    call check_int(order(3), 1, 'median order ascending third')

    call stable_median_order([2.0_real64, 1.0_real64, 2.0_real64, &
                               1.0_real64, 3.0_real64], order)
    call check_int(size(order), 5, 'median order ties count')
    call check_int(order(1), 2, 'median order ties first')
    call check_int(order(2), 4, 'median order ties second')
    call check_int(order(3), 1, 'median order ties third')
    call check_int(order(4), 3, 'median order ties fourth')
    call check_int(order(5), 5, 'median order ties fifth')

    call stable_median_order([7.0_real64], order)
    call check_int(size(order), 1, 'median order single count')
    call check_int(order(1), 1, 'median order single first')

    call stable_median_order([4.0_real64, 4.0_real64, 4.0_real64], order)
    call check_int(size(order), 3, 'median order all equal count')
    call check_int(order(1), 1, 'median order all equal first')
    call check_int(order(2), 2, 'median order all equal second')
    call check_int(order(3), 3, 'median order all equal third')
  end subroutine test_median_order

  subroutine test_percentiles()
    type(percentiles_t) :: percentiles
    real(real64) :: empty(0)

    call compute_percentiles(empty, percentiles)
    call check_int(percentiles%sample_count, 0, 'percentiles empty count')
    call check_close(percentiles%p05, 0.0_real64, 1.0e-12_real64, &
                     'percentiles empty p05')
    call check_close(percentiles%p25, 0.0_real64, 1.0e-12_real64, &
                     'percentiles empty p25')
    call check_close(percentiles%p75, 0.0_real64, 1.0e-12_real64, &
                     'percentiles empty p75')
    call check_close(percentiles%p95, 0.0_real64, 1.0e-12_real64, &
                     'percentiles empty p95')
    call check_close(percentiles%iqr, 0.0_real64, 1.0e-12_real64, &
                     'percentiles empty iqr')

    call compute_percentiles([5.0_real64], percentiles)
    call check_int(percentiles%sample_count, 1, 'percentiles single count')
    call check_close(percentiles%p05, 5.0_real64, 1.0e-12_real64, &
                     'percentiles single p05')
    call check_close(percentiles%p25, 5.0_real64, 1.0e-12_real64, &
                     'percentiles single p25')
    call check_close(percentiles%p75, 5.0_real64, 1.0e-12_real64, &
                     'percentiles single p75')
    call check_close(percentiles%p95, 5.0_real64, 1.0e-12_real64, &
                     'percentiles single p95')
    call check_close(percentiles%iqr, 0.0_real64, 1.0e-12_real64, &
                     'percentiles single iqr')

    call compute_percentiles([1.0_real64, 2.0_real64], percentiles)
    call check_int(percentiles%sample_count, 2, 'percentiles two count')
    call check_close(percentiles%p05, 1.05_real64, 1.0e-12_real64, &
                     'percentiles two p05')
    call check_close(percentiles%p25, 1.25_real64, 1.0e-12_real64, &
                     'percentiles two p25')
    call check_close(percentiles%p75, 1.75_real64, 1.0e-12_real64, &
                     'percentiles two p75')
    call check_close(percentiles%p95, 1.95_real64, 1.0e-12_real64, &
                     'percentiles two p95')
    call check_close(percentiles%iqr, 0.5_real64, 1.0e-12_real64, &
                     'percentiles two iqr')

    call compute_percentiles([1.0_real64, 2.0_real64, 3.0_real64, &
                              4.0_real64], percentiles)
    call check_int(percentiles%sample_count, 4, 'percentiles four count')
    call check_close(percentiles%p05, 1.15_real64, 1.0e-12_real64, &
                     'percentiles four p05')
    call check_close(percentiles%p25, 1.75_real64, 1.0e-12_real64, &
                     'percentiles four p25')
    call check_close(percentiles%p75, 3.25_real64, 1.0e-12_real64, &
                     'percentiles four p75')
    call check_close(percentiles%p95, 3.85_real64, 1.0e-12_real64, &
                     'percentiles four p95')
    call check_close(percentiles%iqr, 1.5_real64, 1.0e-12_real64, &
                     'percentiles four iqr')

    call compute_percentiles([1.0_real64, 2.0_real64, 3.0_real64, &
                              4.0_real64, 5.0_real64], percentiles)
    call check_int(percentiles%sample_count, 5, 'percentiles five count')
    call check_close(percentiles%p05, 1.2_real64, 1.0e-12_real64, &
                     'percentiles five p05 type7')
    call check_close(percentiles%p25, 2.0_real64, 1.0e-12_real64, &
                     'percentiles five p25 type7')
    call check_close(percentiles%p75, 4.0_real64, 1.0e-12_real64, &
                     'percentiles five p75 type7')
    call check_close(percentiles%p95, 4.8_real64, 1.0e-12_real64, &
                     'percentiles five p95 type7')
    call check_close(percentiles%iqr, 2.0_real64, 1.0e-12_real64, &
                     'percentiles five iqr')

    call compute_percentiles([5.0_real64, 1.0_real64, 4.0_real64, &
                              2.0_real64, 3.0_real64], percentiles)
    call check_close(percentiles%p05, 1.2_real64, 1.0e-12_real64, &
                     'percentiles unsorted p05')
    call check_close(percentiles%p25, 2.0_real64, 1.0e-12_real64, &
                     'percentiles unsorted p25')
    call check_close(percentiles%p75, 4.0_real64, 1.0e-12_real64, &
                     'percentiles unsorted p75')
    call check_close(percentiles%p95, 4.8_real64, 1.0e-12_real64, &
                     'percentiles unsorted p95')
    call check_close(percentiles%iqr, 2.0_real64, 1.0e-12_real64, &
                     'percentiles unsorted iqr')

    call compute_percentiles([2.0_real64, 2.0_real64, 2.0_real64, &
                              2.0_real64], percentiles)
    call check_close(percentiles%p05, 2.0_real64, 1.0e-12_real64, &
                     'percentiles all equal p05')
    call check_close(percentiles%p25, 2.0_real64, 1.0e-12_real64, &
                     'percentiles all equal p25')
    call check_close(percentiles%p75, 2.0_real64, 1.0e-12_real64, &
                     'percentiles all equal p75')
    call check_close(percentiles%p95, 2.0_real64, 1.0e-12_real64, &
                     'percentiles all equal p95')
    call check_close(percentiles%iqr, 0.0_real64, 1.0e-12_real64, &
                     'percentiles all equal iqr')

    call compute_percentiles([1.0_real64, 1.0_real64, 2.0_real64, &
                              2.0_real64], percentiles)
    call check_close(percentiles%p05, 1.0_real64, 1.0e-12_real64, &
                     'percentiles ties p05')
    call check_close(percentiles%p25, 1.0_real64, 1.0e-12_real64, &
                     'percentiles ties p25')
    call check_close(percentiles%p75, 2.0_real64, 1.0e-12_real64, &
                     'percentiles ties p75')
    call check_close(percentiles%p95, 2.0_real64, 1.0e-12_real64, &
                     'percentiles ties p95')
    call check_close(percentiles%iqr, 1.0_real64, 1.0e-12_real64, &
                     'percentiles ties iqr')

    call compute_percentiles([-100.0_real64, -10.0_real64, 0.0_real64, &
                              10.0_real64, 100.0_real64], percentiles)
    call check_close(percentiles%p05, -82.0_real64, 1.0e-12_real64, &
                     'percentiles negative p05')
    call check_close(percentiles%p25, -10.0_real64, 1.0e-12_real64, &
                     'percentiles negative p25')
    call check_close(percentiles%p75, 10.0_real64, 1.0e-12_real64, &
                     'percentiles negative p75')
    call check_close(percentiles%p95, 82.0_real64, 1.0e-12_real64, &
                     'percentiles negative p95')
    call check_close(percentiles%iqr, 20.0_real64, 1.0e-12_real64, &
                     'percentiles negative iqr')

    call compute_percentiles([1.0e12_real64, 2.0e12_real64, &
                              3.0e12_real64, 4.0e12_real64, &
                              5.0e12_real64], percentiles)
    call check_rel(percentiles%p05, 1.2e12_real64, 1.0e-12_real64, &
                   'percentiles large p05')
    call check_rel(percentiles%p25, 2.0e12_real64, 1.0e-12_real64, &
                   'percentiles large p25')
    call check_rel(percentiles%p75, 4.0e12_real64, 1.0e-12_real64, &
                   'percentiles large p75')
    call check_rel(percentiles%p95, 4.8e12_real64, 1.0e-12_real64, &
                   'percentiles large p95')
    call check_rel(percentiles%iqr, 2.0e12_real64, 1.0e-12_real64, &
                   'percentiles large iqr')
  end subroutine test_percentiles

  subroutine test_whisker_render()
    type(whisker_t) :: whisk
    type(command_whisker_t) :: items(2)
    character(len=:), allocatable :: text, svg, expected, replacement
    real(real64), allocatable :: many(:)
    character(len=1), parameter :: nl = achar(10)
    integer :: i

    replacement = char(239) // char(191) // char(189)
    call compute_whisker([1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64, &
                          5.0_real64], whisk)
    text = render_terminal_whisker(1, whisk)
    expected = &
         '  Whisker for Command 1 (samples=5):' // nl // &
         '    min=1.000000E+000 q1=2.000000E+000 median=3.000000E+000' // nl // &
         '    q3=4.000000E+000 max=5.000000E+000' // nl // &
         '    lower_whisker=1.000000E+000 upper_whisker=5.000000E+000' // nl // &
         '    iqr=2.000000E+000' // nl // &
         '    fliers=0 none' // nl // &
         '    plot [<------========|========------->]'
    call check_text(text, expected, 'terminal whisker exact layout')
    call check_true(all_ascii(text), 'terminal whisker is ASCII only')
    call check_true(max_line_length(text) <= 80, &
                    'terminal whisker lines at most 80 columns')
    call check_text(render_terminal_whisker(1, whisk), text, &
                    'terminal whisker deterministic')

    call compute_whisker([1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64, &
                          100.0_real64], whisk)
    text = render_terminal_whisker(2, whisk)
    expected = &
         '  Whisker for Command 2 (samples=5):' // nl // &
         '    min=1.000000E+000 q1=2.000000E+000 median=3.000000E+000' // nl // &
         '    q3=4.000000E+000 max=1.000000E+002' // nl // &
         '    lower_whisker=1.000000E+000 upper_whisker=4.000000E+000' // nl // &
         '    iqr=2.000000E+000' // nl // &
         '    fliers=1 1.000000E+002' // nl // &
         '    plot [|..............................x]'
    call check_text(text, expected, 'terminal whisker flier layout')
    call check_true(all_ascii(text), 'terminal whisker flier ASCII only')
    call check_true(max_line_length(text) <= 80, &
                    'terminal whisker flier lines at most 80 columns')

    call compute_whisker([5.0_real64, 5.0_real64], whisk)
    text = render_terminal_whisker(3, whisk)
    call check_true(index(text, '    plot [|...............................]') > 0, &
                    'terminal whisker all-equal median precedence')
    call check_true(index(text, '    fliers=0 none') > 0, &
                    'terminal whisker all-equal no fliers')

    whisk = whisker_t()
    whisk%sample_count = 2
    whisk%minimum = 0.0_real64
    whisk%maximum = 31.0_real64
    whisk%q1 = 10.0_real64
    whisk%median = 15.0_real64
    whisk%q3 = 20.0_real64
    whisk%iqr = 10.0_real64
    whisk%lower_fence = -5.0_real64
    whisk%upper_fence = 35.0_real64
    whisk%whisker_low = 0.0_real64
    whisk%whisker_high = 31.0_real64
    whisk%flier_count = 1
    allocate(whisk%fliers(1))
    whisk%fliers(1) = 0.0_real64
    text = render_terminal_whisker(4, whisk)
    call check_true(index(text, &
         '    plot [x---------=====|=====---------->]') > 0, &
         'terminal whisker flier beats whisker endpoint on collision')

    allocate(many(40))
    many(1:32) = 1.0_real64
    do i = 1, 8
       many(32 + i) = 100.0_real64 + real(i - 1, real64)
    end do
    call compute_whisker(many, whisk)
    call check_int(whisk%flier_count, 8, 'whisker many flier count')
    call check_close(whisk%fliers(1), 100.0_real64, 1.0e-12_real64, &
                     'whisker many first flier')
    call check_close(whisk%fliers(8), 107.0_real64, 1.0e-12_real64, &
                     'whisker many last flier')
    text = render_terminal_whisker(5, whisk)
    call check_true(index(text, '    fliers=8 1.000000E+002') > 0, &
                    'terminal whisker many fliers start')
    call check_true(index(text, '      1.040000E+002') > 0, &
                    'terminal whisker many fliers wrap')
    call check_true(all_ascii(text), &
                    'terminal whisker many fliers ASCII only')
    call check_true(max_line_length(text) <= 80, &
                    'terminal whisker many fliers lines at most 80 columns')

    items(1)%command = 'a & <b> "c" ''d''' // achar(1)
    call compute_whisker([1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64, &
                          5.0_real64], items(1)%whisk)
    items(2)%command = 'plain'
    call compute_whisker([10.0_real64, 20.0_real64, 30.0_real64, &
                          40.0_real64, 100.0_real64], items(2)%whisk)
    svg = render_svg_whisker('time & <metric>', items)
    call check_true(index(svg, '<?xml version="1.0" encoding="UTF-8"?>') == 1, &
                    'whisker svg xml declaration')
    call check_true(index(svg, '<svg xmlns="http://www.w3.org/2000/svg"') > 0, &
                    'whisker svg namespace')
    call check_true(index(svg, 'width="800" height="550" viewBox="0 0 800 550"') > 0, &
                    'whisker svg dimensions')
    call check_true(index(svg, &
         '<title>hyperfart-plot whisker: time &amp; &lt;metric&gt;</title>') > 0, &
         'whisker svg title')
    call check_true(index(svg, &
         'a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;' // replacement) > 0, &
         'whisker svg escaped command with replacement')
    call check_true(index(svg, 'Metric: time &amp; &lt;metric&gt;') > 0, &
                    'whisker svg escaped metric')
    call check_int(count_substring(svg, '<g>'), 2, &
                   'whisker svg two command panels')
    call check_int(count_substring(svg, '<line '), 8, &
                   'whisker svg line count with collapsed stems')
    call check_int(count_substring(svg, '<circle '), 1, &
                   'whisker svg flier circles')
    call check_int(count_substring(svg, '<rect '), 3, &
                   'whisker svg background and box rects')
    call check_true(index(svg, &
         '<text x="40" y="116" font-size="10" fill="#333333">' // &
         'samples=5 fliers=0 shared scale</text>') > 0, &
         'whisker svg panel 1 metadata')
    call check_true(index(svg, &
         '<text x="40" y="356" font-size="10" fill="#333333">' // &
         'samples=5 fliers=1 shared scale</text>') > 0, &
         'whisker svg panel 2 metadata')
    call check_true(index(svg, &
         '<text x="40" y="134" font-size="10" fill="#333333">' // &
         'Whiskers equal quartiles; stems omitted</text>') > 0, &
         'whisker svg panel 1 both-stems annotation')
    call check_true(index(svg, &
         '<text x="40" y="374" font-size="10" fill="#333333">' // &
         'Upper whisker equals quartile; stem omitted</text>') > 0, &
         'whisker svg panel 2 upper-stem annotation')
    call check_true(index(svg, 'min=') == 0, 'whisker svg no min metadata')
    call check_true(index(svg, 'q1=') == 0, 'whisker svg no q1 metadata')
    call check_true(index(svg, 'median=') == 0, 'whisker svg no median metadata')
    call check_true(index(svg, 'q3=') == 0, 'whisker svg no q3 metadata')
    call check_true(index(svg, 'max=') == 0, 'whisker svg no max metadata')
    call check_true(index(svg, 'lower_whisker=') == 0, &
                    'whisker svg no lower whisker metadata')
    call check_true(index(svg, 'upper_whisker=') == 0, &
                    'whisker svg no upper whisker metadata')
    call check_true(index(svg, 'iqr=') == 0, 'whisker svg no iqr metadata')
    call check_true(index(svg, 'flier_values=') == 0, &
                    'whisker svg no flier values metadata')
    call check_true(index(svg, &
         '<line x1="48" y1="250" x2="760" y2="250" stroke="#333333" stroke-width="1"/>') > 0, &
         'whisker svg panel 1 baseline')
    call check_true(index(svg, &
         '<line x1="48" y1="150" x2="48" y2="250" stroke="#333333" stroke-width="1"/>') > 0, &
         'whisker svg panel 1 value axis')
    call check_true(index(svg, &
         '<text x="42" y="253" font-size="10" fill="#000000" text-anchor="end">1</text>') > 0, &
         'whisker svg lower endpoint value tick')
    call check_true(index(svg, &
         '<text x="42" y="153" font-size="10" fill="#000000" text-anchor="end">100</text>') > 0, &
         'whisker svg upper endpoint value tick')
    call check_true(index(svg, &
         '<text x="42" y="228" font-size="10" fill="#000000" text-anchor="end">25.75</text>') > 0, &
         'whisker svg mapped value tick')
    call check_int(count_substring(svg, '>1</text>'), 2, &
                   'whisker svg shared lower endpoint ticks')
    call check_int(count_substring(svg, '>100</text>'), 2, &
                   'whisker svg shared upper endpoint ticks')
    call check_true(index(svg, &
         '<rect x="368" y="242" width="64" height="8" ' // &
         'fill="#4c72b0" stroke="#333333" stroke-width="1"/>') > 0, &
         'whisker svg shared scale panel 1 box geometry')
    call check_true(index(svg, &
         '<line x1="368" y1="248" x2="432" y2="248" stroke="#000000" stroke-width="2"/>') > 0, &
         'whisker svg panel 1 median at true y')
    call check_true(index(svg, &
         '<rect x="368" y="451" width="64" height="20" ' // &
         'fill="#4c72b0" stroke="#333333" stroke-width="1"/>') > 0, &
         'whisker svg shared scale panel 2 box')
    call check_true(index(svg, &
         '<line x1="368" y1="461" x2="432" y2="461" stroke="#000000" stroke-width="2"/>') > 0, &
         'whisker svg panel 2 median')
    call check_true(index(svg, &
         '<circle cx="448" cy="390" r="3" fill="#dd8452"/>') > 0, &
         'whisker svg panel 2 flier coordinate outside box')
    call check_true(index(svg, &
         '<line x1="400" y1="471" x2="400" y2="481" ' // &
         'stroke="#666666" stroke-width="1"/>') > 0, &
         'whisker svg panel 2 visible lower whisker stem')
    call check_true(index(svg, &
         '<line x1="384" y1="481" x2="416" y2="481" ' // &
         'stroke="#333333" stroke-width="2"/>') > 0, &
         'whisker svg panel 2 visible lower cap span and width')
    call check_true(index(svg, 'x1="300"') == 0, &
                    'whisker svg no wide cap at x 300')
    call check_true(index(svg, 'x2="500"') == 0, &
                    'whisker svg no wide cap at x 500')
    call check_true(index(svg, 'width="160"') == 0, &
                    'whisker svg no wide box')
    call check_true(index(svg, '<rect x="368" y="242"') < &
         index(svg, '<line x1="368" y1="248" x2="432" y2="248"') .and. &
         index(svg, '<line x1="368" y1="248" x2="432" y2="248"') < &
         index(svg, '<rect x="368" y="451"') .and. &
         index(svg, '<rect x="368" y="451"') < &
         index(svg, '<line x1="400" y1="471" x2="400" y2="481"') .and. &
         index(svg, '<line x1="400" y1="471" x2="400" y2="481"') < &
         index(svg, '<line x1="384" y1="481" x2="416" y2="481"') .and. &
         index(svg, '<line x1="384" y1="481" x2="416" y2="481"') < &
         index(svg, '<line x1="368" y1="461" x2="432" y2="461"') .and. &
         index(svg, '<line x1="368" y1="461" x2="432" y2="461"') < &
         index(svg, '<circle cx="448" cy="390" r="3" fill="#dd8452"/>'), &
         'whisker svg box then whiskers then caps then median then fliers')
    call check_true(index(svg, '<script') == 0, 'whisker svg no script')
    call check_true(index(svg, 'xlink') == 0, 'whisker svg no xlink')
    call check_true(index(svg, '<image') == 0, 'whisker svg no image')
    call check_true(index(svg, '@import') == 0, 'whisker svg no css import')
    call check_true(index(svg, 'url(') == 0, 'whisker svg no css url')
    call check_true(index(svg, 'font-family') == 0, &
                    'whisker svg no font reference')
    call check_true(index(svg, achar(1)) == 0, &
                    'whisker svg no raw control byte')
    call check_true(svg(len(svg):len(svg)) == nl, &
                    'whisker svg ends with newline')
    call check_text(render_svg_whisker('time & <metric>', items), svg, &
                    'whisker svg deterministic')

    items(1)%command = 'equal'
    call compute_whisker([5.0_real64, 5.0_real64], items(1)%whisk)
    svg = render_svg_whisker('m', items(1:1))
    call check_true(index(svg, 'width="800" height="310" viewBox="0 0 800 310"') > 0, &
                    'whisker svg all-equal dimensions')
    call check_true(index(svg, &
         '<text x="34" y="203" font-size="10" fill="#000000" text-anchor="end">5</text>') > 0, &
         'whisker svg all-equal single midpoint tick')
    call check_true(index(svg, &
         '<line x1="40" y1="150" x2="40" y2="250" stroke="#333333" stroke-width="1"/>') > 0, &
         'whisker svg all-equal value axis')
    call check_true(index(svg, &
         '<rect x="368" y="196" width="64" height="8" ' // &
         'fill="#4c72b0" stroke="#333333" stroke-width="1"/>') > 0, &
         'whisker svg all-equal minimum box centered on midpoint')
    call check_true(index(svg, &
         '<line x1="368" y1="200" x2="432" y2="200" stroke="#000000" stroke-width="2"/>') > 0, &
         'whisker svg all-equal midpoint median')
    call check_true(index(svg, &
         '<text x="40" y="134" font-size="10" fill="#333333">' // &
         'Whiskers equal quartiles; stems omitted</text>') > 0, &
         'whisker svg all-equal stem annotation')
    call check_int(count_substring(svg, '<circle '), 0, &
                   'whisker svg all-equal no fliers')
    call check_int(count_substring(svg, '<line '), 3, &
                   'whisker svg all-equal line count')
    call check_int(count_substring(svg, '<rect '), 2, &
                   'whisker svg all-equal rect count')
  end subroutine test_whisker_render



  subroutine test_whisker_svg_layout()
    type(command_whisker_t) :: items(2)
    character(len=:), allocatable :: svg
    character(len=1), parameter :: nl = achar(10)

    items(1)%command = 'a'
    call compute_whisker([1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64, &
                          5.0_real64], items(1)%whisk)
    items(2)%command = 'b'
    call compute_whisker([10.0_real64, 20.0_real64, 30.0_real64, &
                          40.0_real64, 100.0_real64], items(2)%whisk)

    svg = render_svg_whisker('time_wall_clock', items)
    call check_int(count_substring(svg, '>1 s</text>'), 2, &
                   'whisker svg time unit lower tick')
    call check_int(count_substring(svg, '>100 s</text>'), 2, &
                   'whisker svg time unit upper tick')
    call check_true(index(svg, &
         '<text x="54" y="153" font-size="10" fill="#000000" text-anchor="end">100 s</text>') > 0, &
         'whisker svg time tick mapped position')
    call check_true(index(svg, ' ms</text>') == 0, &
                    'whisker svg non-sub-second time stays in s')
    call check_int(count_substring(svg, ' shared scale</text>'), 2, &
                   'whisker svg shared scale metadata on each panel')

    svg = render_svg_whisker('memory_peak_resident', items)
    call check_true(index(svg, '>100 B</text>') > 0, &
                    'whisker svg raw memory unit B tick')
    call check_true(index(svg, ' ms</text>') == 0, &
                    'whisker svg raw memory unit stays B')

    svg = render_svg_whisker('Peak resident memory [MiB]', items)
    call check_true(index(svg, &
         '<text x="66" y="153" font-size="10" fill="#000000" text-anchor="end">100 MiB</text>') > 0, &
         'whisker svg bracketed MiB unit tick')
    call check_true(index(svg, '>25.75 MiB</text>') > 0, &
                    'whisker svg MiB interior tick')
    call check_true(index(svg, ' ms</text>') == 0, &
                    'whisker svg bracketed MiB unit stays MiB')

    svg = render_svg_whisker('Wall-clock time [s]', items)
    call check_true(index(svg, '>100 s</text>') > 0, &
                    'whisker svg bracketed reference time unit tick')

    svg = render_svg_whisker('CPU cycles', items)
    call check_int(count_substring(svg, '>100</text>'), 2, &
                   'whisker svg counter metric no suffix')
    call check_true(index(svg, '>100 s</text>') == 0, &
                    'whisker svg counter metric no time suffix')
    call check_true(index(svg, ' ms</text>') == 0, &
                    'whisker svg counter metric no ms suffix')

    svg = render_svg_whisker('units [<&>]', items(1:1))
    call check_true(index(svg, '1 &lt;&amp;&gt;</text>') > 0, &
                    'whisker svg tick label XML escaping')

    items(1)%command = 'milliseconds'
    call compute_whisker([0.05094117298722267_real64, &
                          0.10142949712462723_real64], items(1)%whisk)
    svg = render_svg_whisker('time_wall_clock', items(1:1))
    call check_true(index(svg, '>50.9 ms</text>') > 0, &
                    'whisker svg sub-second lower tick in ms')
    call check_true(index(svg, '>63.6 ms</text>') > 0, &
                    'whisker svg sub-second second tick in ms')
    call check_true(index(svg, '>76.2 ms</text>') > 0, &
                    'whisker svg sub-second middle tick in ms')
    call check_true(index(svg, '>88.8 ms</text>') > 0, &
                    'whisker svg sub-second fourth tick in ms')
    call check_true(index(svg, '>101.4 ms</text>') > 0, &
                    'whisker svg sub-second upper tick in ms')
    call check_true(index(svg, '>0.0509 s</text>') == 0, &
                    'whisker svg demo fixture no four-decimal seconds tick')
    call check_true(index(svg, 'samples=2 fliers=0 shared scale</text>') > 0, &
                    'whisker svg sub-second metadata shared scale')

    items(1)%command = 'milliseconds equal'
    call compute_whisker([0.05_real64, 0.05_real64], items(1)%whisk)
    svg = render_svg_whisker('time_wall_clock', items(1:1))
    call check_true(index(svg, '>50 ms</text>') > 0, &
                    'whisker svg zero span sub-second midpoint tick in ms')
    call check_int(count_substring(svg, 'text-anchor="end"'), 1, &
                   'whisker svg zero span sub-second single tick')

    items(1)%command = 'tight'
    call compute_whisker([0.0_real64, 50.0_real64, 50.0_real64, &
                          50.0_real64, 100.0_real64], items(1)%whisk)
    svg = render_svg_whisker('time_wall_clock', items(1:1))
    call check_true(index(svg, 'width="800" height="310" viewBox="0 0 800 310"') > 0, &
                    'whisker svg tight dimensions')
    call check_true(index(svg, &
         '<rect x="368" y="196" width="64" height="8" ' // &
         'fill="#4c72b0" stroke="#333333" stroke-width="1"/>') > 0, &
         'whisker svg tight IQR minimum box height')
    call check_true(index(svg, &
         '<line x1="368" y1="200" x2="432" y2="200" stroke="#000000" stroke-width="2"/>') > 0, &
         'whisker svg tight IQR median true y')
    call check_true(index(svg, &
         '<circle cx="448" cy="250" r="3" fill="#dd8452"/>') > 0, &
         'whisker svg tight first flier position outside box')
    call check_true(index(svg, &
         '<circle cx="458" cy="150" r="3" fill="#dd8452"/>') > 0, &
         'whisker svg tight second flier offset')
    call check_true(index(svg, &
         '<text x="40" y="116" font-size="10" fill="#333333">' // &
         'samples=5 fliers=2 shared scale</text>') > 0, &
         'whisker svg tight metadata counts')
    call check_true(index(svg, &
         '<text x="40" y="134" font-size="10" fill="#333333">' // &
         'Whiskers equal quartiles; stems omitted</text>') > 0, &
         'whisker svg tight both-stems annotation')
    call check_true(index(svg, 'stroke="#666666"') == 0, &
                    'whisker svg tight no collapsed whisker stems')
    call check_true(index(svg, 'x1="384"') == 0, &
                    'whisker svg tight no collapsed caps')
    call check_int(count_substring(svg, '<line '), 3, &
                   'whisker svg tight line count')
    call check_true(index(svg, 'flier_values=') == 0, &
                    'whisker svg tight no flier values')

    items(1)%command = 'bottom'
    call compute_whisker([0.0_real64, 0.0_real64, 0.0_real64, 0.0_real64, &
                          100.0_real64], items(1)%whisk)
    svg = render_svg_whisker('time_wall_clock', items(1:1))
    call check_true(index(svg, &
         '<rect x="368" y="242" width="64" height="8" ' // &
         'fill="#4c72b0" stroke="#333333" stroke-width="1"/>') > 0, &
         'whisker svg bottom-clamped minimum box')
    call check_true(index(svg, &
         '<line x1="368" y1="250" x2="432" y2="250" stroke="#000000" stroke-width="2"/>') > 0, &
         'whisker svg bottom-clamped median true y')
    call check_true(index(svg, &
         '<circle cx="448" cy="150" r="3" fill="#dd8452"/>') > 0, &
         'whisker svg bottom-clamped flier outside box')
    call check_true(index(svg, &
         '<text x="40" y="134" font-size="10" fill="#333333">' // &
         'Whiskers equal quartiles; stems omitted</text>') > 0, &
         'whisker svg bottom-clamped annotation')
    call check_true(index(svg, 'x1="384"') == 0, &
                    'whisker svg bottom-clamped no cap lines')

    items(1)%command = 'visible'
    call compute_whisker([0.0_real64, 10.0_real64, 20.0_real64, &
                          30.0_real64, 40.0_real64], items(1)%whisk)
    svg = render_svg_whisker('time_wall_clock', items(1:1))
    call check_true(index(svg, &
         '<rect x="368" y="175" width="64" height="50" ' // &
         'fill="#4c72b0" stroke="#333333" stroke-width="1"/>') > 0, &
         'whisker svg visible-stems box geometry')
    call check_true(index(svg, &
         '<line x1="400" y1="225" x2="400" y2="250" ' // &
         'stroke="#666666" stroke-width="1"/>') > 0, &
         'whisker svg visible lower whisker from box edge')
    call check_true(index(svg, &
         '<line x1="400" y1="175" x2="400" y2="150" ' // &
         'stroke="#666666" stroke-width="1"/>') > 0, &
         'whisker svg visible upper whisker from box edge')
    call check_true(index(svg, &
         '<line x1="384" y1="250" x2="416" y2="250" ' // &
         'stroke="#333333" stroke-width="2"/>') > 0, &
         'whisker svg visible lower cap geometry')
    call check_true(index(svg, &
         '<line x1="384" y1="150" x2="416" y2="150" ' // &
         'stroke="#333333" stroke-width="2"/>') > 0, &
         'whisker svg visible upper cap geometry')
    call check_true(index(svg, &
         '<line x1="368" y1="200" x2="432" y2="200" ' // &
         'stroke="#000000" stroke-width="2"/>') > 0, &
         'whisker svg visible median spans box only')
    call check_true(index(svg, 'stems omitted') == 0, &
                    'whisker svg visible stems no annotation')
    call check_true(index(svg, &
         '<rect x="368" y="175"') < &
         index(svg, '<line x1="400" y1="225" x2="400" y2="250"') .and. &
         index(svg, '<line x1="400" y1="225" x2="400" y2="250"') < &
         index(svg, '<line x1="400" y1="175" x2="400" y2="150"') .and. &
         index(svg, '<line x1="400" y1="175" x2="400" y2="150"') < &
         index(svg, '<line x1="384" y1="250" x2="416" y2="250"') .and. &
         index(svg, '<line x1="384" y1="250" x2="416" y2="250"') < &
         index(svg, '<line x1="384" y1="150" x2="416" y2="150"') .and. &
         index(svg, '<line x1="384" y1="150" x2="416" y2="150"') < &
         index(svg, '<line x1="368" y1="200" x2="432" y2="200"'), &
         'whisker svg box then lower and upper whiskers then caps then median')
    call check_int(count_substring(svg, '<line '), 7, &
                   'whisker svg visible line count')
    call check_int(count_substring(svg, '<rect '), 2, &
                   'whisker svg visible rect count')

    items(1)%command = 'lower omitted'
    call compute_whisker([10.0_real64, 10.0_real64, 10.0_real64, &
                          10.0_real64, 30.0_real64, 40.0_real64, &
                          50.0_real64], items(1)%whisk)
    svg = render_svg_whisker('time_wall_clock', items(1:1))
    call check_true(index(svg, &
         '<text x="40" y="134" font-size="10" fill="#333333">' // &
         'Lower whisker equals quartile; stem omitted</text>') > 0, &
         'whisker svg lower-only collapse annotation')
    call check_true(index(svg, &
         '<line x1="400" y1="188" x2="400" y2="150" ' // &
         'stroke="#666666" stroke-width="1"/>') > 0, &
         'whisker svg lower-only collapse keeps upper stem')
    call check_true(index(svg, &
         '<line x1="384" y1="150" x2="416" y2="150" ' // &
         'stroke="#333333" stroke-width="2"/>') > 0, &
         'whisker svg lower-only collapse keeps upper cap')
    call check_true(index(svg, 'y1="250" x2="400"') == 0 .and. &
         index(svg, '<line x1="384" y1="250"') == 0, &
         'whisker svg lower-only collapse omits lower stem and cap')
    call check_int(count_substring(svg, '<line '), 5, &
                   'whisker svg lower-only collapse line count')

    items(1)%command = 'spread'
    call compute_whisker([0.0_real64, 1.0_real64, 50.0_real64, &
                          50.0_real64, 50.0_real64, 50.0_real64, &
                          50.0_real64, 99.0_real64, 100.0_real64], &
                         items(1)%whisk)
    call check_int(items(1)%whisk%flier_count, 4, &
                   'whisker svg spread flier count')
    svg = render_svg_whisker('time_wall_clock', items(1:1))
    call check_true(index(svg, &
         '<circle cx="448" cy="250" r="3" fill="#dd8452"/>') > 0, &
         'whisker svg flier cx offset 1')
    call check_true(index(svg, &
         '<circle cx="458" cy="249" r="3" fill="#dd8452"/>') > 0, &
         'whisker svg flier cx offset 2')
    call check_true(index(svg, &
         '<circle cx="438" cy="151" r="3" fill="#dd8452"/>') > 0, &
         'whisker svg flier cx offset 3')
    call check_true(index(svg, &
         '<circle cx="448" cy="150" r="3" fill="#dd8452"/>') > 0, &
         'whisker svg flier cx offset 4')
    call check_true(index(svg, &
         'samples=9 fliers=4 shared scale</text>') > 0, &
         'whisker svg spread metadata')

    items(1)%command = 'huge'
    call compute_whisker([1.0e100_real64, 2.0e100_real64], items(1)%whisk)
    svg = render_svg_whisker('time_wall_clock', items(1:1))
    call check_int(count_substring(svg, 'text-anchor="end"'), 0, &
                   'whisker svg huge magnitude drops oversized ticks')
    call check_true(index(svg, &
         '<line x1="300" y1="250" x2="760" y2="250" stroke="#333333" stroke-width="1"/>') > 0, &
         'whisker svg huge magnitude baseline gutter cap')
    call check_true(index(svg, &
         '<line x1="300" y1="150" x2="300" y2="250" stroke="#333333" stroke-width="1"/>') > 0, &
         'whisker svg huge magnitude value axis at gutter cap')

    items(1)%command = 'huge300'
    call compute_whisker([1.0e300_real64, 2.0e300_real64], items(1)%whisk)
    svg = render_svg_whisker('time_wall_clock', items(1:1))
    call check_int(count_substring(svg, 'text-anchor="end"'), 0, &
                   'whisker svg 1e300 drops oversized ticks')
    call check_true(svg(len(svg):len(svg)) == nl, &
                    'whisker svg layout ends with newline')
    call check_text(render_svg_whisker('time_wall_clock', items(1:1)), svg, &
                    'whisker svg layout deterministic')
  end subroutine test_whisker_svg_layout

  subroutine test_labels_render()
    type(histogram_t) :: hist
    type(whisker_t) :: whisk
    type(command_histogram_t) :: hist_items(2)
    type(command_whisker_t) :: whisk_items(2)
    character(len=:), allocatable :: hist_base, whisk_base, labeled_text
    character(len=:), allocatable :: base_svg, svg, html, special_label
    character(len=:), allocatable :: escaped_label, header_plain, header_labeled
    character(len=:), allocatable :: replacement
    character(len=1), parameter :: nl = achar(10)

    replacement = char(239) // char(191) // char(189)

    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64, 3.0_real64], &
                           2, hist)
    hist_base = render_terminal_histogram(1, hist)
    header_plain = '  Histogram for Command 1 (bins=2, samples=4):'
    call check_true(index(hist_base, header_plain // nl) == 1, &
                    'labels absent terminal histogram exact default header')
    call check_text(hist_base, render_terminal_histogram(1, hist), &
                    'labels absent terminal histogram deterministic')
    call check_text(hist_base, render_terminal_histogram(1, hist, .false.), &
                    'labels absent terminal histogram log_count false unchanged')
    call check_int(count_substring(hist_base, nl), 2, &
                   'labels absent terminal histogram line count')
    labeled_text = render_terminal_histogram(1, hist, label='A & <B>')
    header_labeled = &
         '  Histogram for Command 1: A & <B> (bins=2, samples=4):'
    call check_true(index(labeled_text, header_labeled // nl) == 1, &
                    'terminal histogram labeled header raw')
    call check_text(labeled_text(len(header_labeled) + 1:), &
                    hist_base(len(header_plain) + 1:), &
                    'terminal histogram labeled body unchanged')
    call check_int(count_substring(labeled_text, nl), &
                   count_substring(hist_base, nl), &
                   'terminal histogram labeled line count unchanged')
    call check_text(render_terminal_histogram(1, hist, label='A & <B>'), &
                    labeled_text, 'terminal histogram labeled deterministic')
    labeled_text = render_terminal_histogram(2, hist, .true., label='log')
    call check_true(index(labeled_text, &
         '  Histogram for Command 2: log (bins=2, samples=4):' // nl) == 1, &
         'terminal histogram labeled log-count header')
    call check_true(index(labeled_text, 'count=2 |' // repeat('#', 40)) > 0, &
                    'terminal histogram labeled log-count bars unchanged')

    call compute_whisker([1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64, &
                          5.0_real64], whisk)
    whisk_base = render_terminal_whisker(1, whisk)
    header_plain = '  Whisker for Command 1 (samples=5):'
    call check_true(index(whisk_base, header_plain // nl) == 1, &
                    'labels absent terminal whisker exact default header')
    call check_text(whisk_base, render_terminal_whisker(1, whisk), &
                    'labels absent terminal whisker deterministic')
    labeled_text = render_terminal_whisker(1, whisk, label='A & <B>')
    header_labeled = '  Whisker for Command 1: A & <B> (samples=5):'
    call check_true(index(labeled_text, header_labeled // nl) == 1, &
                    'terminal whisker labeled header raw')
    call check_text(labeled_text(len(header_labeled) + 1:), &
                    whisk_base(len(header_plain) + 1:), &
                    'terminal whisker labeled body unchanged')
    call check_int(count_substring(labeled_text, nl), &
                   count_substring(whisk_base, nl), &
                   'terminal whisker labeled line count unchanged')
    call check_text(render_terminal_whisker(1, whisk, label='A & <B>'), &
                    labeled_text, 'terminal whisker labeled deterministic')
    call check_true(index(labeled_text, &
         '    plot [<------========|========------->]') > 0, &
         'terminal whisker labeled plot unchanged')

    special_label = 'a & <b> "c" ' // "'" // 'd' // "'" // achar(1)
    escaped_label = 'a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;' // replacement
    call check_text(render_terminal_histogram(1, hist, label=special_label), &
                    render_terminal_histogram(1, hist, label=special_label), &
                    'terminal histogram special label deterministic')
    hist_items(1)%command = ''
    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64, 3.0_real64], &
                           2, hist_items(1)%hist)
    hist_items(2)%command = 'plain'
    call compute_histogram([5.0_real64, 5.0_real64], 2, hist_items(2)%hist)
    base_svg = render_svg_histogram('m', hist_items)
    call check_true(index(base_svg, 'Command 1: </text>') > 0, &
                    'default histogram svg empty command text unchanged')
    call check_text(base_svg, render_svg_histogram('m', hist_items), &
                    'default histogram svg deterministic')
    hist_items(1)%command = special_label
    svg = render_svg_histogram('m', hist_items)
    call check_true(index(svg, 'Command 1: ' // escaped_label // '</text>') > 0, &
                    'labeled histogram svg escapes and filters label')
    call check_true(index(svg, achar(1)) == 0, &
                    'labeled histogram svg no raw control byte')
    call check_text(render_svg_histogram('m', hist_items), svg, &
                    'labeled histogram svg deterministic')
    call check_true(index(svg, 'Command 2: plain</text>') > 0, &
                    'labeled histogram svg second panel plain')
    html = render_html_document('m', svg)
    call check_true(index(html, 'Command 1: ' // escaped_label // '</text>') > 0, &
                    'labeled histogram html embeds escaped label')
    call check_true(index(html, achar(1)) == 0, &
                    'labeled histogram html no raw control byte')

    whisk_items(1)%command = ''
    call compute_whisker([1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64, &
                          5.0_real64], whisk_items(1)%whisk)
    whisk_items(2)%command = 'plain'
    call compute_whisker([10.0_real64, 20.0_real64, 30.0_real64, &
                          40.0_real64, 100.0_real64], whisk_items(2)%whisk)
    base_svg = render_svg_whisker('m', whisk_items)
    call check_true(index(base_svg, 'Command 1: </text>') > 0, &
                    'default whisker svg empty command text unchanged')
    call check_text(base_svg, render_svg_whisker('m', whisk_items), &
                    'default whisker svg deterministic')
    whisk_items(1)%command = special_label
    svg = render_svg_whisker('m', whisk_items)
    call check_true(index(svg, 'Command 1: ' // escaped_label // '</text>') > 0, &
                    'labeled whisker svg escapes and filters label')
    call check_true(index(svg, achar(1)) == 0, &
                    'labeled whisker svg no raw control byte')
    call check_text(render_svg_whisker('m', whisk_items), svg, &
                    'labeled whisker svg deterministic')
    call check_true(index(svg, 'Command 2: plain</text>') > 0, &
                    'labeled whisker svg second panel plain')
    html = render_html_document('m', svg)
    call check_true(index(html, 'Command 1: ' // escaped_label // '</text>') > 0, &
                    'labeled whisker html embeds escaped label')
    call check_true(index(html, achar(1)) == 0, &
                    'labeled whisker html no raw control byte')

    call check_text(render_terminal_whisker(1, whisk, label=special_label), &
         '  Whisker for Command 1: ' // special_label // ' (samples=5):' // &
         nl // whisk_base(index(whisk_base, nl) + 1:), &
         'terminal whisker special label raw')
    call check_text(render_terminal_histogram(1, hist, label=special_label), &
         '  Histogram for Command 1: ' // special_label // &
         ' (bins=2, samples=4):' // nl // &
         hist_base(index(hist_base, nl) + 1:), &
         'terminal histogram special label raw')
  end subroutine test_labels_render

  subroutine test_label_list_parser()
    type(label_item_t), allocatable :: values(:), repeat_values(:)
    character(len=:), allocatable :: duplicate, repeat_duplicate
    integer :: status, duplicate_index, repeat_status, repeat_index

    call split_label_list('A,B', values, status, duplicate_index, duplicate)
    call check_int(status, label_list_ok, 'label list split status')
    call check_int(size(values), 2, 'label list split count')
    call check_text(values(1)%value, 'A', 'label list first value')
    call check_text(values(2)%value, 'B', 'label list second value')
    call check_text(duplicate, '', 'label list no duplicate value')

    call split_label_list('A, B', values, status, duplicate_index, duplicate)
    call check_int(status, label_list_ok, 'label list whitespace status')
    call check_int(size(values), 2, 'label list whitespace count')
    call check_text(values(1)%value, 'A', 'label list whitespace first value')
    call check_text(values(2)%value, ' B', 'label list whitespace preserved')

    call split_label_list('A, A', values, status, duplicate_index, duplicate)
    call check_int(status, label_list_ok, 'label list distinct whitespace status')
    call check_int(size(values), 2, 'label list distinct whitespace count')
    call check_text(values(1)%value, 'A', 'label list distinct whitespace first')
    call check_text(values(2)%value, ' A', 'label list distinct whitespace second')

    call split_label_list('A,A', values, status, duplicate_index, duplicate)
    call check_int(status, label_list_duplicate, 'label list duplicate status')
    call check_int(duplicate_index, 2, 'label list duplicate index')
    call check_text(duplicate, 'A', 'label list duplicate value')

    call split_label_list('', values, status, duplicate_index, duplicate)
    call check_int(status, label_list_empty, 'label list empty token status')

    call split_label_list('A,,B', values, status, duplicate_index, duplicate)
    call check_int(status, label_list_empty_element, &
                   'label list empty middle element status')
    call split_label_list('A,', values, status, duplicate_index, duplicate)
    call check_int(status, label_list_empty_element, &
                   'label list trailing comma status')
    call split_label_list(',A', values, status, duplicate_index, duplicate)
    call check_int(status, label_list_empty_element, &
                   'label list leading comma status')

    call split_label_list('A,B,C', values, status, duplicate_index, duplicate)
    call check_int(status, label_list_ok, 'label list three status')
    call check_int(size(values), 3, 'label list three count')
    call split_label_list('A,B,C', repeat_values, repeat_status, &
                          repeat_index, repeat_duplicate)
    call check_int(repeat_status, status, 'label list deterministic status')
    call check_int(repeat_index, duplicate_index, &
                   'label list deterministic duplicate index')
    call check_text(repeat_duplicate, duplicate, &
                    'label list deterministic duplicate value')
    call check_int(size(repeat_values), size(values), &
                   'label list deterministic count')
    call check_text(repeat_values(1)%value, values(1)%value, &
                    'label list deterministic first')
    call check_text(repeat_values(2)%value, values(2)%value, &
                    'label list deterministic second')
    call check_text(repeat_values(3)%value, values(3)%value, &
                    'label list deterministic third')
  end subroutine test_label_list_parser

  subroutine test_comparison_render()
    type(comparison_data_t) :: data
    character(len=:), allocatable :: text, svg, expected, replacement
    character(len=1), parameter :: nl = achar(10)
    character(len=8) :: commands(2)
    character(len=12) :: paths(2)
    real(real64) :: means(2, 2)
    integer :: i

    replacement = char(239) // char(191) // char(189)
    commands = ['echo one', 'echo two']
    paths = ['/tmp/c1.json', '/tmp/c2.json']
    means = reshape([2.0_real64, 20.0_real64, 4.0_real64, 40.0_real64], &
                    [2, 2])
    call fill_comparison(data, 'time_wall_clock', commands, paths, means)

    call check_int(comparison_bar_width(2.0_real64, 40.0_real64), 2, &
                   'comparison bar width 2 of 40')
    call check_int(comparison_bar_width(4.0_real64, 40.0_real64), 4, &
                   'comparison bar width 4 of 40')
    call check_int(comparison_bar_width(20.0_real64, 40.0_real64), 20, &
                   'comparison bar width 20 of 40')
    call check_int(comparison_bar_width(40.0_real64, 40.0_real64), 40, &
                   'comparison bar width global max')
    call check_int(comparison_bar_width(0.0_real64, 40.0_real64), 0, &
                   'comparison bar width zero mean')
    call check_int(comparison_bar_width(-5.0_real64, 40.0_real64), 0, &
                   'comparison bar width negative mean')
    call check_int(comparison_bar_width(1.0_real64, 1000000.0_real64), 1, &
                   'comparison bar width minimum one')
    call check_int(comparison_bar_width(5.0_real64, 0.0_real64), 0, &
                   'comparison bar width non-positive global max')
    call check_int(comparison_bar_width(-1.0_real64, -1.0_real64), 0, &
                   'comparison bar width negative global max')
    call check_int(comparison_bar_width(41.0_real64, 40.0_real64), 40, &
                   'comparison bar width clamped at 40')

    call check_int(comparison_svg_y(0.0_real64, 0.0_real64, 40.0_real64, &
                                    256), 256, 'comparison svg y zero')
    call check_int(comparison_svg_y(2.0_real64, 0.0_real64, 40.0_real64, &
                                    256), 251, 'comparison svg y positive')
    call check_int(comparison_svg_y(-3.0_real64, -3.0_real64, 3.0_real64, &
                                    256), 256, 'comparison svg y negative min')
    call check_int(comparison_svg_y(0.0_real64, -3.0_real64, 3.0_real64, &
                                    256), 156, 'comparison svg y zero in signed')
    call check_int(comparison_svg_y(1.0_real64, 0.0_real64, 0.0_real64, &
                                    256), 256, 'comparison svg y zero span')

    text = render_terminal_comparison(data)
    expected = &
         'Comparison (metric: time_wall_clock):' // nl // &
         '  Command 1: echo one' // nl // &
         '    /tmp/c1.json  2.0000000000000000E+000 |##......................................' // nl // &
         '    /tmp/c2.json  4.0000000000000000E+000 |####....................................' // nl // &
         '  Command 2: echo two' // nl // &
         '    /tmp/c1.json  2.0000000000000000E+001 |####################....................' // nl // &
         '    /tmp/c2.json  4.0000000000000000E+001 |########################################'
    call check_text(text, expected, 'terminal comparison exact layout')
    call check_true(all_ascii(text), 'terminal comparison is ASCII only')
    call check_text(render_terminal_comparison(data), text, &
                    'terminal comparison deterministic')

    svg = render_svg_comparison(data)
    call check_true(index(svg, '<?xml version="1.0" encoding="UTF-8"?>') == 1, &
                    'comparison svg xml declaration')
    call check_true(index(svg, '<svg xmlns="http://www.w3.org/2000/svg"') > 0, &
                    'comparison svg namespace')
    call check_true(index(svg, &
         'width="800" height="530" viewBox="0 0 800 530"') > 0, &
         'comparison svg dimensions')
    call check_true(index(svg, &
         '<title>hyperfart-plot comparison: time_wall_clock</title>') > 0, &
         'comparison svg title')
    call check_true(index(svg, &
         '<rect x="0" y="0" width="800" height="530" fill="#ffffff"/>') > 0, &
         'comparison svg background')
    call check_int(count_substring(svg, '<g>'), 2, &
                   'comparison svg two command panels')
    call check_int(count_substring(svg, '<line '), 4, &
                   'comparison svg axis lines per command')
    call check_int(count_substring(svg, 'fill="#4c72b0"'), 4, &
                   'comparison svg bar count')
    call check_int(count_substring(svg, 'fill="#000000"'), 24, &
                   'comparison svg text count')
    call check_int(count_substring(svg, 'stroke="#333333"'), 4, &
                   'comparison svg axis stroke count')
    call check_true(index(svg, 'Command 1: echo one') > 0, &
                    'comparison svg command 1 text')
    call check_true(index(svg, 'Command 2: echo two') > 0, &
                    'comparison svg command 2 text')
    call check_true(index(svg, 'Metric: time_wall_clock') > 0, &
                    'comparison svg metric label')
    call check_true(index(svg, 'files=2 metric=time_wall_clock') > 0, &
                    'comparison svg subtitle')
    call check_true(index(svg, '1: c1.json') > 0, &
                    'comparison svg basename file mapping 1')
    call check_true(index(svg, '2: c2.json') > 0, &
                    'comparison svg basename file mapping 2')
    call check_true(index(svg, '/tmp/c1.json') == 0, &
                    'comparison svg omits default absolute path')
    call check_true(index(svg, '1: 2 s</text>') > 0, &
                    'comparison svg bar label 1')
    call check_true(index(svg, '2: 40 s</text>') > 0, &
                    'comparison svg bar label 2')
    call check_true(index(svg, &
         '<text x="36" y="259" font-size="10" fill="#000000" ' // &
         'text-anchor="end">0 s</text>') > 0, &
         'comparison svg lower y tick with unit')
    call check_true(index(svg, &
         '<text x="36" y="159" font-size="10" fill="#000000" ' // &
         'text-anchor="end">40 s</text>') > 0, &
         'comparison svg upper y tick with unit')
    call check_true(index(svg, &
         '<text x="221" y="270" font-size="9" fill="#000000" ' // &
         'text-anchor="middle">1: 2 s</text>') > 0, &
         'comparison svg bar label centered under bar')
    call check_true(index(svg, &
         '<rect x="87" y="251" width="269" height="5" fill="#4c72b0"/>') > 0, &
         'comparison svg shared scale panel 1 bar 1')
    call check_true(index(svg, &
         '<rect x="446" y="246" width="269" height="10" fill="#4c72b0"/>') > 0, &
         'comparison svg shared scale panel 1 bar 2')
    call check_true(index(svg, &
         '<rect x="87" y="436" width="269" height="50" fill="#4c72b0"/>') > 0, &
         'comparison svg shared scale panel 2 bar 1')
    call check_true(index(svg, &
         '<rect x="446" y="386" width="269" height="100" fill="#4c72b0"/>') > 0, &
         'comparison svg shared scale panel 2 bar 2')
    call check_true(index(svg, '<rect x="87" y="206"') == 0, &
                    'comparison svg is not per-command scaled')
    call check_true(index(svg, '<script') == 0, 'comparison svg no script')
    call check_true(index(svg, 'xlink') == 0, 'comparison svg no xlink')
    call check_true(index(svg, '<image') == 0, 'comparison svg no image')
    call check_true(index(svg, '@import') == 0, 'comparison svg no css import')
    call check_true(index(svg, 'url(') == 0, 'comparison svg no css url')
    call check_true(index(svg, 'font-family') == 0, &
                    'comparison svg no font reference')
    call check_true(svg(len(svg):len(svg)) == nl, &
                    'comparison svg ends with newline')
    call check_text(render_svg_comparison(data), svg, &
                    'comparison svg deterministic')

    data = comparison_data_t()
    data%metric = 'time & <metric>'
    data%command_count = 1
    data%file_count = 1
    allocate(data%commands(1))
    allocate(data%paths(1))
    allocate(data%svg_paths(1))
    allocate(data%means(1, 1))
    data%commands(1)%text = 'a & <b> "c" ''d''' // achar(1)
    data%paths(1)%text = 'p & <q>' // achar(1)
    data%svg_paths(1)%text = 'p & <q>' // achar(1)
    data%means(1, 1) = 2.0_real64
    data%global_min_mean = 2.0_real64
    data%global_max_mean = 2.0_real64
    svg = render_svg_comparison(data)
    call check_true(index(svg, &
         'a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;' // replacement) > 0, &
         'comparison svg escaped command with replacement')
    call check_true(index(svg, 'Metric: time &amp; &lt;metric&gt;') > 0, &
                    'comparison svg escaped metric')
    call check_true(index(svg, &
         '1: p &amp; &lt;q&gt;' // replacement) > 0, &
         'comparison svg escaped path with replacement')
    call check_true(index(svg, achar(1)) == 0, &
                    'comparison svg no raw control byte')

    data = comparison_data_t()
    data%metric = 'time_wall_clock'
    data%command_count = 1
    data%file_count = 2
    allocate(data%commands(1))
    allocate(data%paths(2))
    allocate(data%svg_paths(2))
    allocate(data%means(1, 2))
    data%commands(1)%text = 'signed'
    data%paths(1)%text = '/tmp/n1.json'
    data%paths(2)%text = '/tmp/z1.json'
    data%svg_paths(1)%text = 'n1.json'
    data%svg_paths(2)%text = 'z1.json'
    data%means(1, 1) = -3.0_real64
    data%means(1, 2) = 0.0_real64
    data%global_min_mean = -3.0_real64
    data%global_max_mean = 0.0_real64
    svg = render_svg_comparison(data)
    call check_true(index(svg, &
         '<rect x="104" y="156" width="262" height="100" fill="#4c72b0"/>') > 0, &
         'comparison svg negative mean rect')
    call check_true(index(svg, &
         '<rect x="454" y="156" width="262" height="0" fill="#4c72b0"/>') > 0, &
         'comparison svg zero mean rect under signed scale')
    call check_true(index(svg, &
         '<text x="54" y="159" font-size="10" fill="#000000" ' // &
         'text-anchor="end">0 s</text>') > 0, &
         'comparison svg signed upper y tick')

    data%means(1, 1) = 0.0_real64
    data%means(1, 2) = 0.0_real64
    data%global_min_mean = 0.0_real64
    data%global_max_mean = 0.0_real64
    svg = render_svg_comparison(data)
    call check_int(count_substring(svg, &
         '<rect x="85" y="256" width="270" height="0" fill="#4c72b0"/>'), 1, &
         'comparison svg zero span bar 1 at baseline')
    call check_int(count_substring(svg, &
         '<rect x="445" y="256" width="270" height="0" fill="#4c72b0"/>'), 1, &
         'comparison svg zero span bar 2 at baseline')
    call check_true(index(svg, &
         '<text x="34" y="259" font-size="10" fill="#000000" ' // &
         'text-anchor="end">0 s</text>') > 0, &
         'comparison svg zero span tick at baseline')
    i = 1
    call check_true(i == 1, 'comparison test completed')
  end subroutine test_comparison_render

  subroutine test_comparison_file_labels_render()
    type(comparison_data_t) :: data
    character(len=:), allocatable :: text, svg, html, inline_svg
    character(len=:), allocatable :: special_name, escaped_name, replacement
    character(len=1), parameter :: nl = achar(10)
    character(len=8) :: commands(2)
    character(len=12) :: paths(2)
    real(real64) :: means(2, 2)

    replacement = char(239) // char(191) // char(189)
    special_name = 'a & <b> "c" ' // "'" // 'd' // "'" // achar(1)
    escaped_name = 'a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;' // replacement
    commands = ['echo one', 'echo two']
    paths = ['/tmp/c1.json', '/tmp/c2.json']
    means = reshape([2.0_real64, 20.0_real64, 4.0_real64, 40.0_real64], &
                    [2, 2])
    call fill_comparison(data, 'time_wall_clock', commands, paths, means)
    data%paths(1)%text = special_name
    data%paths(2)%text = 'candidate'
    data%svg_paths(1)%text = special_name
    data%svg_paths(2)%text = 'candidate'
    text = render_terminal_comparison(data)
    call check_true(index(text, '    ' // special_name // &
         '  2.0000000000000000E+000 |##......................................') > 0, &
         'terminal comparison raw supplied file label')
    call check_true(index(text, &
         '    candidate  4.0000000000000000E+000 |####....................................') > 0, &
         'terminal comparison supplied candidate label')
    call check_text(text, render_terminal_comparison(data), &
                    'terminal comparison supplied labels deterministic')
    svg = render_svg_comparison(data)
    call check_true(index(svg, '1: ' // escaped_name) > 0, &
                    'comparison svg escapes supplied file label')
    call check_true(index(svg, '2: candidate') > 0, &
                    'comparison svg supplied second file label')
    call check_true(index(svg, achar(1)) == 0, &
                    'comparison svg supplied labels no raw control byte')
    call check_true(index(svg, '/tmp/c1.json') == 0, &
                    'comparison svg supplied label replaces path')
    call check_int(count_substring(svg, '<g>'), 2, &
                   'comparison svg supplied labels panel count')
    call check_int(count_substring(svg, '<line '), 4, &
                   'comparison svg supplied labels axis count')
    call check_int(count_substring(svg, 'fill="#4c72b0"'), 4, &
                   'comparison svg supplied labels bar count')
    call check_int(count_substring(svg, 'fill="#000000"'), 24, &
                   'comparison svg supplied labels text count')
    call check_true(index(svg, &
         '<rect x="87" y="251" width="269" height="5" fill="#4c72b0"/>') > 0, &
         'comparison svg supplied labels geometry unchanged')
    call check_true(index(svg, 'Command 1: echo one') > 0, &
                    'comparison svg supplied labels command unchanged')
    call check_true(index(svg, 'files=2 metric=time_wall_clock') > 0, &
                    'comparison svg supplied labels subtitle unchanged')
    call check_text(render_svg_comparison(data), svg, &
                    'comparison svg supplied labels deterministic')
    html = render_html_document('hyperfart-plot comparison: time_wall_clock', &
                                svg)
    inline_svg = svg(index(svg, nl) + 1:)
    call check_true(index(html, inline_svg) > 0, &
                    'comparison html embeds supplied-label svg')
    call check_true(index(html, '1: ' // escaped_name) > 0, &
                    'comparison html embeds escaped supplied label')
    call check_true(index(html, achar(1)) == 0, &
                    'comparison html supplied labels no raw control byte')
  end subroutine test_comparison_file_labels_render

  subroutine test_title_render()
    type(command_histogram_t) :: hist_items(1)
    type(command_progression_t) :: prog_items(1)
    type(command_whisker_t) :: whisk_items(1)
    type(comparison_data_t) :: comp_data
    character(len=:), allocatable :: title, escaped, svg, html, plain_svg
    character(len=1), parameter :: nl = achar(10)
    character(len=8) :: commands(1)
    character(len=12) :: paths(1)
    real(real64) :: means(1, 1)

    escaped = 'a &amp; b &lt; c &gt; d &quot; e &apos; f' // &
              char(239) // char(191) // char(189)
    title = 'a & b < c > d " e '' f' // achar(1)

    hist_items(1)%command = 'cmd'
    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64], 2, &
                            hist_items(1)%hist)
    plain_svg = render_svg_histogram('metric', hist_items)
    call check_true(index(plain_svg, &
         '<title>hyperfart-plot histogram: metric</title>') > 0, &
         'title absent histogram fixed title')
    call check_text(plain_svg, &
         render_svg_histogram('metric', hist_items, &
                              'hyperfart-plot histogram: metric'), &
         'title absent histogram equals fixed title')
    svg = render_svg_histogram('metric', hist_items, title)
    call check_true(index(svg, '<title>' // escaped // '</title>' // nl) > 0, &
                    'title histogram escaped title')
    call check_int(count_substring(svg, '<title>'), 1, &
                   'title histogram single title')
    call check_true(index(svg, 'hyperfart-plot histogram:') == 0, &
                    'title histogram omits fixed prefix')
    call check_true(index(svg, achar(1)) == 0, &
                    'title histogram no raw control byte')
    call check_text(render_svg_histogram('metric', hist_items, title), svg, &
                    'title histogram deterministic')
    html = render_html_document(title, svg)
    call check_true(index(html, &
         '<title>' // escaped // '</title>' // nl) > 0, &
         'title histogram html escaped title')
    call check_true(index(html, '<title>hyperfart-plot histogram:') == 0, &
                    'title histogram html omits fixed title')
    call check_text(render_html_document(title, svg), html, &
                    'title histogram html deterministic')

    prog_items(1)%command = 'cmd'
    call build_progression(prog_items(1)%prog, &
                           [1.0_real64, 2.0_real64], 1, .true.)
    plain_svg = render_svg_progression('metric', prog_items)
    call check_true(index(plain_svg, &
         '<title>hyperfart-plot progression: metric</title>') > 0, &
         'title absent progression fixed title')
    call check_text(plain_svg, &
         render_svg_progression('metric', prog_items, &
                                'hyperfart-plot progression: metric'), &
         'title absent progression equals fixed title')
    svg = render_svg_progression('metric', prog_items, title)
    call check_true(index(svg, '<title>' // escaped // '</title>' // nl) > 0, &
                    'title progression escaped title')
    call check_int(count_substring(svg, '<title>'), 1, &
                   'title progression single title')
    call check_true(index(svg, 'hyperfart-plot progression:') == 0, &
                    'title progression omits fixed prefix')
    call check_true(index(svg, achar(1)) == 0, &
                    'title progression no raw control byte')
    call check_text(render_svg_progression('metric', prog_items, title), svg, &
                    'title progression deterministic')
    html = render_html_document(title, svg)
    call check_true(index(html, &
         '<title>' // escaped // '</title>' // nl) > 0, &
         'title progression html escaped title')
    call check_text(render_html_document(title, svg), html, &
                    'title progression html deterministic')

    whisk_items(1)%command = 'cmd'
    call compute_whisker([1.0_real64, 2.0_real64, 3.0_real64, &
                          4.0_real64, 5.0_real64], whisk_items(1)%whisk)
    plain_svg = render_svg_whisker('metric', whisk_items)
    call check_true(index(plain_svg, &
         '<title>hyperfart-plot whisker: metric</title>') > 0, &
         'title absent whisker fixed title')
    call check_text(plain_svg, &
         render_svg_whisker('metric', whisk_items, &
                            'hyperfart-plot whisker: metric'), &
         'title absent whisker equals fixed title')
    svg = render_svg_whisker('metric', whisk_items, title)
    call check_true(index(svg, '<title>' // escaped // '</title>' // nl) > 0, &
                    'title whisker escaped title')
    call check_int(count_substring(svg, '<title>'), 1, &
                   'title whisker single title')
    call check_true(index(svg, 'hyperfart-plot whisker:') == 0, &
                    'title whisker omits fixed prefix')
    call check_true(index(svg, achar(1)) == 0, &
                    'title whisker no raw control byte')
    call check_text(render_svg_whisker('metric', whisk_items, title), svg, &
                    'title whisker deterministic')
    html = render_html_document(title, svg)
    call check_true(index(html, &
         '<title>' // escaped // '</title>' // nl) > 0, &
         'title whisker html escaped title')
    call check_text(render_html_document(title, svg), html, &
                    'title whisker html deterministic')

    commands(1) = 'cmd'
    paths(1) = '/tmp/a.json'
    means(1, 1) = 1.0_real64
    call fill_comparison(comp_data, 'metric', commands, paths, means)
    plain_svg = render_svg_comparison(comp_data)
    call check_true(index(plain_svg, &
         '<title>hyperfart-plot comparison: metric</title>') > 0, &
         'title absent comparison fixed title')
    call check_text(plain_svg, &
         render_svg_comparison(comp_data, &
                               'hyperfart-plot comparison: metric'), &
         'title absent comparison equals fixed title')
    svg = render_svg_comparison(comp_data, title)
    call check_true(index(svg, '<title>' // escaped // '</title>' // nl) > 0, &
                    'title comparison escaped title')
    call check_int(count_substring(svg, '<title>'), 1, &
                   'title comparison single title')
    call check_true(index(svg, 'hyperfart-plot comparison:') == 0, &
                    'title comparison omits fixed prefix')
    call check_true(index(svg, achar(1)) == 0, &
                    'title comparison no raw control byte')
    call check_text(render_svg_comparison(comp_data, title), svg, &
                    'title comparison deterministic')
    html = render_html_document(title, svg)
    call check_true(index(html, &
         '<title>' // escaped // '</title>' // nl) > 0, &
         'title comparison html escaped title')
    call check_text(render_html_document(title, svg), html, &
                    'title comparison html deterministic')
  end subroutine test_title_render

  subroutine test_histogram_log_count()
    type(histogram_t) :: hist, equal_hist, zero_hist
    type(command_histogram_t) :: items(1)
    real(real64), allocatable :: values(:)
    character(len=:), allocatable :: text, log_text, svg, log_svg
    character(len=1), parameter :: nl = achar(10)
    integer, parameter :: fixed_counts(4) = [0, 1, 3, 15]
    integer, parameter :: expected_40(4) = [0, 10, 20, 40]
    integer, parameter :: expected_100(4) = [0, 25, 50, 100]
    integer :: i, previous

    call check_int(histogram_log_bar(0, 15, 40), 0, &
                    'log bar zero count empty')
    call check_int(histogram_log_bar(-3, 15, 40), 0, &
                    'log bar negative count empty')
    call check_int(histogram_log_bar(5, 0, 40), 0, &
                    'log bar zero max count empty')
    call check_int(histogram_log_bar(5, 15, 0), 0, &
                    'log bar zero extent empty')
    call check_int(histogram_log_bar(1, 15, 40), 10, &
                    'log bar positive count minimum fixed case')
    call check_int(histogram_log_bar(15, 15, 40), 40, &
                    'log bar maximum terminal full extent')
    call check_int(histogram_log_bar(15, 15, 100), 100, &
                    'log bar maximum svg full extent')
    call check_int(histogram_log_bar(120, 15, 40), 40, &
                    'log bar count above max clamped terminal')
    call check_int(histogram_log_bar(120, 15, 100), 100, &
                    'log bar count above max clamped svg')
    call check_true(histogram_log_bar(1, 1000, 40) >= 1, &
                    'log bar positive count at least one')
    do i = 1, size(fixed_counts)
       call check_int(histogram_log_bar(fixed_counts(i), 15, 40), &
                      expected_40(i), 'log bar fixed terminal value')
       call check_int(histogram_log_bar(fixed_counts(i), 15, 100), &
                      expected_100(i), 'log bar fixed svg value')
    end do
    previous = 0
    do i = 1, 15
       call check_true(histogram_log_bar(i, 15, 40) >= previous, &
                        'log bar terminal monotonic')
       call check_true(histogram_log_bar(i, 15, 100) >= previous, &
                        'log bar svg monotonic')
       previous = histogram_log_bar(i, 15, 40)
    end do
    call check_true(histogram_log_bar(2, 15, 40) >= &
                    histogram_log_bar(1, 15, 40), &
                    'log bar increasing count order')

    allocate(values(19))
    values(1:15) = 0.0_real64
    values(16:18) = 1.0_real64
    values(19) = 2.0_real64
    call compute_histogram(values, 4, hist, 0.0_real64, 4.0_real64)
    call check_int(hist%counts(1), 15, 'log render bin 1 count 15')
    call check_int(hist%counts(2), 3, 'log render bin 2 count 3')
    call check_int(hist%counts(3), 1, 'log render bin 3 count 1')
    call check_int(hist%counts(4), 0, 'log render bin 4 count 0')

    text = render_terminal_histogram(1, hist)
    log_text = render_terminal_histogram(1, hist, .true.)
    call check_text(text, render_terminal_histogram(1, hist, .false.), &
                    'log absent terminal equals explicit false')
    call check_true(log_text /= text, 'log terminal bars differ from linear')
    call check_true(index(log_text, &
         '  Histogram for Command 1 (bins=4, samples=19):') == 1, &
         'log terminal header unchanged')
    call check_true(index(log_text, &
         '    bin 1 [0.000000E+000, 1.000000E+000) count=15 |' // &
         repeat('#', 40)) > 0, 'log terminal bin 1 full bar')
    call check_true(index(log_text, &
         '    bin 2 [1.000000E+000, 2.000000E+000) count=3 |' // &
         repeat('#', 20)) > 0, 'log terminal bin 2 bar 20')
    call check_true(index(log_text, &
         '    bin 3 [2.000000E+000, 3.000000E+000) count=1 |' // &
         repeat('#', 10)) > 0, 'log terminal bin 3 bar 10')
    call check_true(index(log_text, &
         '    bin 4 [3.000000E+000, 4.000000E+000] count=0 |') > 0, &
         'log terminal bin 4 empty bar')
    call check_true(log_text(len(log_text):len(log_text)) == '|', &
                    'log terminal last bin has no hash')
    call check_true(index(text, 'count=1 |##' // nl) > 0, &
                    'default terminal bar remains linear')
    call check_text(log_text, render_terminal_histogram(1, hist, .true.), &
                    'log terminal deterministic')

    items(1)%command = 'cmd'
    items(1)%hist = hist
    svg = render_svg_histogram('metric', items)
    log_svg = render_svg_histogram('metric', items, log_count=.true.)
    call check_text(svg, render_svg_histogram('metric', items, &
                                              log_count=.false.), &
                    'log absent svg equals explicit false')
    call check_true(log_svg /= svg, 'log svg bars differ from linear')
    call check_int(count_substring(log_svg, '<text'), &
                   count_substring(svg, '<text'), &
                   'log svg text element count unchanged')
    call check_int(count_substring(log_svg, '<line '), &
                   count_substring(svg, '<line '), &
                   'log svg axis count unchanged')
    call check_true(index(log_svg, &
         '<rect x="40" y="120" width="178" height="100" ' // &
         'fill="#4c72b0"/>') > 0, 'log svg bin 1 full height')
    call check_true(index(log_svg, &
         '<rect x="220" y="170" width="178" height="50" ' // &
         'fill="#4c72b0"/>') > 0, 'log svg bin 2 height 50')
    call check_true(index(log_svg, &
         '<rect x="400" y="195" width="178" height="25" ' // &
         'fill="#4c72b0"/>') > 0, 'log svg bin 3 height 25')
    call check_true(index(log_svg, &
         '<rect x="580" y="220" width="178" height="0" ' // &
         'fill="#4c72b0"/>') > 0, 'log svg bin 4 height 0')
    call check_true(index(svg, &
         '<text x="34" y="177" font-size="10" fill="#000000" ' // &
         'text-anchor="end">7</text>') > 0, &
         'linear svg y midpoint tick position')
    call check_true(index(log_svg, &
         '<text x="34" y="148" font-size="10" fill="#000000" ' // &
         'text-anchor="end">7</text>') > 0, &
         'log svg y midpoint tick position differs')
    call check_int(count_substring(log_svg, &
         'font-size="10" fill="#000000" text-anchor="middle"'), 5, &
         'log svg x tick labels match linear')
    call check_int(count_substring(svg, &
         'font-size="10" fill="#000000" text-anchor="middle"'), 5, &
         'linear svg x tick labels')
    call check_int(count_substring(log_svg, &
         'font-size="9" fill="#000000" text-anchor="middle"'), 3, &
         'log svg bar count label count matches linear')
    call check_int(count_substring(svg, &
         'font-size="9" fill="#000000" text-anchor="middle"'), 3, &
         'linear svg bar count label count')
    call check_true(index(log_svg, &
         '<text x="129" y="117" font-size="9" fill="#000000" ' // &
         'text-anchor="middle">15</text>') > 0, &
         'log svg bar count label exact integer')
    call check_true(index(svg, &
         '<rect x="400" y="214" width="178" height="6" ' // &
         'fill="#4c72b0"/>') > 0, 'default svg bar remains linear')
    call check_text(log_svg, &
         render_svg_histogram('metric', items, log_count=.true.), &
         'log svg deterministic')

    call compute_histogram([3.0_real64, 3.0_real64, 3.0_real64], 10, &
                           equal_hist)
    call check_int(histogram_log_bar(equal_hist%counts(1), 3, 40), 40, &
                   'log all-equal one bin full terminal bar')
    call check_true(index(render_terminal_histogram(1, equal_hist, &
         .true.), 'count=3 |' // repeat('#', 40)) > 0, &
         'log all-equal terminal full bar')
    items(1)%command = 'equal'
    items(1)%hist = equal_hist
    log_svg = render_svg_histogram('metric', items, log_count=.true.)
    call check_true(index(log_svg, 'height="100" fill="#4c72b0"') > 0, &
                    'log all-equal svg full height')
    call check_int(count_substring(log_svg, &
         'font-size="10" fill="#000000" text-anchor="middle"'), 1, &
         'log all-equal svg single x tick')
    call check_true(index(log_svg, '>3</text>') > 0, &
                    'log all-equal svg tick equals value')

    call compute_histogram([1.0_real64, 2.0_real64], 2, zero_hist, &
                           10.0_real64, 20.0_real64)
    call check_int(zero_hist%counts(1), 0, 'log zero range bin 1 count 0')
    call check_int(zero_hist%counts(2), 0, 'log zero range bin 2 count 0')
    call check_true(index(render_terminal_histogram(1, zero_hist, &
         .true.), 'count=0 |' // nl) > 0, &
         'log zero range terminal empty bars')
    call check_true(index(render_terminal_histogram(1, zero_hist, &
         .true.), '#') == 0, 'log zero range terminal no hashes')
    items(1)%command = 'zero'
    items(1)%hist = zero_hist
    log_svg = render_svg_histogram('metric', items, log_count=.true.)
    call check_int(count_substring(log_svg, 'height="0" fill="#4c72b0"'), &
                   2, 'log zero range svg two zero-height bars')
    call check_int(count_substring(log_svg, 'text-anchor="end"'), 1, &
                   'log zero range svg only one y tick')
    call check_true(index(log_svg, &
         'font-size="10" fill="#000000" text-anchor="end">0</text>') > 0, &
         'log zero range svg y tick is zero')
    call check_int(count_substring(log_svg, 'font-size="9"'), 0, &
                   'log zero range svg no bar count labels')
  end subroutine test_histogram_log_count

  subroutine test_parametrized_json()
    type(plot_document_t) :: doc
    type(summary_stats_t) :: stats
    character(len=:), allocatable :: text, errmsg
    logical :: ok

    call check_parameter_value('{"p": {"value": "1"}}', 1.0_real64, &
                              'param string 1')
    call check_parameter_value('{"p": {"value": "0.2"}}', 0.2_real64, &
                              'param string 0.2')
    call check_parameter_value('{"p": {"value": "-3.5"}}', -3.5_real64, &
                              'param string -3.5')
    call check_parameter_value('{"p": {"value": "1e-3"}}', 1.0e-3_real64, &
                              'param string 1e-3')
    call check_parameter_value('{"p": {"value": "+2"}}', 2.0_real64, &
                              'param string +2')
    call check_parameter_value('{"p": {"value": "1E+3"}}', 1.0e3_real64, &
                              'param string uppercase exponent')
    call check_parameter_value('{"p": {"value": 2}}', 2.0_real64, &
                              'param number 2')
    call check_parameter_value('{"p": {"value": -0.5}}', -0.5_real64, &
                              'param number -0.5')

    call expect_failure(parameter_export(''), '', &
         "missing required field 'parameters'", &
         'parametrized missing parameters', .true.)
    call expect_failure(parameter_export('[1, 2]'), '', &
         "field 'parameters' must be an object", &
         'parametrized array parameters', .true.)
    call expect_failure(parameter_export('"none"'), '', &
         "field 'parameters' must be an object", &
         'parametrized string parameters', .true.)
    call expect_failure(parameter_export('null'), '', &
         "field 'parameters' must be an object", &
         'parametrized null parameters', .true.)
    call expect_failure(parameter_export('{}'), '', &
         'must contain exactly one parameter', &
         'parametrized zero parameters', .true.)
    call expect_failure( &
         parameter_export('{"p": {"value": "1"}, "q": {"value": "2"}}'), &
         '', 'must contain exactly one parameter', &
         'parametrized multiple parameters', .true.)
    call expect_failure(parameter_export('{"p": 2}'), '', &
         "parameter 'p' must be an object", &
         'parametrized scalar parameter value', .true.)
    call expect_failure(parameter_export('{"p": []}'), '', &
         "parameter 'p' must be an object", &
         'parametrized array parameter value', .true.)
    call expect_failure(parameter_export('{"p": {}}'), '', &
         "missing field 'value'", 'parametrized missing value', .true.)
    call expect_failure(parameter_export('{"p": {"value": null}}'), '', &
         'must be a number or numeric string', &
         'parametrized null value', .true.)
    call expect_failure(parameter_export('{"p": {"value": true}}'), '', &
         'must be a number or numeric string', &
         'parametrized boolean value', .true.)
    call expect_failure(parameter_export('{"p": {"value": []}}'), '', &
         'must be a number or numeric string', &
         'parametrized array value', .true.)
    call expect_failure(parameter_export('{"p": {"value": {}}}'), '', &
         'must be a number or numeric string', &
         'parametrized object value', .true.)

    call expect_failure(parameter_export('{"p": {"value": ""}}'), '', &
         'not a finite decimal number', &
         'parametrized empty string', .true.)
    call expect_failure(parameter_export('{"p": {"value": "abc"}}'), '', &
         'not a finite decimal number', &
         'parametrized non-numeric string', .true.)
    call expect_failure(parameter_export('{"p": {"value": " 1"}}'), '', &
         'not a finite decimal number', &
         'parametrized leading whitespace', .true.)
    call expect_failure(parameter_export('{"p": {"value": "1 "}}'), '', &
         'not a finite decimal number', &
         'parametrized trailing whitespace', .true.)
    call expect_failure(parameter_export('{"p": {"value": "NaN"}}'), '', &
         'not a finite decimal number', 'parametrized NaN string', .true.)
    call expect_failure(parameter_export('{"p": {"value": "Inf"}}'), '', &
         'not a finite decimal number', 'parametrized Inf string', .true.)
    call expect_failure(parameter_export('{"p": {"value": "-Infinity"}}'), &
         '', 'not a finite decimal number', &
         'parametrized negative infinity string', .true.)
    call expect_failure(parameter_export('{"p": {"value": "1e999"}}'), '', &
         'not a finite decimal number', &
         'parametrized overflowing string', .true.)
    call expect_failure(parameter_export('{"p": {"value": ".5"}}'), '', &
         'not a finite decimal number', &
         'parametrized missing leading digit', .true.)
    call expect_failure(parameter_export('{"p": {"value": "1."}}'), '', &
         'not a finite decimal number', &
         'parametrized missing fraction digit', .true.)
    call expect_failure(parameter_export('{"p": {"value": "+"}}'), '', &
         'not a finite decimal number', 'parametrized lone plus', .true.)
    call expect_failure(parameter_export('{"p": {"value": "1e"}}'), '', &
         'not a finite decimal number', &
         'parametrized empty exponent', .true.)
    call expect_failure(parameter_export('{"p": {"value": "1e+"}}'), '', &
         'not a finite decimal number', &
         'parametrized exponent sign only', .true.)
    call expect_failure(parameter_export('{"p": {"value": "0x10"}}'), '', &
         'not a finite decimal number', &
         'parametrized hexadecimal string', .true.)
    call expect_failure(parameter_export('{"p": {"value": "1,2"}}'), '', &
         'not a finite decimal number', &
         'parametrized comma string', .true.)
    call expect_failure(parameter_export('{"p": {"value": 1e999}}'), '', &
         'non-finite number', 'parametrized overflowing number', .true.)

    text = parameter_export('{"p": {"value": "1"}, "q": {"value": "2"}}')
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'default parser ignores multiple parameters')
    if (ok) then
       call check_int(size(doc%results), 1, 'default parser result count')
       call check_close(doc%results(1)%values(1), 1.0_real64, 1.0e-12_real64, &
                        'default parser value with multiple parameters')
       call check_true(.not. doc%results(1)%has_parameter, &
                       'default parser does not record parameter presence')
       call check_true(.not. doc%results(1)%parameter_valid, &
                       'default parser leaves parameter invalid')
       call check_true(len(doc%results(1)%parameter_name) == 0, &
                       'default parser leaves parameter name empty')
       call check_close(doc%results(1)%parameter_value, 0.0_real64, &
                        0.0_real64, 'default parser leaves parameter value zero')
       call compute_summary(doc%results(1)%values, stats)
       call check_close(stats%mean, 1.0_real64, 1.0e-12_real64, &
                        'default summary with multiple parameters')
    end if

    text = parameter_export('[1, 2]')
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'default parser ignores malformed parameters')
    if (ok) then
       call check_true(.not. doc%results(1)%has_parameter, &
                       'malformed parameters ignored without flag')
    end if

    text = parameter_export('')
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'default parser accepts absent parameters')
    if (ok) then
       call check_true(.not. doc%results(1)%has_parameter, &
                       'absent parameters ignored without flag')
    end if
  end subroutine test_parametrized_json

  subroutine check_parameter_value(parameters_json, expected, label)
    character(len=*), intent(in) :: parameters_json, label
    real(real64), intent(in) :: expected
    type(plot_document_t) :: doc
    character(len=:), allocatable :: text, errmsg
    logical :: ok

    text = parameter_export(parameters_json)
    call parse_export_json(text, '', doc, ok, errmsg, .true.)
    call check_true(ok, label // ' accepted')
    if (.not. ok) then
       write(error_unit, '(A,A)') 'parameter diagnostic: ', errmsg
       return
    end if
    call check_true(doc%results(1)%has_parameter, &
                    label // ' presence recorded')
    call check_true(doc%results(1)%parameter_valid, &
                    label // ' validity recorded')
    call check_text(doc%results(1)%parameter_name, 'p', &
                    label // ' parameter name')
    call check_close(doc%results(1)%parameter_value, expected, &
                     1.0e-12_real64 * max(1.0_real64, abs(expected)), &
                     label // ' parameter value')
  end subroutine check_parameter_value

  subroutine test_parametrized_render()
    type(parametrized_data_t) :: data
    character(len=:), allocatable :: text, svg, expected, replacement
    character(len=1), parameter :: nl = achar(10)

    replacement = char(239) // char(191) // char(189)
    call check_int(parametrized_plot_width, 32, &
                   'parametrized terminal plot width constant')
    call check_int(parametrized_cap_half_width, 5, &
                   'parametrized SVG cap half-width constant')

    call check_int(parametrized_terminal_column(9.0_real64, 9.0_real64, &
                                                44.0_real64), 0, &
                   'parametrized terminal column low bound')
    call check_int(parametrized_terminal_column(11.0_real64, 9.0_real64, &
                                                44.0_real64), 1, &
                   'parametrized terminal column low high')
    call check_int(parametrized_terminal_column(10.0_real64, 9.0_real64, &
                                                44.0_real64), 0, &
                   'parametrized terminal column low mean')
    call check_int(parametrized_terminal_column(20.0_real64, 9.0_real64, &
                                                44.0_real64), 9, &
                   'parametrized terminal column second mean')
    call check_int(parametrized_terminal_column(40.0_real64, 9.0_real64, &
                                                44.0_real64), 27, &
                   'parametrized terminal column final mean')
    call check_int(parametrized_terminal_column(44.0_real64, 9.0_real64, &
                                                44.0_real64), 31, &
                   'parametrized terminal column high bound')
    call check_int(parametrized_terminal_column(7.0_real64, 7.0_real64, &
                                                7.0_real64), 0, &
                   'parametrized terminal column zero span')
    call check_int(parametrized_terminal_column(0.0_real64, 9.0_real64, &
                                                44.0_real64), 0, &
                   'parametrized terminal column clamps low')
    call check_int(parametrized_terminal_column(50.0_real64, 9.0_real64, &
                                                44.0_real64), 31, &
                   'parametrized terminal column clamps high')

    call check_int(parametrized_svg_x(1.0_real64, 1.0_real64, 4.0_real64, &
                                      40, 720), 40, &
                   'parametrized SVG x x_min')
    call check_int(parametrized_svg_x(2.0_real64, 1.0_real64, 4.0_real64, &
                                      40, 720), 280, &
                   'parametrized SVG x shared middle')
    call check_int(parametrized_svg_x(4.0_real64, 1.0_real64, 4.0_real64, &
                                      40, 720), 760, &
                   'parametrized SVG x x_max')
    call check_int(parametrized_svg_x(3.0_real64, 3.0_real64, 3.0_real64, &
                                      40, 720), 400, &
                   'parametrized SVG x zero span midpoint')

    call check_int(parametrized_svg_y(9.0_real64, 9.0_real64, 44.0_real64, &
                                      220), 220, &
                   'parametrized SVG y y_min')
    call check_int(parametrized_svg_y(10.0_real64, 9.0_real64, 44.0_real64, &
                                      220), 218, &
                   'parametrized SVG y low mean')
    call check_int(parametrized_svg_y(11.0_real64, 9.0_real64, 44.0_real64, &
                                      220), 215, &
                   'parametrized SVG y low high')
    call check_int(parametrized_svg_y(40.0_real64, 9.0_real64, 44.0_real64, &
                                      440), 352, &
                   'parametrized SVG y high mean')
    call check_int(parametrized_svg_y(7.0_real64, 7.0_real64, 7.0_real64, &
                                      220), 170, &
                   'parametrized SVG y zero span midpoint')

    call build_parametrized_fixture(data)
    text = render_terminal_parametrized(data)
    expected = &
         'Parametrized (parameter: p, metric: time_wall_clock):' // nl // &
         '  File: a.json' // nl // &
         '    Command 1: a-one' // nl // &
         '      parameter=1.000000E+000 mean=1.000000E+001 stddev=1.000000E+000' // nl // &
         '      plot [*-..............................]' // nl // &
         '    Command 2: a-two' // nl // &
         '      parameter=2.000000E+000 mean=2.000000E+001 stddev=2.000000E+000' // nl // &
         '      plot [.......--*--....................]' // nl // &
         '  File: b.json' // nl // &
         '    Command 1: b-one' // nl // &
         '      parameter=2.000000E+000 mean=3.000000E+001 stddev=3.000000E+000' // nl // &
         '      plot [...............---*---..........]' // nl // &
         '    Command 2: b-two' // nl // &
         '      parameter=4.000000E+000 mean=4.000000E+001 stddev=4.000000E+000' // nl // &
         '      plot [.......................----*----]'
    call check_text(text, expected, 'terminal parametrized exact layout')
    call check_true(all_ascii(text), 'terminal parametrized is ASCII only')
    call check_text(render_terminal_parametrized(data), text, &
                    'terminal parametrized deterministic')

    call build_parametrized_collision(data)
    text = render_terminal_parametrized(data)
    call check_true(index(text, &
         '      plot [.....-*.........................]') > 0, &
         'terminal parametrized mean marker wins collision')

    data%files(1)%points(1)%stddev = 0.0_real64
    data%y_min = data%files(1)%points(1)%mean
    data%y_max = data%files(1)%points(1)%mean
    text = render_terminal_parametrized(data)
    call check_true(index(text, &
         '      plot [*...............................]') > 0, &
         'terminal parametrized zero stddev plot')

    call build_parametrized_fixture(data)
    svg = render_svg_parametrized(data)
    call check_true(index(svg, '<?xml version="1.0" encoding="UTF-8"?>') == 1, &
                    'parametrized svg xml declaration')
    call check_true(index(svg, '<svg xmlns="http://www.w3.org/2000/svg"') > 0, &
                    'parametrized svg namespace')
    call check_true(index(svg, &
         'width="800" height="550" viewBox="0 0 800 550"') > 0, &
         'parametrized svg dimensions')
    call check_true(index(svg, &
         '<title>hyperfart-plot parametrized: p vs time_wall_clock</title>') > 0, &
         'parametrized svg title')
    call check_true(index(svg, &
         '<rect x="0" y="0" width="800" height="550" fill="#ffffff"/>') > 0, &
         'parametrized svg background')
    call check_int(count_substring(svg, '<g>'), 2, &
                   'parametrized svg two file panels')
    call check_int(count_substring(svg, '<rect '), 1, &
                   'parametrized svg one background rect')
    call check_int(count_substring(svg, '<line '), 16, &
                   'parametrized svg axis, errorbar, and cap lines')
    call check_int(count_substring(svg, '<circle '), 4, &
                   'parametrized svg point circles')
    call check_int(count_substring(svg, '<text '), 26, &
                   'parametrized svg text labels')
    call check_true(index(svg, 'File: a.json') > 0, &
                    'parametrized svg file a label')
    call check_true(index(svg, 'File: b.json') > 0, &
                    'parametrized svg file b label')
    call check_true(index(svg, &
         'Parameter: p Metric: time_wall_clock') > 0, &
         'parametrized svg parameter and metric label')
    call check_true(index(svg, 'points=2') > 0, &
                    'parametrized svg counts-only metadata')
    call check_true(index(svg, 'x_min=') == 0 .and. &
                    index(svg, 'y_min=') == 0, &
                    'parametrized svg omits range subtitle')
    call check_true(index(svg, 'parameter=') == 0 .and. &
                    index(svg, 'command=') == 0, &
                    'parametrized svg omits per-point labels')
    call check_true(index(svg, &
         '<text x="54" y="253" font-size="10" fill="#000000" ' // &
         'text-anchor="end">9 s</text>') > 0, &
         'parametrized svg lower y tick with unit')
    call check_true(index(svg, &
         '<text x="54" y="153" font-size="10" fill="#000000" ' // &
         'text-anchor="end">44 s</text>') > 0, &
         'parametrized svg upper y tick with unit')
    call check_true(index(svg, &
         '<text x="60" y="266" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">1</text>') > 0, &
         'parametrized svg x tick lower endpoint')
    call check_true(index(svg, &
         '<text x="760" y="266" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">4</text>') > 0, &
         'parametrized svg x tick upper endpoint')
    call check_true(index(svg, &
         '<line x1="60" y1="250" x2="760" y2="250" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'parametrized svg baseline')
    call check_true(index(svg, &
         '<line x1="60" y1="150" x2="60" y2="250" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'parametrized svg y axis')
    call check_true(index(svg, &
         '<line x1="60" y1="250" x2="60" y2="245" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'parametrized svg first errorbar')
    call check_true(index(svg, &
         '<line x1="60" y1="250" x2="65" y2="250" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'parametrized svg first low cap clamps left')
    call check_true(index(svg, &
         '<line x1="60" y1="245" x2="65" y2="245" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'parametrized svg first high cap clamps left')
    call check_true(index(svg, &
         '<circle cx="60" cy="248" r="3" fill="#4c72b0"/>') > 0, &
         'parametrized svg first point')
    call check_true(index(svg, &
         '<line x1="293" y1="225" x2="293" y2="213" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'parametrized svg second point shared x errorbar')
    call check_true(index(svg, &
         '<line x1="288" y1="225" x2="298" y2="225" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'parametrized svg second point low cap')
    call check_true(index(svg, &
         '<circle cx="293" cy="219" r="3" fill="#4c72b0"/>') > 0, &
         'parametrized svg second point')
    call check_true(index(svg, &
         '<line x1="293" y1="439" x2="293" y2="422" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'parametrized svg third point shared x errorbar')
    call check_true(index(svg, &
         '<circle cx="293" cy="430" r="3" fill="#4c72b0"/>') > 0, &
         'parametrized svg third point')
    call check_true(index(svg, &
         '<line x1="760" y1="413" x2="760" y2="390" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'parametrized svg fourth point right edge errorbar')
    call check_true(index(svg, &
         '<line x1="755" y1="390" x2="760" y2="390" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'parametrized svg fourth point cap clamps right')
    call check_true(index(svg, &
         '<circle cx="760" cy="402" r="3" fill="#4c72b0"/>') > 0, &
         'parametrized svg fourth point')
    call check_int(count_substring(svg, 'cx="293"'), 2, &
                   'parametrized svg shared x for equal parameter 2')
    call check_true(index(svg, '<circle cx="60" cy="430"') == 0, &
                    'parametrized svg not per-file x scale')
    call check_true(index(svg, '<script') == 0, 'parametrized svg no script')
    call check_true(index(svg, 'xlink') == 0, 'parametrized svg no xlink')
    call check_true(index(svg, '<image') == 0, 'parametrized svg no image')
    call check_true(index(svg, '@import') == 0, &
                    'parametrized svg no css import')
    call check_true(index(svg, 'url(') == 0, 'parametrized svg no css url')
    call check_true(index(svg, 'font-family') == 0, &
                    'parametrized svg no font reference')
    call check_true(index(svg, achar(1)) == 0, &
                    'parametrized svg no raw control byte')
    call check_true(svg(len(svg):len(svg)) == nl, &
                    'parametrized svg ends with newline')
    call check_text(render_svg_parametrized(data), svg, &
                    'parametrized svg deterministic')

    call build_parametrized_zero(data)
    text = render_terminal_parametrized(data)
    call check_true(index(text, &
         '      plot [*...............................]') > 0, &
         'terminal parametrized one sample zero stddev')
    svg = render_svg_parametrized(data)
    call check_true(index(svg, &
         'width="800" height="310" viewBox="0 0 800 310"') > 0, &
         'parametrized svg one sample height')
    call check_true(index(svg, &
         '<text x="34" y="203" font-size="10" fill="#000000" ' // &
         'text-anchor="end">7 s</text>') > 0, &
         'parametrized svg zero span y tick')
    call check_true(index(svg, &
         '<line x1="400" y1="200" x2="400" y2="200" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'parametrized svg zero-height errorbar')
    call check_int(count_substring(svg, &
         '<line x1="395" y1="200" x2="405" y2="200" ' // &
         'stroke="#333333" stroke-width="1"/>'), 2, &
         'parametrized svg zero stddev caps at mean')
    call check_true(index(svg, &
         '<circle cx="400" cy="200" r="3" fill="#4c72b0"/>') > 0, &
         'parametrized svg one sample midpoint point')

    data%metric = 'time & <metric>'
    data%parameter_name = 'p&<"' // "'" // achar(1)
    data%files(1)%path = 'p & <q>' // achar(1)
    data%files(1)%svg_label = 'p & <q>' // achar(1)
    data%files(1)%points(1)%command = 'a & <b> "c" ' // "'" // &
                                     'd' // "'" // achar(1)
    svg = render_svg_parametrized(data)
    call check_true(index(svg, &
         'time &amp; &lt;metric&gt;') > 0, &
         'parametrized svg escaped metric')
    call check_true(index(svg, &
         'p&amp;&lt;&quot;&apos;' // replacement) > 0, &
         'parametrized svg escaped parameter name with replacement')
    call check_true(index(svg, &
         'File: p &amp; &lt;q&gt;' // replacement) > 0, &
         'parametrized svg escaped path with replacement')
    call check_true(index(svg, achar(1)) == 0, &
                    'parametrized svg escaped output has no control byte')
  end subroutine test_parametrized_render

  subroutine test_parametrized_file_titles()
    type(parametrized_data_t) :: data
    character(len=:), allocatable :: baseline_text, baseline_svg, text, svg, &
         html, inline_svg, special, escaped, replacement
    character(len=1), parameter :: nl = achar(10)

    replacement = char(239) // char(191) // char(189)
    special = 'a & <b> "c" ' // "'" // 'd' // "'" // achar(1)
    escaped = 'a &amp; &lt;b&gt; &quot;c&quot; &apos;d&apos;' // replacement

    call check_text(parametrized_file_label('pa.json'), 'pa.json', &
         'parametrized file label defaults to path')
    call check_text(parametrized_file_label('pa.json', 'baseline'), &
         'baseline', 'parametrized file label uses title')
    call check_text(parametrized_file_label('pa.json', ''), 'pa.json', &
         'parametrized file label empty title falls back to path')
    call check_text(parametrized_file_label('pa.json', ' candidate'), &
         ' candidate', 'parametrized file label preserves whitespace')
    call check_text(parametrized_file_label('pa.json', special), special, &
         'parametrized file label preserves raw special and control bytes')
    call check_text(parametrized_file_label('/tmp/a & b.json', special), &
         special, 'parametrized file label title replaces path verbatim')

    call build_parametrized_fixture(data)
    baseline_text = render_terminal_parametrized(data)
    baseline_svg = render_svg_parametrized(data)

    data%files(1)%path = parametrized_file_label(data%files(1)%path, &
                                                  special)
    data%files(2)%path = parametrized_file_label(data%files(2)%path, &
                                                  'candidate')
    data%files(1)%svg_label = special
    data%files(2)%svg_label = 'candidate'
    text = render_terminal_parametrized(data)
    call check_true(index(text, '  File: ' // special // nl) > 0, &
         'terminal parametrized raw supplied title')
    call check_true(index(text, '  File: candidate' // nl) > 0, &
         'terminal parametrized supplied candidate title')
    call check_true(index(text, '  File: a.json') == 0, &
         'terminal parametrized supplied title replaces path')
    call check_true(index(text, '    Command 1: a-one' // nl) > 0, &
         'terminal parametrized supplied title command unchanged')
    call check_true(index(text, &
         '      parameter=1.000000E+000 mean=1.000000E+001 ' // &
         'stddev=1.000000E+000' // nl) > 0, &
         'terminal parametrized supplied title data unchanged')
    call check_int(count_substring(text, nl), &
                   count_substring(baseline_text, nl), &
                   'terminal parametrized supplied title line count unchanged')
    call check_true(index(text, achar(1)) > 0, &
         'terminal parametrized supplied title keeps raw control byte')
    call check_text(render_terminal_parametrized(data), text, &
         'terminal parametrized supplied titles deterministic')

    svg = render_svg_parametrized(data)
    call check_true(index(svg, 'File: ' // escaped) > 0, &
         'parametrized svg escapes supplied title')
    call check_true(index(svg, 'File: candidate') > 0, &
         'parametrized svg supplied second title')
    call check_true(index(svg, 'File: a.json') == 0, &
         'parametrized svg supplied title replaces path')
    call check_true(index(svg, achar(1)) == 0, &
         'parametrized svg supplied title no raw control byte')
    call check_int(count_substring(svg, '<g>'), &
                   count_substring(baseline_svg, '<g>'), &
                   'parametrized svg supplied titles panel count unchanged')
    call check_int(count_substring(svg, '<line '), &
                   count_substring(baseline_svg, '<line '), &
                   'parametrized svg supplied titles line count unchanged')
    call check_int(count_substring(svg, '<circle '), &
                   count_substring(baseline_svg, '<circle '), &
                   'parametrized svg supplied titles circle count unchanged')
    call check_int(count_substring(svg, '<text '), &
                   count_substring(baseline_svg, '<text '), &
                   'parametrized svg supplied titles text count unchanged')
    call check_int(count_substring(svg, '<rect '), &
                   count_substring(baseline_svg, '<rect '), &
                   'parametrized svg supplied titles rect count unchanged')
    call check_true(index(svg, &
         '<title>hyperfart-plot parametrized: p vs time_wall_clock</title>') > 0, &
         'parametrized svg supplied titles chart title unchanged')
    call check_true(index(svg, &
         'Parameter: p Metric: time_wall_clock') > 0, &
         'parametrized svg supplied titles parameter metric unchanged')
    call check_true(index(svg, 'points=2') > 0, &
         'parametrized svg supplied titles metadata unchanged')
    call check_true(index(svg, 'x_min=') == 0, &
         'parametrized svg supplied titles omits range subtitle')
    call check_true(index(svg, 'parameter=') == 0 .and. &
         index(svg, 'command=') == 0, &
         'parametrized svg supplied titles omits point labels')
    call check_true(index(svg, &
         '<circle cx="60" cy="248" r="3" fill="#4c72b0"/>') > 0, &
         'parametrized svg supplied titles geometry unchanged')
    call check_text(render_svg_parametrized(data), svg, &
         'parametrized svg supplied titles deterministic')

    html = render_html_document( &
         'hyperfart-plot parametrized: p vs time_wall_clock', svg)
    inline_svg = svg(index(svg, nl) + 1:)
    call check_true(index(html, inline_svg) > 0, &
         'parametrized html embeds supplied-title svg')
    call check_true(index(html, 'File: ' // escaped) > 0, &
         'parametrized html embeds escaped supplied title')
    call check_true(index(html, achar(1)) == 0, &
         'parametrized html supplied title no raw control byte')
    call check_text(render_html_document( &
         'hyperfart-plot parametrized: p vs time_wall_clock', svg), html, &
         'parametrized html supplied titles deterministic')

    call build_parametrized_fixture(data)
    call check_text(render_terminal_parametrized(data), baseline_text, &
         'terminal parametrized default path labels byte identical')
    call check_text(render_svg_parametrized(data), baseline_svg, &
         'parametrized svg default path labels byte identical')
    call check_true(index(baseline_svg, 'File: a.json') > 0, &
         'parametrized svg default first path label')
    call check_true(index(baseline_svg, 'File: b.json') > 0, &
         'parametrized svg default second path label')
  end subroutine test_parametrized_file_titles

  subroutine test_parametrized_log_x()
    type(parametrized_data_t) :: data, linear_data
    character(len=:), allocatable :: text, svg, linear_svg, &
         log_svg, explicit_false_svg
    integer :: previous, current, i

    call check_int(parametrized_svg_x(1.0_real64, 1.0_real64, &
                                      100.0_real64, 40, 720, .true.), &
                   40, 'log parametrized SVG x minimum')
    call check_int(parametrized_svg_x(10.0_real64, 1.0_real64, &
                                      100.0_real64, 40, 720, .true.), &
                   400, 'log parametrized SVG x decade midpoint')
    call check_int(parametrized_svg_x(100.0_real64, 1.0_real64, &
                                      100.0_real64, 40, 720, .true.), &
                   760, 'log parametrized SVG x maximum')
    call check_int(parametrized_svg_x(10.0_real64, 10.0_real64, &
                                      10.0_real64, 40, 720, .true.), &
                   400, 'log parametrized SVG x zero span midpoint')
    call check_int(parametrized_svg_x(10.0_real64, 5.0_real64, &
                                      5.0_real64, 40, 720, .true.), &
                   400, 'log parametrized SVG x positive equal bounds midpoint')
    call check_int(parametrized_svg_x(1.0_real64, 1.0_real64, 4.0_real64, &
                                      40, 720), &
                   parametrized_svg_x(1.0_real64, 1.0_real64, 4.0_real64, &
                                      40, 720, .false.), &
                   'log absent equals explicit false minimum')
    call check_int(parametrized_svg_x(2.0_real64, 1.0_real64, 4.0_real64, &
                                      40, 720), 280, &
                   'log absent keeps linear shared middle')
    call check_int(parametrized_svg_x(100.0_real64, 1.0_real64, &
                                      100.0_real64, 40, 720, .false.), &
                   760, 'log false keeps linear maximum')
    previous = parametrized_svg_x(1.0_real64, 1.0_real64, 100.0_real64, &
                                  40, 720, .true.)
    do i = 2, 99
       current = parametrized_svg_x(real(i, real64), 1.0_real64, &
                                    100.0_real64, 40, 720, .true.)
       call check_true(current >= previous, &
                        'log parametrized SVG x monotonic')
       previous = current
    end do
    call check_int(parametrized_svg_x(-50.0_real64, -100.0_real64, &
                                      100.0_real64, 40, 720, .true.), &
                   220, 'log parametrized non-positive value linear fallback')
    call check_int(parametrized_svg_x(1.0_real64, 0.0_real64, &
                                      10.0_real64, 40, 720, .true.), &
                   112, 'log parametrized zero minimum linear fallback')
    call check_int(parametrized_svg_x(0.0_real64, 0.0_real64, &
                                      10.0_real64, 40, 720, .true.), &
                   40, 'log parametrized zero value linear fallback')
    call check_true(parametrized_svg_x(-1.0_real64, -5.0_real64, &
                                       5.0_real64, 40, 720, .true.) >= 40, &
                    'log fallback clamps low')
    call check_true(parametrized_svg_x(50.0_real64, -5.0_real64, &
                                       5.0_real64, 40, 720, .true.) <= 760, &
                    'log fallback clamps high')
    call check_int(parametrized_svg_x(-1.0_real64, 1.0_real64, &
                                      100.0_real64, 40, 720, .true.), &
                   40, 'log parametrized negative value fallback clamps low')

    call build_parametrized_fixture(data)
    data%files(1)%points(1)%parameter = 1.0_real64
    data%files(1)%points(2)%parameter = 10.0_real64
    data%files(2)%points(1)%parameter = 10.0_real64
    data%files(2)%points(2)%parameter = 100.0_real64
    data%x_min = 1.0_real64
    data%x_max = 100.0_real64
    linear_data = data
    text = render_terminal_parametrized(data)
    call check_text(text, render_terminal_parametrized(linear_data), &
                    'log parametrized terminal unchanged by flag data')
    call check_true(index(text, &
         'parameter=1.000000E+000 mean=1.000000E+001 stddev=1.000000E+000') > 0, &
         'log parametrized terminal labels unchanged')
    call check_true(index(text, '      plot [*-') > 0, &
                    'log parametrized terminal plot unchanged')
    linear_svg = render_svg_parametrized(data)
    svg = render_svg_parametrized(data, log_x=.false.)
    call check_text(linear_svg, svg, &
                    'log parametrized SVG absent equals explicit false')
    explicit_false_svg = render_svg_parametrized(data, .false.)
    call check_text(linear_svg, explicit_false_svg, &
                    'log parametrized SVG positional false equals linear')
    log_svg = render_svg_parametrized(data, log_x=.true.)
    call check_true(log_svg /= linear_svg, &
                    'log parametrized SVG x positions differ from linear')
    call check_int(count_substring(log_svg, '<g>'), &
                   count_substring(linear_svg, '<g>'), &
                   'log parametrized SVG group count unchanged')
    call check_int(count_substring(log_svg, '<line '), &
                   count_substring(linear_svg, '<line '), &
                   'log parametrized SVG line count unchanged')
    call check_int(count_substring(log_svg, '<circle '), &
                   count_substring(linear_svg, '<circle '), &
                   'log parametrized SVG circle count unchanged')
    call check_int(count_substring(log_svg, '<text '), &
                   count_substring(linear_svg, '<text '), &
                   'log parametrized SVG text count unchanged')
    call check_int(count_substring(log_svg, '<rect '), &
                   count_substring(linear_svg, '<rect '), &
                   'log parametrized SVG rect count unchanged')
    call check_true(index(log_svg, 'points=2') > 0, &
         'log parametrized SVG metadata present')
    call check_true(index(log_svg, 'x_min=') == 0 .and. &
         index(log_svg, 'command=') == 0, &
         'log parametrized SVG omits range and point labels')
    call check_true(index(log_svg, &
         '<text x="235" y="266" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">3.1623</text>') > 0, &
         'log parametrized SVG log x tick label')
    call check_true(index(log_svg, &
         '<text x="60" y="266" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">1</text>') > 0, &
         'log parametrized SVG first x tick endpoint')
    call check_true(index(log_svg, &
         '<text x="760" y="266" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">100</text>') > 0, &
         'log parametrized SVG last x tick endpoint')
    call check_true(index(log_svg, &
         '<line x1="60" y1="250" x2="60" y2="245" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log parametrized SVG first errorbar x unchanged')
    call check_true(index(log_svg, &
         '<line x1="410" y1="225" x2="410" y2="213" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log parametrized SVG second errorbar x midpoint')
    call check_true(index(log_svg, &
         '<line x1="405" y1="225" x2="415" y2="225" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log parametrized SVG second low cap midpoint')
    call check_true(index(log_svg, &
         '<circle cx="410" cy="219" r="3" fill="#4c72b0"/>') > 0, &
         'log parametrized SVG second point y unchanged')
    call check_true(index(log_svg, &
         '<line x1="410" y1="439" x2="410" y2="422" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log parametrized SVG third errorbar x midpoint')
    call check_true(index(log_svg, &
         '<circle cx="410" cy="430" r="3" fill="#4c72b0"/>') > 0, &
         'log parametrized SVG third point y unchanged')
    call check_true(index(log_svg, &
         '<line x1="760" y1="413" x2="760" y2="390" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log parametrized SVG fourth errorbar x unchanged')
    call check_true(index(log_svg, &
         '<line x1="755" y1="390" x2="760" y2="390" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log parametrized SVG fourth high cap unchanged')
    call check_true(index(log_svg, &
         '<circle cx="760" cy="402" r="3" fill="#4c72b0"/>') > 0, &
         'log parametrized SVG fourth point unchanged')
    call check_int(count_substring(log_svg, 'cx="410"'), 2, &
                   'log parametrized SVG shared x for equal parameter 10')
    call check_true(index(log_svg, 'cx="123"') == 0, &
                    'log parametrized SVG linear midpoint replaced')
    call check_true(index(log_svg, 'y1="225"') > 0, &
                    'log parametrized SVG errorbar y positions unchanged')
    call check_true(index(log_svg, 'y1="439"') > 0, &
                    'log parametrized SVG baseline y positions unchanged')
    call check_text(render_svg_parametrized(data, log_x=.true.), log_svg, &
                    'log parametrized SVG deterministic')
  end subroutine test_parametrized_log_x

  subroutine test_parametrized_log_y()
    type(parametrized_data_t) :: data, combined_data
    character(len=:), allocatable :: text, linear_text, svg, linear_svg, &
         log_svg, combined_svg, explicit_false_svg
    real(real64) :: nan_value, inf_value
    integer :: previous, current, i

    nan_value = ieee_value(0.0_real64, ieee_quiet_nan)
    inf_value = ieee_value(0.0_real64, ieee_positive_inf)

    call check_int(parametrized_terminal_column(1.0_real64, 1.0_real64, &
                                                100.0_real64, .true.), 0, &
                   'log parametrized terminal column minimum')
    call check_int(parametrized_terminal_column(10.0_real64, 1.0_real64, &
                                                100.0_real64, .true.), 15, &
                   'log parametrized terminal column decade midpoint')
    call check_int(parametrized_terminal_column(100.0_real64, 1.0_real64, &
                                                100.0_real64, .true.), 31, &
                   'log parametrized terminal column maximum')
    call check_int(parametrized_terminal_column(10.0_real64, 10.0_real64, &
                                                10.0_real64, .true.), 0, &
                   'log parametrized terminal column zero span')
    call check_int(parametrized_terminal_column(20.0_real64, 9.0_real64, &
                                                44.0_real64), &
                   parametrized_terminal_column(20.0_real64, 9.0_real64, &
                                                44.0_real64, .false.), &
                   'log parametrized terminal absent equals false')
    call check_int(parametrized_terminal_column(10.0_real64, 9.0_real64, &
                                                44.0_real64, .false.), 0, &
                   'log parametrized terminal false keeps linear')
    call check_int(parametrized_terminal_column(-1.0_real64, -5.0_real64, &
                                                5.0_real64, .true.), &
                   parametrized_terminal_column(-1.0_real64, -5.0_real64, &
                                                5.0_real64, .false.), &
                   'log terminal negative value linear fallback')
    call check_int(parametrized_terminal_column(1.0_real64, 0.0_real64, &
                                                10.0_real64, .true.), &
                   parametrized_terminal_column(1.0_real64, 0.0_real64, &
                                                10.0_real64, .false.), &
                   'log terminal zero minimum linear fallback')
    call check_int(parametrized_terminal_column(0.0_real64, 0.0_real64, &
                                                10.0_real64, .true.), &
                   parametrized_terminal_column(0.0_real64, 0.0_real64, &
                                                10.0_real64, .false.), &
                   'log terminal zero value linear fallback')
    call check_int(parametrized_terminal_column(-1.0_real64, 1.0_real64, &
                                                100.0_real64, .true.), &
                   parametrized_terminal_column(-1.0_real64, 1.0_real64, &
                                                100.0_real64, .false.), &
                   'log terminal negative value clamps linear')
    call check_int(parametrized_terminal_column(nan_value, 1.0_real64, &
                                                100.0_real64, .true.), &
                   parametrized_terminal_column(nan_value, 1.0_real64, &
                                                100.0_real64, .false.), &
                   'log terminal non-finite value linear fallback')
    call check_int(parametrized_terminal_column(10.0_real64, &
                                                -inf_value, 100.0_real64, &
                                                .true.), &
                   parametrized_terminal_column(10.0_real64, &
                                                -inf_value, 100.0_real64, &
                                                .false.), &
                   'log terminal non-finite minimum linear fallback')
    call check_int(parametrized_terminal_column(10.0_real64, 1.0_real64, &
                                                inf_value, .true.), &
                   parametrized_terminal_column(10.0_real64, 1.0_real64, &
                                                inf_value, .false.), &
                   'log terminal non-finite maximum linear fallback')

    call check_int(parametrized_svg_y(1.0_real64, 1.0_real64, &
                                      100.0_real64, 220, .true.), 220, &
                   'log parametrized SVG y minimum')
    call check_int(parametrized_svg_y(10.0_real64, 1.0_real64, &
                                      100.0_real64, 220, .true.), 170, &
                   'log parametrized SVG y decade midpoint')
    call check_int(parametrized_svg_y(100.0_real64, 1.0_real64, &
                                      100.0_real64, 220, .true.), 120, &
                   'log parametrized SVG y maximum')
    call check_int(parametrized_svg_y(10.0_real64, 10.0_real64, &
                                      10.0_real64, 220, .true.), 170, &
                   'log parametrized SVG y zero span midpoint')
    call check_int(parametrized_svg_y(20.0_real64, 9.0_real64, &
                                      44.0_real64, 220), &
                   parametrized_svg_y(20.0_real64, 9.0_real64, &
                                      44.0_real64, 220, .false.), &
                   'log parametrized SVG y absent equals false')
    call check_int(parametrized_svg_y(10.0_real64, 9.0_real64, &
                                      44.0_real64, 220, .false.), 218, &
                   'log parametrized SVG y false keeps linear')
    call check_int(parametrized_svg_y(-50.0_real64, -100.0_real64, &
                                      100.0_real64, 220, .true.), &
                   parametrized_svg_y(-50.0_real64, -100.0_real64, &
                                      100.0_real64, 220, .false.), &
                   'log SVG y negative value linear fallback')
    call check_int(parametrized_svg_y(1.0_real64, 0.0_real64, &
                                      10.0_real64, 220, .true.), &
                   parametrized_svg_y(1.0_real64, 0.0_real64, &
                                      10.0_real64, 220, .false.), &
                   'log SVG y zero minimum linear fallback')
    call check_int(parametrized_svg_y(0.0_real64, 0.0_real64, &
                                      10.0_real64, 220, .true.), &
                   parametrized_svg_y(0.0_real64, 0.0_real64, &
                                      10.0_real64, 220, .false.), &
                   'log SVG y zero value linear fallback')
    call check_int(parametrized_svg_y(nan_value, 1.0_real64, &
                                      100.0_real64, 220, .true.), &
                   parametrized_svg_y(nan_value, 1.0_real64, &
                                      100.0_real64, 220, .false.), &
                   'log SVG y non-finite value linear fallback')
    call check_int(parametrized_svg_y(10.0_real64, -inf_value, &
                                      100.0_real64, 220, .true.), &
                   parametrized_svg_y(10.0_real64, -inf_value, &
                                      100.0_real64, 220, .false.), &
                   'log SVG y non-finite minimum linear fallback')
    call check_int(parametrized_svg_y(10.0_real64, 1.0_real64, &
                                      inf_value, 220, .true.), &
                   parametrized_svg_y(10.0_real64, 1.0_real64, &
                                      inf_value, 220, .false.), &
                   'log SVG y non-finite maximum linear fallback')
    previous = parametrized_svg_y(1.0_real64, 1.0_real64, 100.0_real64, &
                                  220, .true.)
    do i = 2, 100
       current = parametrized_svg_y(real(i, real64), 1.0_real64, &
                                    100.0_real64, 220, .true.)
       call check_true(current <= previous, &
                        'log parametrized SVG y monotonic')
       previous = current
    end do

    call build_parametrized_fixture(data)
    linear_text = render_terminal_parametrized(data)
    text = render_terminal_parametrized(data, log_y=.false.)
    call check_text(linear_text, text, &
                    'log parametrized terminal absent equals explicit false')
    call check_text(render_terminal_parametrized(data, .false.), linear_text, &
                    'log parametrized terminal positional false equals linear')
    text = render_terminal_parametrized(data, log_y=.true.)
    call check_true(text /= linear_text, &
                    'log parametrized terminal columns differ from linear')
    call check_int(count_substring(text, achar(10)), &
                   count_substring(linear_text, achar(10)), &
                   'log parametrized terminal line count unchanged')
    call check_true(index(text, &
         'Parametrized (parameter: p, metric: time_wall_clock):') > 0, &
         'log parametrized terminal header unchanged')
    call check_true(index(text, '  File: a.json') > 0, &
                    'log parametrized terminal file a unchanged')
    call check_true(index(text, '  File: b.json') > 0, &
                    'log parametrized terminal file b unchanged')
    call check_true(index(text, &
         '      parameter=1.000000E+000 mean=1.000000E+001 ' // &
         'stddev=1.000000E+000') > 0, &
         'log parametrized terminal first labels unchanged')
    call check_true(index(text, &
         '      parameter=4.000000E+000 mean=4.000000E+001 ' // &
         'stddev=4.000000E+000') > 0, &
         'log parametrized terminal last labels unchanged')
    call check_true(index(text, &
         '      plot [--*-............................]') > 0, &
         'log parametrized terminal first plot columns')
    call check_true(index(text, &
         '      plot [.............--*--..............]') > 0, &
         'log parametrized terminal second plot columns')
    call check_true(index(text, &
         '      plot [.....................--*--......]') > 0, &
         'log parametrized terminal third plot columns')
    call check_true(index(text, &
         '      plot [...........................--*--]') > 0, &
         'log parametrized terminal fourth plot columns')
    call check_text(render_terminal_parametrized(data, log_y=.true.), text, &
                    'log parametrized terminal deterministic')

    linear_svg = render_svg_parametrized(data)
    svg = render_svg_parametrized(data, log_y=.false.)
    call check_text(linear_svg, svg, &
                    'log parametrized SVG absent equals explicit false')
    explicit_false_svg = render_svg_parametrized(data, log_x=.false., &
                                                 log_y=.false.)
    call check_text(linear_svg, explicit_false_svg, &
                    'log parametrized SVG keyword false equals linear')
    log_svg = render_svg_parametrized(data, log_y=.true.)
    call check_true(log_svg /= linear_svg, &
                    'log parametrized SVG y positions differ from linear')
    call check_int(count_substring(log_svg, '<g>'), &
                   count_substring(linear_svg, '<g>'), &
                   'log parametrized SVG group count unchanged')
    call check_int(count_substring(log_svg, '<line '), &
                   count_substring(linear_svg, '<line '), &
                   'log parametrized SVG line count unchanged')
    call check_int(count_substring(log_svg, '<circle '), &
                   count_substring(linear_svg, '<circle '), &
                   'log parametrized SVG circle count unchanged')
    call check_int(count_substring(log_svg, '<text '), &
                   count_substring(linear_svg, '<text '), &
                   'log parametrized SVG text count unchanged')
    call check_int(count_substring(log_svg, '<rect '), &
                   count_substring(linear_svg, '<rect '), &
                   'log parametrized SVG rect count unchanged')
    call check_true(index(log_svg, &
         'width="800" height="550" viewBox="0 0 800 550"') > 0, &
         'log parametrized SVG geometry unchanged')
    call check_true(index(log_svg, &
         '<title>hyperfart-plot parametrized: p vs time_wall_clock</title>') > 0, &
         'log parametrized SVG title unchanged')
    call check_true(index(log_svg, 'points=2') > 0 .and. &
         index(log_svg, 'x_min=') == 0, &
         'log parametrized SVG counts-only metadata')
    call check_true(index(log_svg, &
         'Parameter: p Metric: time_wall_clock') > 0, &
         'log parametrized SVG parameter metric label unchanged')
    call check_true(index(log_svg, 'parameter=') == 0 .and. &
         index(log_svg, 'command=') == 0, &
         'log parametrized SVG omits point labels')
    call check_true(index(log_svg, &
         '<text x="66" y="253" font-size="10" fill="#000000" ' // &
         'text-anchor="end">9 s</text>') > 0, &
         'log parametrized SVG lower y tick')
    call check_true(index(log_svg, &
         '<text x="66" y="153" font-size="10" fill="#000000" ' // &
         'text-anchor="end">44 s</text>') > 0, &
         'log parametrized SVG upper y tick')
    call check_true(index(log_svg, &
         '<text x="66" y="228" font-size="10" fill="#000000" ' // &
         'text-anchor="end">13.3827 s</text>') > 0, &
         'log parametrized SVG log-spaced y tick label')
    call check_true(index(log_svg, &
         '<line x1="72" y1="250" x2="72" y2="238" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log parametrized SVG first errorbar y positions')
    call check_true(index(log_svg, &
         '<line x1="72" y1="238" x2="77" y2="238" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log parametrized SVG first high cap y position')
    call check_true(index(log_svg, &
         '<circle cx="72" cy="244" r="3" fill="#4c72b0"/>') > 0, &
         'log parametrized SVG first point y position')
    call check_true(index(log_svg, &
         '<line x1="301" y1="207" x2="301" y2="194" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log parametrized SVG second errorbar y positions')
    call check_true(index(log_svg, &
         '<circle cx="301" cy="200" r="3" fill="#4c72b0"/>') > 0, &
         'log parametrized SVG second point y position')
    call check_true(index(log_svg, &
         '<line x1="301" y1="421" x2="301" y2="409" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log parametrized SVG third errorbar y positions')
    call check_true(index(log_svg, &
         '<circle cx="301" cy="415" r="3" fill="#4c72b0"/>') > 0, &
         'log parametrized SVG third point y position')
    call check_true(index(log_svg, &
         '<line x1="760" y1="403" x2="760" y2="390" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log parametrized SVG fourth errorbar y positions')
    call check_true(index(log_svg, &
         '<circle cx="760" cy="397" r="3" fill="#4c72b0"/>') > 0, &
         'log parametrized SVG fourth point y position')
    call check_int(count_substring(log_svg, 'cx="301"'), 2, &
                   'log parametrized SVG gutter-shifted shared x')
    call check_true(index(log_svg, '<circle cx="72" cy="430"') == 0, &
                    'log parametrized SVG linear point y replaced')
    call check_text(render_svg_parametrized(data, log_y=.true.), log_svg, &
                    'log parametrized SVG deterministic')

    combined_data = data
    combined_data%files(1)%points(1)%parameter = 1.0_real64
    combined_data%files(1)%points(2)%parameter = 10.0_real64
    combined_data%files(2)%points(1)%parameter = 10.0_real64
    combined_data%files(2)%points(2)%parameter = 100.0_real64
    combined_data%x_min = 1.0_real64
    combined_data%x_max = 100.0_real64
    combined_svg = render_svg_parametrized(combined_data, log_x=.true., &
                                           log_y=.true.)
    call check_true(combined_svg /= linear_svg, &
                    'log x and log y combined differ from linear')
    call check_true(index(combined_svg, &
         '<circle cx="72" cy="244" r="3" fill="#4c72b0"/>') > 0, &
         'log x and log y first point both mapped')
    call check_true(index(combined_svg, &
         '<circle cx="416" cy="200" r="3" fill="#4c72b0"/>') > 0, &
         'log x and log y second point both mapped')
    call check_true(index(combined_svg, &
         '<line x1="416" y1="207" x2="416" y2="194" ' // &
         'stroke="#333333" stroke-width="1"/>') > 0, &
         'log x and log y second errorbar both mapped')
    call check_true(index(combined_svg, &
         '<circle cx="416" cy="415" r="3" fill="#4c72b0"/>') > 0, &
         'log x and log y third point both mapped')
    call check_true(index(combined_svg, &
         '<circle cx="760" cy="397" r="3" fill="#4c72b0"/>') > 0, &
         'log x and log y fourth point both mapped')
    call check_text(render_svg_parametrized(combined_data, log_x=.true., &
                                            log_y=.true.), combined_svg, &
                    'log x and log y combined deterministic')
  end subroutine test_parametrized_log_y

  subroutine build_parametrized_fixture(data)
    type(parametrized_data_t), intent(out) :: data

    data = parametrized_data_t()
    data%metric = 'time_wall_clock'
    data%parameter_name = 'p'
    data%file_count = 2
    data%point_count = 4
    allocate(data%files(2))
    data%files(1)%path = 'a.json'
    data%files(1)%svg_label = 'a.json'
    allocate(data%files(1)%points(2))
    data%files(1)%points(1)%command = 'a-one'
    data%files(1)%points(1)%parameter = 1.0_real64
    data%files(1)%points(1)%mean = 10.0_real64
    data%files(1)%points(1)%stddev = 1.0_real64
    data%files(1)%points(2)%command = 'a-two'
    data%files(1)%points(2)%parameter = 2.0_real64
    data%files(1)%points(2)%mean = 20.0_real64
    data%files(1)%points(2)%stddev = 2.0_real64
    data%files(2)%path = 'b.json'
    data%files(2)%svg_label = 'b.json'
    allocate(data%files(2)%points(2))
    data%files(2)%points(1)%command = 'b-one'
    data%files(2)%points(1)%parameter = 2.0_real64
    data%files(2)%points(1)%mean = 30.0_real64
    data%files(2)%points(1)%stddev = 3.0_real64
    data%files(2)%points(2)%command = 'b-two'
    data%files(2)%points(2)%parameter = 4.0_real64
    data%files(2)%points(2)%mean = 40.0_real64
    data%files(2)%points(2)%stddev = 4.0_real64
    data%x_min = 1.0_real64
    data%x_max = 4.0_real64
    data%y_min = 9.0_real64
    data%y_max = 44.0_real64
  end subroutine build_parametrized_fixture

  subroutine build_parametrized_collision(data)
    type(parametrized_data_t), intent(out) :: data

    data = parametrized_data_t()
    data%metric = 'time_wall_clock'
    data%parameter_name = 'p'
    data%file_count = 1
    data%point_count = 1
    allocate(data%files(1))
    data%files(1)%path = 'c.json'
    data%files(1)%svg_label = 'c.json'
    allocate(data%files(1)%points(1))
    data%files(1)%points(1)%command = 'collision'
    data%files(1)%points(1)%parameter = 0.0_real64
    data%files(1)%points(1)%mean = 2.0_real64
    data%files(1)%points(1)%stddev = 0.2_real64
    data%x_min = 0.0_real64
    data%x_max = 0.0_real64
    data%y_min = 0.0_real64
    data%y_max = 10.0_real64
  end subroutine build_parametrized_collision

  subroutine build_parametrized_zero(data)
    type(parametrized_data_t), intent(out) :: data

    data = parametrized_data_t()
    data%metric = 'time_wall_clock'
    data%parameter_name = 'p'
    data%file_count = 1
    data%point_count = 1
    allocate(data%files(1))
    data%files(1)%path = 'one.json'
    data%files(1)%svg_label = 'one.json'
    allocate(data%files(1)%points(1))
    data%files(1)%points(1)%command = 'only'
    data%files(1)%points(1)%parameter = 5.0_real64
    data%files(1)%points(1)%mean = 7.0_real64
    data%files(1)%points(1)%stddev = 0.0_real64
    data%x_min = 5.0_real64
    data%x_max = 5.0_real64
    data%y_min = 7.0_real64
    data%y_max = 7.0_real64
  end subroutine build_parametrized_zero

  subroutine fill_comparison(data, metric, commands, paths, means)
    type(comparison_data_t), intent(out) :: data
    character(len=*), intent(in) :: metric
    character(len=*), intent(in) :: commands(:), paths(:)
    real(real64), intent(in) :: means(:,:)
    integer :: c, f

    data%metric = metric
    data%command_count = size(commands)
    data%file_count = size(paths)
    allocate(data%commands(data%command_count))
    allocate(data%paths(data%file_count))
    allocate(data%svg_paths(data%file_count))
    allocate(data%means(data%command_count, data%file_count))
    do c = 1, data%command_count
       data%commands(c)%text = trim(commands(c))
    end do
    do f = 1, data%file_count
       data%paths(f)%text = trim(paths(f))
       data%svg_paths(f)%text = file_basename(trim(paths(f)))
    end do
    data%means = means
    data%global_min_mean = minval(means)
    data%global_max_mean = maxval(means)
  end subroutine fill_comparison

  subroutine build_progression(prog, values, width, enabled)
    type(progression_t), intent(out) :: prog
    real(real64), intent(in) :: values(:)
    integer, intent(in) :: width
    logical, intent(in) :: enabled
    integer :: i

    prog = progression_t()
    prog%sample_count = size(values)
    allocate(prog%values(size(values)))
    prog%values = values
    prog%minimum = values(1)
    prog%maximum = values(1)
    do i = 2, size(values)
       if (values(i) < prog%minimum) prog%minimum = values(i)
       if (values(i) > prog%maximum) prog%maximum = values(i)
    end do
    prog%moving_average_enabled = enabled
    if (enabled) then
       prog%moving_average_width = width
       call compute_moving_average(values, width, prog%average)
    else
       prog%moving_average_width = 0
    end if
  end subroutine build_progression

  subroutine test_svg_labels_and_axes()
    type(parametrized_data_t) :: pdata
    type(comparison_data_t) :: cdata
    type(progression_t) :: prog
    type(command_progression_t) :: items(1)
    character(len=:), allocatable :: svg, text
    character(len=1), parameter :: nl = achar(10)
    character(len=64) :: metric_list(5)
    character(len=16) :: lower_label(5), upper_label(5)
    character(len=8) :: commands(1)
    character(len=24) :: paths(2)
    real(real64) :: means(1, 2)
    integer :: m

    call check_text(file_basename('a.json'), 'a.json', &
         'file basename relative')
    call check_text(file_basename('/tmp/dir/a.json'), 'a.json', &
         'file basename absolute')
    call check_text(file_basename('a/b/c.json'), 'c.json', &
         'file basename nested')
    call check_text(file_basename('dir/'), 'dir/', &
         'file basename trailing slash preserved')
    call check_text(file_basename(''), '', 'file basename empty')
    call check_text(file_basename('/a & <b>.json'), 'a & <b>.json', &
         'file basename preserves special bytes')
    call check_text(file_basename('a//b'), 'b', &
         'file basename repeated slash')

    call build_parametrized_fixture(pdata)
    pdata%files(1)%path = '/abs/dir/a.json'
    pdata%files(2)%path = '/abs/dir/b.json'
    text = render_terminal_parametrized(pdata)
    svg = render_svg_parametrized(pdata)
    call check_true(index(text, '  File: /abs/dir/a.json' // nl) > 0, &
         'parametrized terminal keeps absolute path')
    call check_true(index(svg, 'File: a.json') > 0, &
         'parametrized svg default basename label')
    call check_true(index(svg, '/abs/dir') == 0, &
         'parametrized svg omits absolute path')
    pdata%files(1)%svg_label = 'custom title'
    svg = render_svg_parametrized(pdata)
    text = render_terminal_parametrized(pdata)
    call check_true(index(svg, 'File: custom title') > 0, &
         'parametrized svg uses supplied title label')
    call check_true(index(text, '  File: /abs/dir/a.json' // nl) > 0, &
         'parametrized terminal path independent of svg label')
    pdata%files(1)%path = 'T1'
    pdata%files(1)%svg_label = 'T1'
    pdata%files(2)%path = 'T2'
    pdata%files(2)%svg_label = 'T2'
    text = render_terminal_parametrized(pdata)
    svg = render_svg_parametrized(pdata)
    call check_true(index(text, '  File: T1' // nl) > 0, &
         'parametrized terminal titles override')
    call check_true(index(svg, 'File: T1') > 0 .and. &
         index(svg, 'File: T2') > 0, &
         'parametrized svg titles override')

    commands(1) = 'echo one'
    paths(1) = '/abs/dir/c1.json'
    paths(2) = '/abs/dir/c2.json'
    means(1, 1) = 2.0_real64
    means(1, 2) = 4.0_real64
    call fill_comparison(cdata, 'time_wall_clock', commands, paths, means)
    text = render_terminal_comparison(cdata)
    svg = render_svg_comparison(cdata)
    call check_true(index(text, '    /abs/dir/c1.json  ') > 0, &
         'comparison terminal keeps absolute path')
    call check_true(index(svg, '1: c1.json') > 0 .and. &
         index(svg, '2: c2.json') > 0, &
         'comparison svg default basename labels')
    call check_true(index(svg, '/abs/dir') == 0, &
         'comparison svg omits absolute path')
    cdata%svg_paths(1)%text = 'custom label'
    svg = render_svg_comparison(cdata)
    text = render_terminal_comparison(cdata)
    call check_true(index(svg, '1: custom label') > 0, &
         'comparison svg uses supplied label')
    call check_true(index(text, '    /abs/dir/c1.json  ') > 0, &
         'comparison terminal path independent of svg label')
    cdata%paths(1)%text = 'A'
    cdata%svg_paths(1)%text = 'A'
    cdata%paths(2)%text = 'B'
    cdata%svg_paths(2)%text = 'B'
    text = render_terminal_comparison(cdata)
    svg = render_svg_comparison(cdata)
    call check_true(index(text, '    A  2.0000000000000000E+000 |') > 0, &
         'comparison terminal benchmark names override')
    call check_true(index(svg, '1: A') > 0 .and. index(svg, '2: B') > 0, &
         'comparison svg benchmark names override')

    call build_progression(prog, [1.0_real64, 2.0_real64, 3.0_real64, &
                                  4.0_real64, 5.0_real64], 3, .true.)
    items(1)%command = 'unit-probe'
    items(1)%prog = prog
    metric_list(1) = 'time_wall_clock'
    lower_label(1) = '1 s'
    upper_label(1) = '5 s'
    metric_list(2) = 'Wall-clock time [s]'
    lower_label(2) = '1 s'
    upper_label(2) = '5 s'
    metric_list(3) = 'memory_peak_resident'
    lower_label(3) = '1 B'
    upper_label(3) = '5 B'
    metric_list(4) = 'Peak resident memory [MiB]'
    lower_label(4) = '1 MiB'
    upper_label(4) = '5 MiB'
    metric_list(5) = 'cpu_cycles'
    lower_label(5) = '1'
    upper_label(5) = '5'
    do m = 1, 5
       svg = render_svg_progression(trim(metric_list(m)), items)
       call check_true(index(svg, &
            'text-anchor="end">' // trim(lower_label(m)) // '</text>') > 0, &
            'progression svg reference unit lower tick ' // &
            trim(metric_list(m)))
       call check_true(index(svg, &
            'text-anchor="end">' // trim(upper_label(m)) // '</text>') > 0, &
            'progression svg reference unit upper tick ' // &
            trim(metric_list(m)))
    end do
    svg = render_svg_progression('cpu_cycles', items)
    call check_true(index(svg, ' B</text>') == 0 .and. &
         index(svg, ' s</text>') == 0, &
         'progression svg counter has no unit suffix')

    call render_svg_huge_and_log_checks()
  end subroutine test_svg_labels_and_axes

  subroutine render_svg_huge_and_log_checks()
    type(progression_t) :: prog
    type(command_progression_t) :: items(1)
    type(parametrized_data_t) :: pdata
    character(len=:), allocatable :: svg, svg_repeat, text
    character(len=1), parameter :: nl = achar(10)

    call build_progression(prog, [5.0_real64, 5.0_real64], 0, .false.)
    items(1)%command = 'flat'
    items(1)%prog = prog
    svg = render_svg_progression('time_wall_clock', items)
    call check_int(count_substring(svg, 'text-anchor="end"'), 1, &
         'progression zero span single y tick')
    call check_true(index(svg, '>5 s</text>') > 0, &
         'progression zero span midpoint label with unit')

    call build_progression(prog, [1.0e100_real64, 1.0e101_real64], 0, &
                           .false.)
    items(1)%command = 'huge'
    items(1)%prog = prog
    svg = render_svg_progression('time_wall_clock', items)
    svg_repeat = render_svg_progression('time_wall_clock', items)
    call check_text(svg, svg_repeat, &
         'progression huge values deterministic')
    call check_int(count_substring(svg, 'text-anchor="end"'), 0, &
         'progression huge values omit y tick labels')
    call check_true(index(svg, '100000000000000') == 0, &
         'progression huge values omit huge text')
    call check_int(count_substring(svg, '<line '), 2, &
         'progression huge values keep axes')
    call check_true(index(svg, '>1</text>') > 0 .and. &
         index(svg, '>2</text>') > 0, &
         'progression huge values keep index ticks')
    call check_true(svg(len(svg):len(svg)) == nl, &
         'progression huge svg ends with newline')
    call check_true(index(svg, '<script') == 0, &
         'progression huge svg no script')

    call build_parametrized_fixture(pdata)
    pdata%files(1)%points(1)%parameter = 1.0_real64
    pdata%files(1)%points(2)%parameter = 10.0_real64
    pdata%files(2)%points(1)%parameter = 10.0_real64
    pdata%files(2)%points(2)%parameter = 100.0_real64
    pdata%x_min = 1.0_real64
    pdata%x_max = 100.0_real64
    pdata%y_min = 1.0_real64
    pdata%y_max = 100.0_real64
    svg = render_svg_parametrized(pdata, log_x=.true., log_y=.true.)
    call check_true(index(svg, &
         '<text x="66" y="253" font-size="10" fill="#000000" ' // &
         'text-anchor="end">1 s</text>') > 0, &
         'log-xy lower y tick label')
    call check_true(index(svg, &
         'text-anchor="end">31.6228 s</text>') > 0, &
         'log-xy log-spaced y tick label')
    call check_true(index(svg, &
         '<text x="244" y="266" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">3.1623</text>') > 0, &
         'log-xy log-spaced x tick label')
    call check_true(index(svg, &
         '<text x="416" y="266" font-size="10" fill="#000000" ' // &
         'text-anchor="middle">10</text>') > 0, &
         'log-xy x decade tick label')
    text = render_terminal_parametrized(pdata, log_y=.true.)
    call check_true(index(text, '  File: a.json') > 0, &
         'log-xy terminal output unaffected by gutter')
    call check_true(index(svg, 'File: a.json') > 0, &
         'log-xy svg basename label')
  end subroutine render_svg_huge_and_log_checks

  pure integer function max_line_length(text) result(max_length)
    character(len=*), intent(in) :: text
    integer :: i, current, code

    max_length = 0
    current = 0
    do i = 1, len(text)
       code = ichar(text(i:i))
       if (code == 10) then
          if (current > max_length) max_length = current
          current = 0
       else
          current = current + 1
       end if
    end do
    if (current > max_length) max_length = current
  end function max_line_length

  pure logical function all_ascii(text)
    character(len=*), intent(in) :: text
    integer :: i, code

    all_ascii = .true.
    do i = 1, len(text)
       code = ichar(text(i:i))
       if (code == 10) cycle
       if (code < 32 .or. code > 126) then
          all_ascii = .false.
          return
       end if
    end do
  end function all_ascii

  pure function count_substring(text, needle) result(count)
    character(len=*), intent(in) :: text, needle
    integer :: count, start, pos

    count = 0
    if (len(needle) == 0) return
    pos = 1
    do
       start = index(text(pos:), needle)
       if (start == 0) exit
       count = count + 1
       pos = pos + start + len(needle) - 1
    end do
  end function count_substring

  function hyperfine_fixture() result(text)
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)

    text = '{' // nl // &
         '  "schema_version": 2,' // nl // &
         '  "metadata": {' // nl // &
         '    "hyperfine_version": "2.0.0",' // nl // &
         '    "start_time": "2026-01-01T00:00:00Z",' // nl // &
         '    "platform": {"os": "Linux", "architecture": "x86_64", ' // &
         '"flags": [true, false, null], "nested": {"ok": true}}' // nl // &
         '  },' // nl // &
         '  "primary_metric": "time_wall_clock",' // nl // &
         '  "results": [' // nl // &
         '    {' // nl // &
         '      "command": "a \"quoted\" \\ command",' // nl // &
         '      "name": "escaped",' // nl // &
         '      "measurements": [' // nl // &
         '        {"time_wall_clock": {"value": 1.5e-3, "unit": "second"}, ' // &
         '"memory_peak_resident": {"value": 1024.0, "unit": "byte"}, ' // &
         '"cpu_cycles": {"value": 123}, "exit_code": 0},' // nl // &
         '        {"time_wall_clock": {"value": 2.5E-3, "unit": "second"}, ' // &
         '"memory_peak_resident": {"value": 2048.0, "unit": "byte"}, ' // &
         '"cpu_cycles": {"value": 456}, "exit_code": 0}' // nl // &
         '      ],' // nl // &
         '      "summary": {"time_wall_clock": {"unit": "second", "count": 2, ' // &
         '"mean": 0.002, "stddev": 0.0007071067811865476, "median": 0.002, ' // &
         '"min": 0.0015, "max": 0.0025}}' // nl // &
         '    },' // nl // &
         '    {' // nl // &
         '      "command": "line1\nline2\t\\\/caf\u00e9",' // nl // &
         '      "measurements": [' // nl // &
         '        {"time_wall_clock": {"value": -1.0e+2, "unit": "second"}, ' // &
         '"exit_code": 1},' // nl // &
         '        {"time_wall_clock": {"value": 0.0, "unit": "second"}, ' // &
         '"exit_code": 1}' // nl // &
         '      ],' // nl // &
         '      "summary": {}' // nl // &
         '    }' // nl // &
         '  ]' // nl // &
         '}'
  end function hyperfine_fixture

  function hyperfart_fixture() result(text)
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)

    text = '{' // nl // &
         '  "schema_version": 2,' // nl // &
         '  "metadata": {"hyperfart_version": "0.1.0", ' // &
         '"platform": {"os": "Linux", "architecture": "x86_64"}},' // nl // &
         '  "primary_metric": "memory_peak_resident",' // nl // &
         '  "results": [' // nl // &
         '    {"command": "emoji \uD83D\uDE00 \u0041", "measurements": [' // nl // &
         '      {"memory_peak_resident": {"value": 1024.0, "unit": "byte"}, ' // &
         '"time_wall_clock": {"value": 0.1, "unit": "second"}},' // nl // &
         '      {"memory_peak_resident": {"value": 4096.0, "unit": "byte"}, ' // &
         '"time_wall_clock": {"value": 0.3, "unit": "second"}}' // nl // &
         '    ]},' // nl // &
         '    {"command": "other", "measurements": [' // nl // &
         '      {"memory_peak_resident": {"value": 2048.0, "unit": "byte"}, ' // &
         '"time_wall_clock": {"value": 0.2, "unit": "second"}},' // nl // &
         '      {"memory_peak_resident": {"value": 3072.0, "unit": "byte"}, ' // &
         '"time_wall_clock": {"value": 0.4, "unit": "second"}}' // nl // &
         '    ]}' // nl // &
         '  ]' // nl // &
         '}'
  end function hyperfart_fixture

  function parameter_export(parameters_json) result(text)
    character(len=*), intent(in) :: parameters_json
    character(len=:), allocatable :: text

    if (len(parameters_json) == 0) then
       text = '{"schema_version": 2, ' // &
            '"metadata": {"hyperfine_version": "2.0.0"}, ' // &
            '"primary_metric": "time_wall_clock", ' // &
            '"results": [{"command": "a", ' // &
            '"measurements": [' // &
            '{"time_wall_clock": {"value": 1.0}}]}]}'
    else
       text = '{"schema_version": 2, ' // &
            '"metadata": {"hyperfine_version": "2.0.0"}, ' // &
            '"primary_metric": "time_wall_clock", ' // &
            '"results": [{"command": "a", ' // &
            '"parameters": ' // parameters_json // ', ' // &
            '"measurements": [' // &
            '{"time_wall_clock": {"value": 1.0}}]}]}'
    end if
  end function parameter_export

  function minimal_export(schema_token) result(text)
    character(len=*), intent(in) :: schema_token
    character(len=:), allocatable :: text

    text = '{"schema_version": ' // schema_token // ', ' // &
         '"metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", ' // &
         '"results": [{"command": "a", "measurements": [' // &
         '{"time_wall_clock": {"value": 1.0}}, ' // &
         '{"time_wall_clock": {"value": 2.0}}]}]}'
  end function minimal_export

  function minimal_export_with_extra(extra_value) result(text)
    character(len=*), intent(in) :: extra_value
    character(len=:), allocatable :: text

    text = '{"schema_version": 2, ' // &
         '"metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", ' // &
         '"results": [{"command": "a", "measurements": [' // &
         '{"time_wall_clock": {"value": 1.0}}]}], ' // &
         '"extra": ' // extra_value // '}'
  end function minimal_export_with_extra

  function export_with_command(command_token) result(text)
    character(len=*), intent(in) :: command_token
    character(len=:), allocatable :: text

    text = '{"schema_version": 2, ' // &
         '"metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", ' // &
         '"results": [{"command": ' // command_token // ', ' // &
         '"measurements": [{"time_wall_clock": {"value": 1.0}}]}]}'
  end function export_with_command

  function export_with_metric_value(value_token) result(text)
    character(len=*), intent(in) :: value_token
    character(len=:), allocatable :: text

    text = '{"schema_version": 2, ' // &
         '"metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", ' // &
         '"results": [{"command": "a", "measurements": [' // &
         '{"time_wall_clock": {"value": ' // value_token // '}}]}]}'
  end function export_with_metric_value

  function mixed_nested(levels) result(text)
    integer, intent(in) :: levels
    character(len=:), allocatable :: text
    integer :: idx

    text = ''
    do idx = 1, levels
       if (mod(idx, 2) == 1) then
          text = text // '{"a":'
       else
          text = text // '['
       end if
    end do
    text = text // '1'
    do idx = levels, 1, -1
       if (mod(idx, 2) == 1) then
          text = text // '}'
       else
          text = text // ']'
       end if
    end do
  end function mixed_nested

  subroutine test_time_unit_helpers()
    call check_true(is_time_metric('time_wall_clock'), &
                    'time metric wall clock accepted')
    call check_true(is_time_metric('time_'), &
                    'time metric exact prefix accepted')
    call check_true(.not. is_time_metric('memory_peak_resident'), &
                    'non-time metric rejected')
    call check_true(.not. is_time_metric(''), 'empty metric rejected')
    call check_true(.not. is_time_metric('tim'), 'short metric rejected')
    call check_true(.not. is_time_metric('TIME_WALL_CLOCK'), &
                    'case-mismatched time metric rejected')
    call check_close(convert_time_value(1.25_real64, .false.), 1.25_real64, &
                     0.0_real64, 'seconds identity positive')
    call check_close(convert_time_value(0.0_real64, .false.), 0.0_real64, &
                     0.0_real64, 'seconds identity zero')
    call check_close(convert_time_value(-0.25_real64, .false.), &
                     -0.25_real64, 0.0_real64, 'seconds identity negative')
    call check_close(convert_time_value(1.25_real64, .true.), 1250.0_real64, &
                     0.0_real64, 'millisecond scaling positive')
    call check_close(convert_time_value(0.0_real64, .true.), 0.0_real64, &
                     0.0_real64, 'millisecond scaling zero')
    call check_close(convert_time_value(-0.25_real64, .true.), &
                     -250.0_real64, 0.0_real64, &
                     'millisecond scaling negative')
  end subroutine test_time_unit_helpers

  subroutine check_reference_metric_entry(name, expected_label, expected_unit, &
                                           expected_scale, expected_axis)
    character(len=*), intent(in) :: name, expected_label, expected_unit
    real(real64), intent(in) :: expected_scale
    character(len=*), intent(in) :: expected_axis
    logical :: found
    character(len=:), allocatable :: label, unit, axis_label
    real(real64) :: scale, direct_scale

    call reference_metric_info(name, found, label, unit, scale)
    call reference_metric_axis_label(name, found, axis_label)
    call check_true(found, 'reference metric found ' // name)
    call check_text(label, expected_label, 'reference label ' // name)
    call check_text(unit, expected_unit, 'reference unit ' // name)
    call check_close(scale, expected_scale, 0.0_real64, &
                     'reference scale ' // name)
    call check_text(axis_label, expected_axis, 'reference axis ' // name)
    call reference_metric_scale(name, found, direct_scale)
    call check_close(direct_scale, expected_scale, 0.0_real64, &
                     'reference scale helper ' // name)
  end subroutine check_reference_metric_entry

  subroutine test_reference_metric_table()
    logical :: found
    character(len=:), allocatable :: label, unit, axis_label, svg, text
    real(real64) :: scale
    real(real64) :: values(2)
    type(command_histogram_t) :: hitems(1)
    type(command_progression_t) :: pitems(1)
    type(command_whisker_t) :: witems(1)
    type(comparison_data_t) :: cdata
    type(parametrized_data_t) :: pdata

    call check_int(reference_metric_count, 10, 'reference metric table count')
    call check_reference_metric_entry('time_wall_clock', 'Wall-clock time', &
         's', 1.0_real64, 'Wall-clock time [s]')
    call check_reference_metric_entry('time_cpu', 'Total CPU time', &
         's', 1.0_real64, 'Total CPU time [s]')
    call check_reference_metric_entry('time_user', 'User CPU time', &
         's', 1.0_real64, 'User CPU time [s]')
    call check_reference_metric_entry('time_system', 'System CPU time', &
         's', 1.0_real64, 'System CPU time [s]')
    call check_reference_metric_entry('memory_peak_resident', &
         'Peak resident memory', 'MiB', 1048576.0_real64, &
         'Peak resident memory [MiB]')
    call check_reference_metric_entry('cpu_cycles', 'CPU cycles', &
         '', 1.0_real64, 'CPU cycles')
    call check_reference_metric_entry('instructions', &
         'Completed CPU instructions', '', 1.0_real64, &
         'Completed CPU instructions')
    call check_reference_metric_entry('cache_references', &
         'Cache references', '', 1.0_real64, 'Cache references')
    call check_reference_metric_entry('cache_misses', 'Cache misses', &
         '', 1.0_real64, 'Cache misses')
    call check_reference_metric_entry('branch_misses', &
         'Mispredicted branches', '', 1.0_real64, 'Mispredicted branches')

    call reference_metric_info('Memory_Peak_Resident', found, label, unit, &
                               scale)
    call check_true(.not. found, 'reference metric rejects uppercase')
    call reference_metric_info('TIME_WALL_CLOCK', found, label, unit, scale)
    call check_true(.not. found, 'reference metric rejects case variant')
    call reference_metric_info('time_wall_clock ', found, label, unit, scale)
    call check_true(.not. found, 'reference metric rejects trailing blank')
    call reference_metric_info('', found, label, unit, scale)
    call check_true(.not. found, 'reference metric rejects empty name')
    call reference_metric_axis_label('unknown', found, axis_label)
    call check_true(.not. found, 'reference axis label rejects unknown')
    call check_text(axis_label, '', 'reference unknown axis label empty')

    values = [1048576.0_real64, 2097152.0_real64]
    call reference_metric_scale_values('memory_peak_resident', found, values)
    call check_true(found, 'reference scale values memory found')
    call check_close(values(1), 1.0_real64, 0.0_real64, &
                     'reference scale values 1 MiB')
    call check_close(values(2), 2.0_real64, 0.0_real64, &
                     'reference scale values 2 MiB')
    values = [123.0_real64, 456.0_real64]
    call reference_metric_scale_values('cpu_cycles', found, values)
    call check_true(found, 'reference scale values counter found')
    call check_close(values(1), 123.0_real64, 0.0_real64, &
                     'reference scale values counter unchanged 1')
    call check_close(values(2), 456.0_real64, 0.0_real64, &
                     'reference scale values counter unchanged 2')
    values = [1.5_real64, 0.25_real64]
    call reference_metric_scale_values('time_wall_clock', found, values)
    call check_true(found, 'reference scale values time found')
    call check_close(values(1), 1.5_real64, 0.0_real64, &
                     'reference scale values time unchanged 1')
    call check_close(values(2), 0.25_real64, 0.0_real64, &
                     'reference scale values time unchanged 2')
    values = [7.0_real64, 8.0_real64]
    call reference_metric_scale_values('unknown', found, values)
    call check_true(.not. found, 'reference scale values rejects unknown')
    call check_close(values(1), 7.0_real64, 0.0_real64, &
                     'reference scale values unknown unchanged 1')
    call check_close(values(2), 8.0_real64, 0.0_real64, &
                     'reference scale values unknown unchanged 2')

    hitems(1)%command = 'cmd'
    call compute_histogram([0.0_real64, 1.0_real64, 2.0_real64], 2, &
                           hitems(1)%hist)
    svg = render_svg_histogram('Peak resident memory [MiB]', hitems)
    call check_true(index(svg, &
         '<title>hyperfart-plot histogram: Peak resident memory [MiB]</title>') > 0, &
         'reference histogram svg title')
    call check_true(index(svg, &
         'Metric: Peak resident memory [MiB]') > 0, &
         'reference histogram svg metric label')
    call check_true(index(svg, '0 MiB</text>') > 0, &
                    'reference histogram svg first tick MiB suffix')
    call check_true(index(svg, '2 MiB</text>') > 0, &
                    'reference histogram svg last tick MiB suffix')
    svg = render_svg_histogram('metric&<m>', hitems)
    call check_true(index(svg, 'Metric: metric&amp;&lt;m&gt;') > 0, &
                    'default histogram svg raw metric escaped')

    pitems(1)%command = 'cmd'
    pitems(1)%prog%sample_count = 2
    pitems(1)%prog%minimum = 0.0_real64
    pitems(1)%prog%maximum = 1.0_real64
    allocate(pitems(1)%prog%values(2))
    pitems(1)%prog%values = [0.0_real64, 1.0_real64]
    svg = render_svg_progression('Wall-clock time [s]', pitems)
    call check_true(index(svg, &
         '<title>hyperfart-plot progression: Wall-clock time [s]</title>') > 0, &
         'reference progression svg title')
    call check_true(index(svg, 'Metric: Wall-clock time [s]') > 0, &
                    'reference progression svg metric label')

    witems(1)%command = 'cmd'
    call compute_whisker([1.0_real64, 2.0_real64, 3.0_real64], &
                         witems(1)%whisk)
    svg = render_svg_whisker('CPU cycles', witems)
    call check_true(index(svg, &
         '<title>hyperfart-plot whisker: CPU cycles</title>') > 0, &
         'reference whisker svg title')
    call check_true(index(svg, 'Metric: CPU cycles') > 0, &
                    'reference whisker svg metric label')

    cdata%metric = 'Peak resident memory [MiB]'
    cdata%command_count = 1
    cdata%file_count = 1
    allocate(cdata%commands(1), cdata%paths(1), cdata%means(1, 1))
    cdata%commands(1)%text = 'cmd'
    cdata%paths(1)%text = 'a.json'
    cdata%means(1, 1) = 2048.0_real64
    cdata%global_min_mean = 2048.0_real64
    cdata%global_max_mean = 2048.0_real64
    text = render_terminal_comparison(cdata)
    call check_true(index(text, &
         'Comparison (metric: Peak resident memory [MiB]):') == 1, &
         'reference comparison terminal metric label')
    svg = render_svg_comparison(cdata)
    call check_true(index(svg, &
         '<title>hyperfart-plot comparison: Peak resident memory [MiB]</title>') > 0, &
         'reference comparison svg title')
    call check_true(index(svg, 'Metric: Peak resident memory [MiB]') > 0, &
                    'reference comparison svg metric label')
    call check_true(index(svg, &
         'files=1 metric=Peak resident memory [MiB]') > 0, &
         'reference comparison svg metric subtitle')

    pdata%metric = 'Peak resident memory [MiB]'
    pdata%parameter_name = 'threads'
    pdata%file_count = 1
    pdata%point_count = 1
    pdata%x_min = 1.0_real64
    pdata%x_max = 1.0_real64
    pdata%y_min = 1.0_real64
    pdata%y_max = 3.0_real64
    allocate(pdata%files(1))
    pdata%files(1)%path = 'a.json'
    allocate(pdata%files(1)%points(1))
    pdata%files(1)%points(1)%command = 'cmd'
    pdata%files(1)%points(1)%parameter = 1.0_real64
    pdata%files(1)%points(1)%mean = 2.0_real64
    pdata%files(1)%points(1)%stddev = 1.0_real64
    text = render_terminal_parametrized(pdata)
    call check_true(index(text, &
         'Parametrized (parameter: threads, metric: Peak resident memory [MiB]):') == 1, &
         'reference parametrized terminal metric label')
    svg = render_svg_parametrized(pdata)
    call check_true(index(svg, &
         '<title>hyperfart-plot parametrized: threads vs Peak resident memory [MiB]</title>') > 0, &
         'reference parametrized svg title')
    call check_true(index(svg, &
         'Parameter: threads Metric: Peak resident memory [MiB]') > 0, &
         'reference parametrized svg metric label')
  end subroutine test_reference_metric_table

  subroutine test_summary_json_helpers()
    type(summary_stats_t) :: stats
    type(percentiles_t) :: pct
    type(welch_result_t) :: welch
    type(comparison_data_t) :: cdata
    type(parametrized_data_t) :: pdata
    type(comparison_label_t) :: raw_paths(2)
    type(plot_document_t) :: doc
    character(len=:), allocatable :: text, expected, record, file_text, &
         doc_text, errmsg, comp_text, param_text
    character(len=1), parameter :: nl = achar(10)
    character(len=8) :: commands(2)
    character(len=12) :: cpaths(2)
    real(real64) :: means(2, 2), d_value, nan_value, inf_value
    logical :: ok, d_valid

    nan_value = ieee_value(0.0_real64, ieee_quiet_nan)
    inf_value = ieee_value(0.0_real64, ieee_positive_inf)

    text = 'a"b' // achar(92) // 'c' // achar(8) // achar(9) // achar(10) // &
           achar(11) // achar(12) // achar(13) // achar(1) // achar(31) // &
           char(233) // 'z'
    expected = '"a\"b\\c\b\t\n\u000b\f\r\u0001\u001f' // char(233) // 'z"'
    call check_text(json_string(text), expected, &
         'summary json string escaping and raw bytes')
    call check_text(json_escape('plain'), 'plain', &
         'summary json escape plain text')
    call check_text(json_escape(achar(127)), achar(127), &
         'summary json escape preserves DEL byte')
    call check_text(json_number(2.0_real64), &
         '2.0000000000000000E+000', 'summary json number positive')
    call check_text(json_number(-0.5_real64), &
         '-5.0000000000000000E-001', 'summary json number negative')
    call check_text(json_number(0.0_real64), &
         '0.0000000000000000E+000', 'summary json number zero')
    call check_text(json_number(nan_value), 'null', &
         'summary json number nonfinite nan is null')
    call check_text(json_number(inf_value), 'null', &
         'summary json number nonfinite inf is null')
    call check_text(json_integer(-3), '-3', 'summary json integer')
    call check_text(json_optional_number(1.5_real64, .false.), 'null', &
         'summary json invalid optional number is null')
    call check_text(json_optional_number(nan_value, .true.), 'null', &
         'summary json nonfinite optional number is null')
    call check_text(json_optional_number(1.5_real64, .true.), &
         '1.5000000000000000E+000', 'summary json valid optional number')

    call compute_summary([2.0_real64, 2.0_real64], stats)
    call compute_percentiles([2.0_real64, 2.0_real64], pct)
    call welch_t_test([2.0_real64, 2.0_real64], [3.0_real64, 3.0_real64], &
                      welch)
    call cohens_d_effect([2.0_real64, 2.0_real64], [3.0_real64, 3.0_real64], &
                         d_value, d_valid)
    record = json_command_record(1, 'cmd', stats, pct, welch, d_value, &
                                 d_valid, 0)
    expected = '{' // nl // &
         '  "index": 1,' // nl // &
         '  "display_name": "cmd",' // nl // &
         '  "count": 2,' // nl // &
         '  "mean": 2.0000000000000000E+000,' // nl // &
         '  "stddev": 0.0000000000000000E+000,' // nl // &
         '  "median": 2.0000000000000000E+000,' // nl // &
         '  "min": 2.0000000000000000E+000,' // nl // &
         '  "max": 2.0000000000000000E+000,' // nl // &
         '  "ci95_lower": 2.0000000000000000E+000,' // nl // &
         '  "ci95_upper": 2.0000000000000000E+000,' // nl // &
         '  "outliers": 0,' // nl // &
         '  "percentiles": {' // nl // &
         '    "p05": 2.0000000000000000E+000,' // nl // &
         '    "p25": 2.0000000000000000E+000,' // nl // &
         '    "p75": 2.0000000000000000E+000,' // nl // &
         '    "p95": 2.0000000000000000E+000,' // nl // &
         '    "iqr": 0.0000000000000000E+000' // nl // &
         '  },' // nl // &
         '  "welch": null,' // nl // &
         '  "cohens_d": null' // nl // &
         '}'
    call check_text(record, expected, &
         'summary json command record exact key order and null zero variance')
    call check_text(json_command_record(1, 'cmd', stats, pct, welch, &
                                        d_value, d_valid, 0), record, &
         'summary json command record deterministic')

    call compute_summary([1.0_real64], stats)
    call compute_percentiles([1.0_real64], pct)
    call welch_t_test([1.0_real64], [2.0_real64], welch)
    call cohens_d_effect([1.0_real64], [2.0_real64], d_value, d_valid)
    record = json_command_record(1, 'single', stats, pct, welch, d_value, &
                                 d_valid, 0)
    call check_true(index(record, '"ci95_lower": null,') > 0, &
                    'summary json single sample ci lower null')
    call check_true(index(record, '"ci95_upper": null,') > 0, &
                    'summary json single sample ci upper null')
    call check_true(index(record, '"welch": null,') > 0, &
                    'summary json single sample welch null')
    call check_true(index(record, '"cohens_d": null') > 0, &
                    'summary json single sample cohens null')

    text = '{"schema_version": 2, ' // &
         '"metadata": {"hyperfine_version": "2.0.0"}, ' // &
         '"primary_metric": "time_wall_clock", ' // &
         '"results": [' // &
         '{"command": "raw-one", "name": "  named display  ", ' // &
         '"measurements": [{"time_wall_clock": {"value": 1.0}}]}, ' // &
         '{"command": "raw-two", ' // &
         '"measurements": [{"time_wall_clock": {"value": 2.0}}]}' // &
         ']}'
    call parse_export_json(text, '', doc, ok, errmsg)
    call check_true(ok, 'summary json display name fixture parses')
    if (ok) then
       call compute_summary(doc%results(1)%values, stats)
       call compute_percentiles(doc%results(1)%values, pct)
       record = json_command_record(1, result_display_name(doc%results(1)), &
                                    stats, pct, welch, d_value, d_valid, 0)
       call check_true(index(record, '"display_name": "  named display  ",') > 0, &
                       'summary json keeps explicit display name')
       call compute_summary(doc%results(2)%values, stats)
       call compute_percentiles(doc%results(2)%values, pct)
       record = json_command_record(2, result_display_name(doc%results(2)), &
                                    stats, pct, welch, d_value, d_valid, 0)
       call check_true(index(record, '"display_name": "raw-two",') > 0, &
                       'summary json falls back to command')
    end if

    call compute_summary([2.0_real64, 2.0_real64], stats)
    call compute_percentiles([2.0_real64, 2.0_real64], pct)
    record = json_command_record(1, 'cmd', stats, pct, welch, d_value, &
                                 d_valid, 8)
    file_text = json_file_record('a.json', 2, 'hyperfine', '2.0.0', &
         'time_cpu', 'Total CPU time [s]', record, 4)
    doc_text = json_summary_document(file_text, '', '', .false., .false.)
    expected = '{' // nl // &
         '  "schema": "hyperfart-plot-summary/v1",' // nl // &
         '  "tool": "hyperfart-plot",' // nl // &
         '  "tool_version": "0.1.0",' // nl // &
         '  "files": [' // nl // &
         file_text // nl // &
         '  ]' // nl // &
         '}' // nl
    call check_text(doc_text, expected, &
         'summary json document exact key order indentation and trailing newline')
    call check_text(json_summary_document(file_text, '', '', .false., &
                                          .false.), doc_text, &
         'summary json document deterministic')

    commands = ['echo one', 'echo two']
    cpaths = ['/tmp/c1.json', '/tmp/c2.json']
    means = reshape([2.0_real64, 20.0_real64, 4.0_real64, 40.0_real64], &
                    [2, 2])
    call fill_comparison(cdata, 'time_wall_clock', commands, cpaths, means)
    cdata%paths(1)%text = 'baseline'
    cdata%paths(2)%text = 'candidate'
    raw_paths(1)%text = '/tmp/c1.json'
    raw_paths(2)%text = '/tmp/c2.json'
    comp_text = json_comparison_member('time_wall_clock', &
         'Wall-clock time [s]', cdata, raw_paths, 2)
    expected = '  "comparison": {' // nl // &
         '    "metric": "time_wall_clock",' // nl // &
         '    "metric_label": "Wall-clock time [s]",' // nl // &
         '    "commands": [' // nl // &
         '      "echo one",' // nl // &
         '      "echo two"' // nl // &
         '    ],' // nl // &
         '    "files": [' // nl // &
         '      {' // nl // &
         '        "path": "/tmp/c1.json",' // nl // &
         '        "label": "baseline",' // nl // &
         '        "means": [' // nl // &
         '          2.0000000000000000E+000,' // nl // &
         '          2.0000000000000000E+001' // nl // &
         '        ]' // nl // &
         '      },' // nl // &
         '      {' // nl // &
         '        "path": "/tmp/c2.json",' // nl // &
         '        "label": "candidate",' // nl // &
         '        "means": [' // nl // &
         '          4.0000000000000000E+000,' // nl // &
         '          4.0000000000000000E+001' // nl // &
         '        ]' // nl // &
         '      }' // nl // &
         '    ]' // nl // &
         '  }'
    call check_text(comp_text, expected, &
         'summary json comparison block exact layout')
    call check_text(json_comparison_member('time_wall_clock', &
         'Wall-clock time [s]', cdata, raw_paths, 2), comp_text, &
         'summary json comparison block deterministic')

    call build_parametrized_fixture(pdata)
    pdata%files(1)%path = 'baseline'
    pdata%files(2)%path = 'candidate'
    raw_paths(1)%text = './a.json'
    raw_paths(2)%text = './b.json'
    param_text = json_parametrized_member('time_wall_clock', &
         'Wall-clock time [s]', pdata, raw_paths, 2)
    expected = '  "parametrized": {' // nl // &
         '    "metric": "time_wall_clock",' // nl // &
         '    "metric_label": "Wall-clock time [s]",' // nl // &
         '    "parameter_name": "p",' // nl // &
         '    "files": [' // nl // &
         '      {' // nl // &
         '        "path": "./a.json",' // nl // &
         '        "label": "baseline",' // nl // &
         '        "points": [' // nl // &
         '          {' // nl // &
         '            "display_name": "a-one",' // nl // &
         '            "parameter": 1.0000000000000000E+000,' // nl // &
         '            "mean": 1.0000000000000000E+001,' // nl // &
         '            "stddev": 1.0000000000000000E+000' // nl // &
         '          },' // nl // &
         '          {' // nl // &
         '            "display_name": "a-two",' // nl // &
         '            "parameter": 2.0000000000000000E+000,' // nl // &
         '            "mean": 2.0000000000000000E+001,' // nl // &
         '            "stddev": 2.0000000000000000E+000' // nl // &
         '          }' // nl // &
         '        ]' // nl // &
         '      },' // nl // &
         '      {' // nl // &
         '        "path": "./b.json",' // nl // &
         '        "label": "candidate",' // nl // &
         '        "points": [' // nl // &
         '          {' // nl // &
         '            "display_name": "b-one",' // nl // &
         '            "parameter": 2.0000000000000000E+000,' // nl // &
         '            "mean": 3.0000000000000000E+001,' // nl // &
         '            "stddev": 3.0000000000000000E+000' // nl // &
         '          },' // nl // &
         '          {' // nl // &
         '            "display_name": "b-two",' // nl // &
         '            "parameter": 4.0000000000000000E+000,' // nl // &
         '            "mean": 4.0000000000000000E+001,' // nl // &
         '            "stddev": 4.0000000000000000E+000' // nl // &
         '          }' // nl // &
         '        ]' // nl // &
         '      }' // nl // &
         '    ]' // nl // &
         '  }'
    call check_text(param_text, expected, &
         'summary json parametrized block exact layout')
    call check_text(json_parametrized_member('time_wall_clock', &
         'Wall-clock time [s]', pdata, raw_paths, 2), param_text, &
         'summary json parametrized block deterministic')

    doc_text = json_summary_document(file_text, comp_text, param_text, &
                                     .true., .true.)
    call check_true(index(doc_text, &
         '  ],' // nl // '  "comparison": {') > 0, &
         'summary json comparison member follows files')
    call check_true(index(doc_text, &
         '  },' // nl // '  "parametrized": {') > 0, &
         'summary json parametrized member follows comparison')
    call check_true(doc_text(len(doc_text)-1:len(doc_text)) == '}' // nl, &
                    'summary json document single trailing newline')
    call check_true(index(doc_text, 'NaN') == 0 .and. &
                    index(doc_text, 'Infinity') == 0, &
                    'summary json document has no NaN or Infinity')
    call check_text(doc_text, json_summary_document(file_text, comp_text, &
         param_text, .true., .true.), &
         'summary json full document deterministic')
  end subroutine test_summary_json_helpers

  subroutine test_summary_tables()
    type(summary_stats_t) :: stats
    type(welch_result_t) :: welch
    type(summary_table_row_t), allocatable :: rows(:)
    character(len=:), allocatable :: text, expected, command_cell, sep
    character(len=:), allocatable :: cjk_cell, combining_cell, zwj_cell
    character(len=:), allocatable :: long_cell, long_value, long_unit
    character(len=1), parameter :: nl = achar(10)
    logical :: valid

    call check_text(format_human_number(0.0_real64), '0', &
         'human formatter zero')
    call check_text(format_human_number(-0.0_real64), '0', &
         'human formatter negative zero')
    call check_text(format_human_number(0.05074_real64), '0.05074', &
         'human formatter fixed five decimals')
    call check_text(format_human_number(0.001176_real64), '0.001176', &
         'human formatter fixed six decimals')
    call check_text(format_human_number(0.001_real64), '0.001', &
         'human formatter fixed threshold lower')
    call check_text(format_human_number(-0.05074_real64), '-0.05074', &
         'human formatter fixed negative')
    call check_text(format_human_number(30.0_real64), '30', &
         'human formatter trims trailing zeros and point')
    call check_text(format_human_number(0.000999_real64), '9.99E-04', &
         'human formatter scientific below threshold')
    call check_text(format_human_number(9.272e-29_real64), '9.272E-29', &
         'human formatter scientific small')
    call check_text(format_human_number(1.049e6_real64), '1.049E+06', &
         'human formatter scientific large')
    call check_text(format_human_number(1.0e6_real64), '1E+06', &
         'human formatter scientific trims mantissa zeros')
    call check_text(format_human_number(10000.0_real64), '1E+04', &
         'human formatter scientific threshold upper')
    call check_text(format_human_number(-1.049e6_real64), '-1.049E+06', &
         'human formatter scientific negative')
    call check_text(format_human_number(1234.4_real64), '1234', &
         'human formatter fixed four significant digits')
    call check_text(format_human_number(0.1_real64), '0.1', &
         'human formatter fixed trailing zero trim')

    call check_text(summary_unit_suffix('time_wall_clock', 'time_wall_clock', &
         .false., .false., .false., .false.), ' s', 'unit time default s')
    call check_text(summary_unit_suffix('time_wall_clock', 'time_wall_clock', &
         .false., .true., .false., .false.), ' s', 'unit time second s')
    call check_text(summary_unit_suffix('time_wall_clock', 'time_wall_clock', &
         .false., .true., .true., .false.), ' ms', 'unit time millisecond ms')
    call check_text(summary_unit_suffix('memory_peak_resident', &
         'memory_peak_resident', .false., .false., .false., .false.), ' B', &
         'unit raw memory bytes')
    call check_text(summary_unit_suffix('memory_peak_resident', &
         'Peak resident memory [MiB]', .true., .false., .false., .false.), &
         ' MiB', 'unit reference memory MiB')
    call check_text(summary_unit_suffix('cpu_cycles', 'CPU cycles', .true., &
         .false., .false., .false.), '', 'unit counter dimensionless')
    call check_text(summary_unit_suffix('custom', 'custom [µs]', .false., &
         .false., .false., .false.), ' µs', 'unit bracketed token verbatim')
    call check_text(summary_unit_suffix('time_wall_clock', &
         'Wall-clock time [s]', .true., .true., .true., .true.), '', &
         'unit dimensionless suppresses time suffix')

    call check_text(format_summary_real_cell(0.05074_real64, .true., &
         'time_wall_clock', 'time_wall_clock', .false., .false., .false., &
         .false.), '0.05074 s', 'cell time default seconds')
    call check_text(format_summary_real_cell(0.05074_real64, .true., &
         'time_wall_clock', 'time_wall_clock', .false., .true., .true., &
         .false.), '50.74 ms', 'cell time millisecond scaling')
    call check_text(format_summary_real_cell(0.05074_real64, .false., &
         'time_wall_clock', 'time_wall_clock', .false., .true., .true., &
         .false.), 'N/A', 'cell invalid value N/A without suffix')
    call check_text(format_summary_real_cell(2.0_real64, .true., &
         'memory_peak_resident', 'Peak resident memory [MiB]', .true., &
         .false., .false., .false.), '2 MiB', 'cell reference memory MiB')
    call check_text(format_summary_real_cell(2.0_real64, .true., &
         'cpu_cycles', 'CPU cycles', .true., .false., .false., .false.), &
         '2', 'cell counter no suffix')
    call check_text(format_summary_real_cell(12.5_real64, .true., 'custom', &
         'custom [µs]', .false., .false., .false., .false.), '12.5 µs', &
         'cell bracketed unit token')
    call check_text(format_summary_real_cell(2.0_real64, .true., &
         'time_wall_clock', 'Wall-clock time [ms]', .true., .true., .true., &
         .true.), '2', 'cell dimensionless no scale or suffix')

    allocate(rows(2))
    rows(1)%field = 'Count'
    rows(1)%value = '30'
    rows(2)%field = 'Mean'
    rows(2)%value = '0.05074 s'
    command_cell = '1: sleep 0.05'
    text = render_summary_table(command_cell, rows, unicode_display_width)
    expected = 'Command        Field  Value' // nl // &
         '-------------  -----  ---------' // nl // &
         '1: sleep 0.05  Count  30' // nl // &
         '               Mean   0.05074 s'
    call check_text(text, expected, 'summary table exact columns and rows')
    call check_text(render_summary_table(command_cell, rows, &
         unicode_display_width), text, 'summary table deterministic repeat')
    call check_true(index(text, ' ' // nl) == 0, &
         'summary table has no trailing spaces')
    sep = '-------------  -----  ---------'
    call check_true(index(text, nl // sep // nl) > 0, &
         'summary table ascii separator widths')

    stats = summary_stats_t()
    stats%count = 30
    stats%mean = 0.05074_real64
    stats%stddev = 0.001176_real64
    stats%median = 0.05049_real64
    stats%minimum = 0.05045_real64
    stats%maximum = 0.05693_real64
    stats%ci_lower = 0.0503_real64
    stats%ci_upper = 0.05118_real64
    stats%ci_valid = .true.
    stats%outliers = 3
    welch = welch_result_t()
    welch%valid = .true.
    welch%t = 45.49_real64
    welch%df = 29.33_real64
    welch%p = 9.272e-29_real64
    text = render_command_summary_table(command_cell, stats, welch, &
         11.75_real64, .true., 'time_wall_clock', 'time_wall_clock', &
         .false., .false., .false., .false., .false., &
         [0.05074_real64], unicode_display_width)
    call check_true(index(text, nl // command_cell // '  Count      30') > 0, &
         'command table command cell on first row')
    call check_true(index(text, nl // '               Mean       0.05074 s') > 0, &
         'command table continuation blank command cell')
    call check_true(index(text, nl // &
         '               Outliers   3') > 0, 'command table outliers integer')
    call check_true(index(text, 'P_05') == 0, 'command table no percentiles default')
    call check_true(index(text, 'WelchT') == 0, &
         'first command table no welch rows')
    call check_true(index(text, 'CohensD') == 0, &
         'first command table no cohens rows')

    text = render_command_summary_table(command_cell, stats, welch, &
         11.75_real64, .true., 'time_wall_clock', 'time_wall_clock', &
         .false., .false., .false., .true., .true., &
         [1.0_real64, 2.0_real64, 3.0_real64, 4.0_real64, 5.0_real64], &
         unicode_display_width)
    call check_true(index(text, 'P_05') > 0 .and. index(text, 'P_25') > 0 &
         .and. index(text, 'P_75') > 0 .and. index(text, 'P_95') > 0 .and. &
         index(text, 'IQR') > 0, 'command table emits percentile rows')
    call check_true(index(text, '1.2 s') > 0 .and. index(text, '4.8 s') > 0, &
         'command table percentile values')
    call check_true(index(text, 'WelchT') > 0 .and. index(text, 'WelchDf') > 0 &
         .and. index(text, 'WelchP') > 0 .and. index(text, 'CohensD') > 0, &
         'later command table emits welch and cohens rows')
    call check_true(index(text, '9.272E-29') > 0, &
         'command table scientific welch p')
    call check_true(index(text, 'P_05') > index(text, 'Outliers') .and. &
         index(text, 'WelchT') > index(text, 'IQR') .and. &
         index(text, 'CohensD') > index(text, 'WelchT'), &
         'command table field order percentiles before welch')
    call check_true(index(text, '|') == 0 .and. &
         index(text, achar(9)) == 0, &
         'command table ascii structure no decoration')

    stats%ci_valid = .false.
    welch%valid = .false.
    valid = .false.
    text = render_command_summary_table(command_cell, stats, welch, &
         0.0_real64, valid, 'time_wall_clock', 'time_wall_clock', &
         .false., .true., .true., .false., .true., &
         [1.0_real64], unicode_display_width)
    call check_true(index(text, 'N/A s') == 0 .and. index(text, 'N/A ms') == 0, &
         'command table N/A rows no unit suffix')
    call check_true(index(text, 'Ci95Lower  N/A') > 0 .and. &
         index(text, 'Ci95Upper  N/A') > 0, 'command table missing ci rows N/A')
    call check_true(index(text, 'WelchT     N/A') > 0 .and. &
         index(text, 'WelchDf    N/A') > 0 .and. &
         index(text, 'WelchP     N/A') > 0 .and. &
         index(text, 'CohensD    N/A') > 0, &
         'command table missing welch and cohens rows N/A')

    cjk_cell = '1: ' // char(228) // char(184) // char(173) // &
         char(230) // char(150) // char(135) // &
         char(229) // char(144) // char(141)
    call check_int(unicode_display_width(cjk_cell), 9, &
         'utf8 cjk fixture display width')
    call check_text(render_summary_table(cjk_cell, rows, &
         unicode_display_width), render_summary_table(cjk_cell, rows, &
         unicode_display_width), 'utf8 cjk table deterministic')
    text = render_summary_table(cjk_cell, rows, unicode_display_width)
    call check_true(index(text, nl // repeat('-', 9) // '  -----  ---------' // &
         nl) > 0, 'utf8 cjk table separator uses display width')
    call check_true(index(text, nl // cjk_cell // '  Count  30') > 0, &
         'utf8 cjk table raw bytes and padding')

    combining_cell = '1: e' // char(204) // char(129) // 'x'
    call check_int(unicode_display_width(combining_cell), 5, &
         'combining fixture display width')
    text = render_summary_table(combining_cell, rows, unicode_display_width)
    call check_true(index(text, nl // combining_cell // '    Count  30') > 0, &
         'combining sequence table padding uses display width')
    call check_true(index(text, nl // repeat('-', 7) // '  -----  ---------' // &
         nl) > 0, 'combining table separator uses display width')

    zwj_cell = '1: ' // char(240) // char(159) // char(145) // &
         char(168) // char(226) // char(128) // char(141) // &
         char(240) // char(159) // char(146) // char(187)
    call check_int(unicode_display_width(zwj_cell), 5, &
         'zwj fixture display width')
    text = render_summary_table(zwj_cell, rows, unicode_display_width)
    call check_true(index(text, nl // zwj_cell // '    Count  30') > 0, &
         'zwj sequence table padding uses display width')
    call check_true(index(text, nl // repeat('-', 7) // '  -----  ---------' // &
         nl) > 0, 'zwj table separator uses display width')

    long_cell = '1: ' // repeat('x', 40)
    long_value = '12.5 ' // repeat('u', 20)
    rows(2)%value = long_value
    text = render_summary_table(long_cell, rows, unicode_display_width)
    call check_true(index(text, long_cell) > 0, &
         'long command cell not truncated')
    call check_true(index(text, long_value) > 0, &
         'long value cell not truncated')
    call check_true(index(text, nl // repeat('-', 43) // '  -----  ' // &
         repeat('-', 25) // nl) > 0, &
         'long command and value expand columns')
    call check_int(len(text) - len(replace_all(text, nl, '')) + 1, 4, &
         'long table rows not wrapped')

    long_unit = summary_unit_suffix('custom', 'custom [' // &
         repeat('u', 20) // ']', .false., .false., .false., .false.)
    call check_text(long_unit, ' ' // repeat('u', 20), &
         'long bracketed unit token verbatim')
  end subroutine test_summary_tables

  pure function replace_all(text, old, new) result(result_text)
    character(len=*), intent(in) :: text, old, new
    character(len=:), allocatable :: result_text
    integer :: i, pos, old_len

    old_len = len(old)
    result_text = ''
    if (old_len == 0) then
       result_text = text
       return
    end if
    i = 1
    do while (i <= len(text))
       pos = index(text(i:), old)
       if (pos == 0) then
          result_text = result_text // text(i:)
          exit
       end if
       result_text = result_text // text(i:i + pos - 2) // new
       i = i + pos - 1 + old_len
    end do
  end function replace_all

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

  subroutine check_abs(actual, expected, tolerance, label)
    real(real64), intent(in) :: actual, expected, tolerance
    character(len=*), intent(in) :: label
    if (abs(actual - expected) <= tolerance) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,ES14.6,A,ES14.6)') 'FAIL: ', label, &
             ' actual=', actual, ' expected=', expected
       failures = failures + 1
    end if
  end subroutine check_abs

  subroutine check_rel(actual, expected, tolerance, label)
    real(real64), intent(in) :: actual, expected, tolerance
    character(len=*), intent(in) :: label
    if (abs(actual - expected) <= tolerance * max(abs(expected), 1.0e-300_real64)) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,ES14.6,A,ES14.6)') 'FAIL: ', label, &
             ' actual=', actual, ' expected=', expected
       failures = failures + 1
    end if
  end subroutine check_rel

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

  subroutine check_text(actual, expected, label)
    character(len=*), intent(in) :: actual, expected, label
    if (actual == expected) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,A,A,A)') 'FAIL: ', label, ' actual=[', &
            actual, '] expected=[', expected // ']'
       failures = failures + 1
    end if
  end subroutine check_text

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

end program test_plot
