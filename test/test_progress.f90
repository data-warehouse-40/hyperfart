program test_progress
  use, intrinsic :: iso_fortran_env, only: real64, int64, output_unit, error_unit
  use cli_mod, only: output_style_basic, output_style_full, output_style_nocolor, &
                     output_style_color, output_style_none
  use progress_mod, only: progress_style_visible, progress_format_duration, &
       progress_effective_width, progress_bar_width, progress_bar_text, &
       progress_default_line, progress_initial_line, progress_row_count, &
       progress_clear_sequence, progress_spinner_glyph, progress_fraction, &
       progress_display_width, progress_estimator_t, progress_estimator_init, &
       progress_estimator_record, progress_estimator_average, &
       progress_estimator_eta
  use display_width_mod, only: unicode_display_width
  implicit none

  integer :: failures

  failures = 0
  call test_duration_format()
  call test_bar_width_and_fill()
  call test_templates()
  call test_rows_and_clears()
  call test_spinner_cycle()
  call test_estimator()
  call test_visibility_table()
  call test_fraction_and_display_width()
  call test_unicode_display_width()

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, ' progress assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') 'passed: progress rendering helpers'
contains

  subroutine test_duration_format()
    call check_eq(progress_format_duration(0.0_real64), '00:00:00', &
         'duration zero')
    call check_eq(progress_format_duration(1.999_real64), '00:00:01', &
         'duration truncates fractional seconds')
    call check_eq(progress_format_duration(59.0_real64), '00:00:59', &
         'duration seconds')
    call check_eq(progress_format_duration(60.0_real64), '00:01:00', &
         'duration minute rollover')
    call check_eq(progress_format_duration(3599.0_real64), '00:59:59', &
         'duration hour boundary minus one')
    call check_eq(progress_format_duration(3600.0_real64), '01:00:00', &
         'duration hour rollover')
    call check_eq(progress_format_duration(86399.0_real64), '23:59:59', &
         'duration day boundary minus one')
    call check_eq(progress_format_duration(86400.0_real64), '1d 00:00:00', &
         'duration day prefix')
    call check_eq(progress_format_duration(90061.0_real64), '1d 01:01:01', &
         'duration day prefix components')
    call check_eq(progress_format_duration(864000.0_real64), '10d 00:00:00', &
         'duration multi-digit day prefix')
    call check_eq(progress_format_duration(-5.0_real64), '00:00:00', &
         'duration clamps negative')
  end subroutine test_duration_format

  subroutine test_bar_width_and_fill()
    integer, parameter :: widths(8) = [0, 20, 47, 48, 49, 60, 80, 120]
    integer, parameter :: expected(8) = [32, 0, 0, 0, 1, 12, 32, 72]
    integer :: index

    do index = 1, size(widths)
       call check_int(progress_bar_width(widths(index)), expected(index), &
            'bar width for terminal width ' // int_text(widths(index)))
    end do
    call check_int(progress_effective_width(0), 80, 'width zero falls back to 80')
    call check_int(progress_effective_width(-3), 80, 'negative width falls back to 80')
    call check_eq(progress_bar_text(32, 0.0_real64), repeat(empty_glyph(), 32), &
         'bar empty fill')
    call check_eq(progress_bar_text(32, 0.5_real64), &
         repeat(filled_glyph(), 16) // repeat(empty_glyph(), 16), 'bar half fill')
    call check_eq(progress_bar_text(32, 1.0_real64), repeat(filled_glyph(), 32), &
         'bar full fill')
    call check_eq(progress_bar_text(32, 1.5_real64), repeat(filled_glyph(), 32), &
         'bar fill clamps above one')
    call check_eq(progress_bar_text(32, -0.5_real64), repeat(empty_glyph(), 32), &
         'bar fill clamps below zero')
    call check_eq(progress_bar_text(12, 0.5_real64), &
         repeat(filled_glyph(), 6) // repeat(empty_glyph(), 6), 'bar width 12 half fill')
    call check_eq(progress_bar_text(1, 0.5_real64), empty_glyph(), &
         'bar width 1 floors half fill to zero')
    call check_eq(progress_bar_text(1, 1.0_real64), filled_glyph(), &
         'bar width 1 full fill')
    call check_eq(progress_bar_text(0, 1.0_real64), '', 'bar width zero empty')
  end subroutine test_bar_width_and_fill

  subroutine test_templates()
    character(len=:), allocatable :: spinner, line, expected, message, field, bar
    spinner = char(226) // char(160) // char(139)

    field = 'Initial run' // repeat(' ', 30 - len('Initial run'))
    bar = repeat(empty_glyph(), 32)
    expected = ' ' // spinner // ' ' // field // ' ' // bar // ' ETA 00:00:00 '
    line = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 80)
    call check_eq(line, expected, 'default template width 80')
    call check_int(progress_display_width(line), 80, 'default template width 80 columns')

    bar = repeat(empty_glyph(), 12)
    expected = ' ' // spinner // ' ' // field // ' ' // bar // ' ETA 00:00:00 '
    line = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 60)
    call check_eq(line, expected, 'default template width 60')
    call check_int(progress_display_width(line), 60, 'default template width 60 columns')

    expected = ' ' // spinner // ' ' // field // '  ETA 00:00:00 '
    line = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 48)
    call check_eq(line, expected, 'default template width 48 has no bar')
    call check_int(progress_display_width(line), 48, 'width 48 template columns')

    line = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 47)
    call check_eq(line, expected, 'default template width 47 has no bar')
    call check_int(progress_display_width(line), 48, 'width 47 template stays 48 columns')

    line = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 20)
    call check_eq(line, expected, 'default template narrow width has no bar')

    bar = repeat(empty_glyph(), 32)
    expected = ' ' // spinner // ' ' // field // ' ' // bar // ' ETA 00:00:00 '
    line = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 0)
    call check_eq(line, expected, 'default template width 0 falls back to 80')

    field = 'Initial run: 00:00:00' // repeat(' ', 30 - len('Initial run: 00:00:00'))
    bar = repeat(empty_glyph(), 32)
    expected = ' ' // spinner // ' ' // field // ' ' // bar // ' ETA 00:00:00 '
    line = progress_initial_line(spinner, '00:00:00', '00:00:00', 0.0_real64, 80)
    call check_eq(line, expected, 'initial template width 80')
    call check_int(progress_display_width(line), 80, 'initial template columns')

    message = repeat('x', 31)
    bar = repeat(empty_glyph(), 31)
    expected = ' ' // spinner // ' ' // message // ' ' // bar // ' ETA 00:00:00 '
    line = progress_default_line(spinner, message, '00:00:00', 0.0_real64, 80)
    call check_eq(line, expected, 'message longer than 30 shrinks bar')
    call check_int(progress_display_width(line), 80, 'long message keeps line width')

    message = 'Current estimate: ' // char(27) // '[32m250.5 ms' // char(27) // '[0m'
    field = message // repeat(' ', 30 - 26)
    bar = repeat(empty_glyph(), 32)
    expected = ' ' // spinner // ' ' // field // ' ' // bar // ' ETA 00:00:00 '
    line = progress_default_line(spinner, message, '00:00:00', 0.0_real64, 80)
    call check_eq(line, expected, 'ANSI message pads by visible width')
  end subroutine test_templates

  subroutine test_rows_and_clears()
    character(len=:), allocatable :: template80, template60, template48, spinner
    character(len=:), allocatable :: template47, template40, template20
    character(len=1) :: esc, cr

    esc = char(27)
    cr = char(13)
    spinner = char(226) // char(160) // char(139)
    template80 = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 80)
    template60 = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 60)
    template48 = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 48)
    template47 = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 47)
    template40 = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 40)
    template20 = progress_default_line(spinner, 'Initial run', '00:00:00', 0.0_real64, 20)
    call check_int(progress_row_count('Benchmark 1: sleep 0.25', template80, 80), 2, &
         'row count width 80')
    call check_int(progress_row_count('Benchmark 1: sleep 0.25', template60, 60), 2, &
         'row count width 60')
    call check_int(progress_row_count('Benchmark 1: sleep 0.25', template48, 48), 2, &
         'row count width 48')
    call check_int(progress_row_count('Benchmark 1: sleep 0.25', template47, 47), 3, &
         'row count width 47 wraps template to two rows')
    call check_int(progress_row_count('Benchmark 1: sleep 0.25', template40, 40), 3, &
         'row count width 40 wraps terminal-resize template to two rows')
    call check_int(progress_row_count('Benchmark 1: sleep 0.25', template20, 20), 5, &
         'row count width 20 wraps header and template')
    call check_int(progress_row_count('', template47, 47), 2, &
         'row count headerless width 47')
    call check_int(progress_row_count('', template80, 0), 1, &
         'row count width 0 falls back to 80')

    call check_eq(progress_clear_sequence(0), '', 'clear zero rows')
    call check_eq(progress_clear_sequence(1), cr // esc // '[2K', 'clear one row')
    call check_eq(progress_clear_sequence(2), &
         esc // '[1A' // cr // esc // '[2K' // esc // '[1B' // cr // esc // '[2K' // &
         esc // '[1A', 'clear two rows')
    call check_eq(progress_clear_sequence(3), &
         esc // '[2A' // cr // esc // '[2K' // esc // '[1B' // cr // esc // '[2K' // &
         esc // '[1B' // cr // esc // '[2K' // esc // '[2A', 'clear three rows')
    call check_eq(progress_clear_sequence(5), &
         esc // '[4A' // cr // esc // '[2K' // esc // '[1B' // cr // esc // '[2K' // &
         esc // '[1B' // cr // esc // '[2K' // esc // '[1B' // cr // esc // '[2K' // &
         esc // '[1B' // cr // esc // '[2K' // esc // '[4A', 'clear five rows')
  end subroutine test_rows_and_clears

  subroutine test_spinner_cycle()
    integer :: tick
    character(len=3), parameter :: glyphs(10) = [ &
         char(226) // char(160) // char(139), &
         char(226) // char(160) // char(153), &
         char(226) // char(160) // char(185), &
         char(226) // char(160) // char(184), &
         char(226) // char(160) // char(188), &
         char(226) // char(160) // char(180), &
         char(226) // char(160) // char(166), &
         char(226) // char(160) // char(167), &
         char(226) // char(160) // char(135), &
         char(226) // char(160) // char(143)]

    do tick = 0, 9
       call check_eq(progress_spinner_glyph(tick), glyphs(tick + 1), &
            'spinner glyph ' // int_text(tick))
       call check_int(progress_display_width(progress_spinner_glyph(tick)), 1, &
            'spinner display width ' // int_text(tick))
    end do
    call check_eq(progress_spinner_glyph(10), glyphs(1), 'spinner wraps at 10')
    call check_eq(progress_spinner_glyph(11), glyphs(2), 'spinner wraps at 11')
    call check_eq(progress_spinner_glyph(-1), glyphs(10), 'spinner negative tick')
  end subroutine test_spinner_cycle

  subroutine test_estimator()
    type(progress_estimator_t) :: est
    integer :: index

    call progress_estimator_init(est, 0.0_real64)
    call check_real(progress_estimator_average(est), 0.0_real64, 'empty estimator average')
    call check_real(progress_estimator_eta(est, 0_int64, 10_int64), 0.0_real64, &
         'empty estimator eta')
    call progress_estimator_record(est, 0_int64, 1.0_real64)
    call check_real(progress_estimator_average(est), 0.0_real64, &
         'zero delta estimator ignored')
    call progress_estimator_record(est, 1_int64, 2.0_real64)
    call check_real(progress_estimator_average(est), 2.0_real64, &
         'first step duration')
    call progress_estimator_record(est, 2_int64, 3.0_real64)
    call check_real(progress_estimator_average(est), 1.5_real64, &
         'two-step average')
    call check_real(progress_estimator_eta(est, 2_int64, 10_int64), 12.0_real64, &
         'eta uses average times remaining steps')
    call check_real(progress_estimator_eta(est, 12_int64, 10_int64), 0.0_real64, &
         'eta clamps remaining steps at zero')
    call check_real(progress_estimator_eta(est, 0_int64, 0_int64), 0.0_real64, &
         'eta zero length')
    call progress_estimator_record(est, 2_int64, 4.0_real64)
    call check_real(progress_estimator_average(est), 1.5_real64, &
         'repeated position ignored')
    call progress_estimator_record(est, 0_int64, 5.0_real64)
    call check_real(progress_estimator_average(est), 0.0_real64, &
         'backward position resets estimator')

    call progress_estimator_init(est, 0.0_real64)
    do index = 1, 16
       call progress_estimator_record(est, int(index, int64), real(index, real64))
    end do
    call check_real(progress_estimator_average(est), 1.0_real64, &
         'sixteen equal steps average')
    call progress_estimator_record(est, 17_int64, 18.0_real64)
    call progress_estimator_record(est, 18_int64, 20.0_real64)
    call progress_estimator_record(est, 19_int64, 22.0_real64)
    call progress_estimator_record(est, 20_int64, 24.0_real64)
    call check_real(progress_estimator_average(est), 1.25_real64, &
         'rolling window keeps last sixteen steps')
  end subroutine test_estimator

  subroutine test_visibility_table()
    integer, parameter :: styles(5) = [output_style_basic, output_style_full, &
         output_style_nocolor, output_style_color, output_style_none]
    logical, parameter :: expected_tty(5) = [.false., .true., .true., .false., .false.]
    integer :: index

    do index = 1, 5
       call check_logic(progress_style_visible(styles(index), .true.), &
            expected_tty(index), 'progress visibility TTY style index ' // &
            int_text(index))
       call check_logic(progress_style_visible(styles(index), .false.), .false., &
            'progress visibility pipe style index ' // int_text(index))
    end do
  end subroutine test_visibility_table

  subroutine test_fraction_and_display_width()
    character(len=3) :: cjk, zwj
    character(len=2) :: acute
    character(len=4) :: member1, member2, member3, member4
    character(len=:), allocatable :: family, template48, combining_pairs

    cjk = char(228) // char(184) // char(173)
    acute = char(204) // char(129)
    zwj = char(226) // char(128) // char(141)
    member1 = char(240) // char(159) // char(145) // char(168)
    member2 = char(240) // char(159) // char(145) // char(169)
    member3 = char(240) // char(159) // char(145) // char(167)
    member4 = char(240) // char(159) // char(145) // char(166)
    family = member1 // zwj // member2 // zwj // member3 // zwj // member4
    combining_pairs = repeat('a' // acute, 25)
    template48 = progress_default_line(progress_spinner_glyph(0), 'Initial run', &
         '00:00:00', 0.0_real64, 48)

    call check_real(progress_fraction(0_int64, 2_int64), 0.0_real64, 'fraction zero pos')
    call check_real(progress_fraction(1_int64, 2_int64), 0.5_real64, 'fraction half')
    call check_real(progress_fraction(3_int64, 2_int64), 1.0_real64, &
         'fraction clamps above one')
    call check_real(progress_fraction(-1_int64, 2_int64), 0.0_real64, &
         'fraction clamps below zero')
    call check_real(progress_fraction(0_int64, 0_int64), 1.0_real64, &
         'fraction zero length is one')
    call check_int(progress_display_width(''), 0, 'display width empty')
    call check_int(progress_display_width('abc'), 3, 'display width ASCII')
    call check_int(progress_display_width(filled_glyph()), 1, 'display width bar glyph')
    call check_int(progress_display_width(progress_spinner_glyph(3)), 1, &
         'display width spinner')
    call check_int(progress_display_width(char(27) // '[32mabc' // char(27) // '[0m'), 3, &
         'display width strips ANSI')
    call check_int(progress_display_width(cjk), 2, 'display width CJK scalar')
    call check_int(progress_display_width(char(27) // '[32m' // cjk // &
         char(27) // '[0m'), 2, 'display width strips ANSI around CJK')
    call check_int(progress_display_width(combining_pairs), 25, &
         'display width 25 combining pairs')
    call check_int(progress_display_width(repeat(family, 5)), 10, &
         'display width five family ZWJ sequences')
    call check_int(progress_row_count('Benchmark 1: ' // repeat(cjk, 26), &
         template48, 40), 4, 'row count 26 CJK header and 48-column template at width 40 is 4')
    call check_int(progress_row_count('Benchmark 1: ' // combining_pairs, &
         template48, 40), 3, &
         'row count 25 combining pairs header and 48-column template at width 40 is 3')
    call check_int(progress_row_count('Benchmark 1: ' // repeat(family, 5), &
         template48, 40), 3, &
         'row count five family ZWJ header and 48-column template at width 40 is 3')
  end subroutine test_fraction_and_display_width

  subroutine test_unicode_display_width()
    character(len=3) :: cjk, zwj, jamo_v1, jamo_v2, jamo_t, special_zero
    character(len=3) :: choseong_filler, khmer_vowel, khmer_beyyal, tifinagh_joiner
    character(len=2) :: acute
    character(len=4) :: member1, member2, member3, member4
    character(len=:), allocatable :: family, complex_text
    integer :: first_width

    cjk = char(228) // char(184) // char(173)
    special_zero = char(234) // char(163) // char(186)
    acute = char(204) // char(129)
    zwj = char(226) // char(128) // char(141)
    jamo_v1 = char(225) // char(133) // char(160)
    jamo_v2 = char(225) // char(133) // char(161)
    jamo_t = char(225) // char(134) // char(168)
    choseong_filler = char(225) // char(133) // char(159)
    khmer_vowel = char(225) // char(158) // char(164)
    khmer_beyyal = char(225) // char(159) // char(152)
    tifinagh_joiner = char(226) // char(181) // char(191)
    member1 = char(240) // char(159) // char(145) // char(168)
    member2 = char(240) // char(159) // char(145) // char(169)
    member3 = char(240) // char(159) // char(145) // char(167)
    member4 = char(240) // char(159) // char(145) // char(166)
    family = member1 // zwj // member2 // zwj // member3 // zwj // member4

    call check_int(unicode_display_width(''), 0, 'unicode width empty')
    call check_int(unicode_display_width('abc'), 3, 'unicode width ASCII')
    call check_int(unicode_display_width(progress_spinner_glyph(3)), 1, &
         'unicode width braille spinner U+280B')
    call check_int(unicode_display_width(filled_glyph()), 1, &
         'unicode width bar glyph U+2588')
    call check_int(unicode_display_width(empty_glyph()), 1, &
         'unicode width bar glyph U+2591')
    call check_int(unicode_display_width(char(194) // char(181)), 1, &
         'unicode width micro sign U+00B5')
    call check_int(unicode_display_width(cjk), 2, &
         'unicode width CJK U+4E2D')
    call check_int(unicode_display_width(repeat(cjk, 26)), 52, &
         'unicode width 26 CJK scalars')
    call check_int(unicode_display_width(acute), 0, &
         'unicode width combining acute U+0301')
    call check_int(unicode_display_width(repeat(acute, 25)), 0, &
         'unicode width 25 combining marks')
    call check_int(unicode_display_width('a' // repeat(acute, 25)), 1, &
         'unicode width a plus 25 combining marks')
    call check_int(unicode_display_width(family), 2, &
         'unicode width family ZWJ sequence')
    call check_int(unicode_display_width(repeat(family, 5)), 10, &
         'unicode width five family ZWJ sequences')
    call check_int(unicode_display_width('a' // zwj // member1), 3, &
         'unicode width a ZWJ family member')
    call check_int(unicode_display_width('a' // zwj // 'b'), 2, &
         'unicode width a ZWJ b')
    call check_int(unicode_display_width(jamo_v1), 0, &
         'unicode width Hangul Jamo V U+1160')
    call check_int(unicode_display_width(jamo_v2), 0, &
         'unicode width Hangul Jamo V U+1161')
    call check_int(unicode_display_width(jamo_t), 0, &
         'unicode width Hangul Jamo T U+11A8')
    call check_int(unicode_display_width(choseong_filler), 2, &
         'unicode width Hangul choseong filler U+115F')
    call check_int(unicode_display_width(khmer_vowel), 2, &
         'unicode width Khmer vowel QAA U+17A4')
    call check_int(unicode_display_width(khmer_beyyal), 3, &
         'unicode width Khmer sign BEYYAL U+17D8')
    call check_int(unicode_display_width(tifinagh_joiner), 1, &
         'unicode width Tifinagh consonant joiner U+2D7F')
    call check_int(unicode_display_width(special_zero), 0, &
         'unicode width Devanagari caret U+A8FA')
    call check_int(unicode_display_width(achar(1)), 0, &
         'unicode width C0 control byte')
    call check_int(unicode_display_width(char(255)), 1, &
         'unicode width invalid byte')
    call check_int(unicode_display_width(char(228) // char(184)), 2, &
         'unicode width truncated UTF-8 sequence')
    complex_text = 'a' // cjk // acute // family
    first_width = unicode_display_width(complex_text)
    call check_int(unicode_display_width(complex_text), first_width, &
         'unicode width repeated call deterministic')
  end subroutine test_unicode_display_width

  function filled_glyph() result(glyph)
    character(len=3) :: glyph
    glyph = char(226) // char(150) // char(136)
  end function filled_glyph

  function empty_glyph() result(glyph)
    character(len=3) :: glyph
    glyph = char(226) // char(150) // char(145)
  end function empty_glyph

  function int_text(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer
    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int_text

  subroutine check_eq(actual, expected, label)
    character(len=*), intent(in) :: actual, expected, label
    if (actual /= expected) then
       write(error_unit, '(A)') 'FAIL: ' // label
       write(error_unit, '(A)') '  expected: ' // visible(expected)
       write(error_unit, '(A)') '  actual:   ' // visible(actual)
       failures = failures + 1
    end if
  end subroutine check_eq

  subroutine check_int(actual, expected, label)
    integer, intent(in) :: actual, expected
    character(len=*), intent(in) :: label
    if (actual /= expected) then
       write(error_unit, '(A)') 'FAIL: ' // label // ' expected ' // &
            int_text(expected) // ' got ' // int_text(actual)
       failures = failures + 1
    end if
  end subroutine check_int

  subroutine check_real(actual, expected, label)
    real(real64), intent(in) :: actual, expected
    character(len=*), intent(in) :: label
    if (abs(actual - expected) > 1.0e-12_real64) then
       write(error_unit, '(A)') 'FAIL: ' // label // ' expected ' // &
            real_text(expected) // ' got ' // real_text(actual)
       failures = failures + 1
    end if
  end subroutine check_real

  subroutine check_logic(actual, expected, label)
    logical, intent(in) :: actual, expected
    character(len=*), intent(in) :: label
    if (actual .neqv. expected) then
       write(error_unit, '(A)') 'FAIL: ' // label // ' expected ' // &
            logical_word(expected) // ' got ' // logical_word(actual)
       failures = failures + 1
    end if
  end subroutine check_logic

  function logical_word(value) result(text)
    logical, intent(in) :: value
    character(len=:), allocatable :: text

    if (value) then
       text = 'true'
    else
       text = 'false'
    end if
  end function logical_word

  function real_text(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=64) :: buffer
    write(buffer, '(F0.12)') value
    text = trim(adjustl(buffer))
  end function real_text

  function visible(text) result(shown)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: shown
    integer :: index, code

    shown = ''
    do index = 1, len(text)
       code = iachar(text(index:index))
       if (code >= 32 .and. code < 127) then
          shown = shown // text(index:index)
       else
          shown = shown // '\\x' // hex_byte(code)
       end if
    end do
  end function visible

  function hex_byte(code) result(text)
    integer, intent(in) :: code
    character(len=2) :: text
    character(len=16) :: digits
    integer :: high, low

    digits = '0123456789abcdef'
    high = code / 16
    low = mod(code, 16)
    text(1:1) = digits(high + 1:high + 1)
    text(2:2) = digits(low + 1:low + 1)
  end function hex_byte

end program test_progress
