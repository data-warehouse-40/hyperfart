module progress_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  use cli_mod, only: output_style_full, output_style_nocolor
  use display_width_mod, only: unicode_display_width
  use posix_mod, only: stderr_width, monotonic_seconds, write_stderr, &
                       progress_timer_install, progress_timer_uninstall, &
                       set_progress_tick_hook, clear_progress_tick_hook
  implicit none
  private

  public :: progress_style_visible, progress_configure, progress_start_bar, &
            progress_set_header, progress_set_message, progress_set_initial_template, &
            progress_finish_initial, progress_set_estimate, progress_set_length, &
            progress_inc, progress_finish_clear, progress_abort, progress_is_active, &
            progress_format_duration, progress_effective_width, progress_bar_width, &
            progress_bar_text, progress_default_line, progress_initial_line, &
            progress_row_count, progress_clear_sequence, progress_spinner_glyph, &
            progress_fraction, progress_estimator_t, progress_estimator_init, &
            progress_estimator_record, progress_estimator_average, &
            progress_estimator_eta, progress_display_width

  integer, parameter :: progress_tick_count = 10
  integer, parameter :: progress_message_width = 30
  integer, parameter :: progress_estimator_slots = 16
  integer, parameter :: progress_default_width = 80

  integer, parameter :: spinner_third_bytes(progress_tick_count) = [ &
       139, 153, 185, 184, 188, 180, 166, 167, 135, 143]

  type :: progress_estimator_t
    real(real64) :: steps(progress_estimator_slots) = 0.0_real64
    integer :: pos = 0
    logical :: full = .false.
    integer(int64) :: prev_pos = 0_int64
    real(real64) :: prev_time = 0.0_real64
  end type progress_estimator_t

  logical, save :: visible_configured = .false.
  logical, save :: color_mode = .false.
  logical, save :: bar_active = .false.
  logical, save :: initial_template = .false.
  logical, save :: have_drawn = .false.
  logical, save :: timer_installed = .false.
  integer(int64), save :: bar_length = 0_int64
  integer(int64), save :: bar_position = 0_int64
  integer, save :: tick_index = 0
  integer, save :: previous_rows = 0
  character(len=:), allocatable, save :: current_message
  character(len=:), allocatable, save :: current_header
  type(progress_estimator_t), save :: estimator
  real(real64), save :: initial_started = 0.0_real64
  character(len=1), parameter :: escape_char = achar(27)
  character(len=1), parameter :: carriage_return = achar(13)

contains

  pure function progress_style_visible(style_option, stderr_tty) result(visible)
    integer, intent(in) :: style_option
    logical, intent(in) :: stderr_tty
    logical :: visible

    visible = stderr_tty .and. (style_option == output_style_full .or. &
         style_option == output_style_nocolor)
  end function progress_style_visible

  pure function progress_effective_width(term_width) result(width)
    integer, intent(in) :: term_width
    integer :: width

    if (term_width <= 0) then
       width = progress_default_width
    else
       width = term_width
    end if
  end function progress_effective_width

  pure function progress_bar_width(term_width) result(width)
    integer, intent(in) :: term_width
    integer :: width

    width = progress_effective_width(term_width) - 48
    if (width < 0) width = 0
  end function progress_bar_width

  pure function progress_spinner_glyph(tick) result(glyph)
    integer, intent(in) :: tick
    character(len=3) :: glyph
    integer :: index

    index = modulo(tick, progress_tick_count)
    if (index < 0) index = index + progress_tick_count
    glyph = char(226) // char(160) // char(spinner_third_bytes(index + 1))
  end function progress_spinner_glyph

  pure function bar_filled_glyph() result(glyph)
    character(len=3) :: glyph
    glyph = char(226) // char(150) // char(136)
  end function bar_filled_glyph

  pure function bar_empty_glyph() result(glyph)
    character(len=3) :: glyph
    glyph = char(226) // char(150) // char(145)
  end function bar_empty_glyph

  pure function progress_int_text(value) result(text)
    integer(int64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function progress_int_text

  pure function two_digit_text(value) result(text)
    integer, intent(in) :: value
    character(len=2) :: text

    write(text, '(I2.2)') value
  end function two_digit_text

  pure function progress_format_duration(seconds) result(text)
    real(real64), intent(in) :: seconds
    character(len=:), allocatable :: text
    integer(int64) :: total, days, remainder, hours, minutes, secs

    if (.not. (seconds > 0.0_real64)) then
       total = 0_int64
    else if (seconds >= 9.2e18_real64) then
       total = huge(1_int64)
    else
       total = int(seconds, int64)
    end if
    days = total / 86400_int64
    remainder = modulo(total, 86400_int64)
    hours = remainder / 3600_int64
    minutes = modulo(remainder, 3600_int64) / 60_int64
    secs = modulo(remainder, 60_int64)
    if (days > 0_int64) then
       text = progress_int_text(days) // 'd ' // two_digit_text(int(hours)) // ':' // &
            two_digit_text(int(minutes)) // ':' // two_digit_text(int(secs))
    else
       text = two_digit_text(int(hours)) // ':' // two_digit_text(int(minutes)) // ':' // &
            two_digit_text(int(secs))
    end if
  end function progress_format_duration

  pure function progress_display_width(text) result(width)
    character(len=*), intent(in) :: text
    character(len=len(text)) :: cleaned
    integer :: width, index, n, code, cleaned_len

    cleaned_len = 0
    index = 1
    n = len(text)
    do while (index <= n)
       code = iachar(text(index:index))
       if (code == 27) then
          if (index + 1 <= n) then
             if (text(index + 1:index + 1) == '[') then
                index = index + 2
                do while (index <= n)
                   code = iachar(text(index:index))
                   index = index + 1
                   if ((code >= 65 .and. code <= 90) .or. &
                       (code >= 97 .and. code <= 122)) exit
                end do
                cycle
             end if
          end if
          index = index + 1
          cycle
       end if
       cleaned_len = cleaned_len + 1
       cleaned(cleaned_len:cleaned_len) = text(index:index)
       index = index + 1
    end do
    width = unicode_display_width(cleaned(1:cleaned_len))
  end function progress_display_width

  pure function pad_right(text, target_width) result(padded)
    character(len=*), intent(in) :: text
    integer, intent(in) :: target_width
    character(len=:), allocatable :: padded
    integer :: padding

    padding = target_width - progress_display_width(text)
    if (padding > 0) then
       padded = text // repeat(' ', padding)
    else
       padded = text
    end if
  end function pad_right

  pure function progress_fraction(position, length) result(fraction)
    integer(int64), intent(in) :: position, length
    real(real64) :: fraction

    if (length <= 0_int64) then
       fraction = 1.0_real64
    else if (position <= 0_int64) then
       fraction = 0.0_real64
    else
       fraction = real(position, real64) / real(length, real64)
       if (fraction < 0.0_real64) fraction = 0.0_real64
       if (fraction > 1.0_real64) fraction = 1.0_real64
    end if
  end function progress_fraction

  pure function progress_bar_text(bar_width, fraction) result(text)
    integer, intent(in) :: bar_width
    real(real64), intent(in) :: fraction
    character(len=:), allocatable :: text
    character(len=3) :: filled_glyph, empty_glyph
    real(real64) :: clamped
    integer :: filled, width

    width = bar_width
    if (width < 0) width = 0
    clamped = fraction
    if (.not. (clamped > 0.0_real64)) then
       clamped = 0.0_real64
    else if (clamped > 1.0_real64) then
       clamped = 1.0_real64
    end if
    filled = int(floor(clamped * real(width, real64)))
    if (filled < 0) filled = 0
    if (filled > width) filled = width
    filled_glyph = bar_filled_glyph()
    empty_glyph = bar_empty_glyph()
    text = repeat(filled_glyph, filled) // repeat(empty_glyph, width - filled)
  end function progress_bar_text

  pure function progress_default_line(spinner, message, eta, fraction, term_width) result(line)
    character(len=*), intent(in) :: spinner, message, eta
    real(real64), intent(in) :: fraction
    integer, intent(in) :: term_width
    character(len=:), allocatable :: line, field, bar
    integer :: effective, message_width, eta_width, bar_width

    effective = progress_effective_width(term_width)
    message_width = progress_display_width(message)
    if (message_width < progress_message_width) message_width = progress_message_width
    field = pad_right(message, message_width)
    eta_width = progress_display_width(eta)
    bar_width = effective - 10 - message_width - eta_width
    if (bar_width < 0) bar_width = 0
    bar = progress_bar_text(bar_width, fraction)
    line = ' ' // spinner // ' ' // field // ' ' // bar // ' ETA ' // eta // ' '
  end function progress_default_line

  pure function progress_initial_line(spinner, elapsed, eta, fraction, term_width) result(line)
    character(len=*), intent(in) :: spinner, elapsed, eta
    real(real64), intent(in) :: fraction
    integer, intent(in) :: term_width
    character(len=:), allocatable :: line, content, field, bar
    integer :: effective, message_width, eta_width, bar_width

    effective = progress_effective_width(term_width)
    content = 'Initial run: ' // elapsed
    message_width = progress_display_width(content)
    if (message_width < progress_message_width) message_width = progress_message_width
    field = pad_right(content, message_width)
    eta_width = progress_display_width(eta)
    bar_width = effective - 10 - message_width - eta_width
    if (bar_width < 0) bar_width = 0
    bar = progress_bar_text(bar_width, fraction)
    line = ' ' // spinner // ' ' // field // ' ' // bar // ' ETA ' // eta // ' '
  end function progress_initial_line

  pure function progress_line_rows(line, term_width) result(rows)
    character(len=*), intent(in) :: line
    integer, intent(in) :: term_width
    integer :: rows, width, effective

    effective = progress_effective_width(term_width)
    if (len(line) == 0) then
       rows = 1
       return
    end if
    width = progress_display_width(line)
    if (width <= 0) then
       rows = 0
    else
       rows = (width + effective - 1) / effective
    end if
  end function progress_line_rows

  pure function progress_row_count(header, template_line, term_width) result(rows)
    character(len=*), intent(in) :: header, template_line
    integer, intent(in) :: term_width
    integer :: rows

    rows = progress_line_rows(template_line, term_width)
    if (len(header) > 0) rows = rows + progress_line_rows(header, term_width)
  end function progress_row_count

  pure function progress_clear_sequence(rows) result(sequence)
    integer, intent(in) :: rows
    character(len=:), allocatable :: sequence
    character(len=:), allocatable :: up, clear_line, down_clear
    integer :: index

    if (rows <= 0) then
       sequence = ''
       return
    end if
    clear_line = carriage_return // escape_char // '[2K'
    if (rows == 1) then
       sequence = clear_line
       return
    end if
    up = escape_char // '[' // progress_int_text(int(rows - 1, int64)) // 'A'
    down_clear = escape_char // '[1B' // clear_line
    sequence = up // clear_line
    do index = 1, rows - 1
       sequence = sequence // down_clear
    end do
    sequence = sequence // up
  end function progress_clear_sequence

  pure subroutine progress_estimator_init(est, now)
    type(progress_estimator_t), intent(inout) :: est
    real(real64), intent(in) :: now

    est%steps = 0.0_real64
    est%pos = 0
    est%full = .false.
    est%prev_pos = 0_int64
    est%prev_time = now
  end subroutine progress_estimator_init

  pure subroutine progress_estimator_record(est, new_pos, now)
    type(progress_estimator_t), intent(inout) :: est
    integer(int64), intent(in) :: new_pos
    real(real64), intent(in) :: now
    real(real64) :: elapsed, delta, batch

    if (new_pos < est%prev_pos) then
       est%steps = 0.0_real64
       est%pos = 0
       est%full = .false.
       est%prev_pos = 0_int64
       est%prev_time = now
       return
    end if
    if (new_pos == est%prev_pos) return
    if (now < est%prev_time) return
    delta = real(new_pos - est%prev_pos, real64)
    elapsed = now - est%prev_time
    batch = elapsed / delta
    est%steps(est%pos + 1) = batch
    est%pos = modulo(est%pos + 1, progress_estimator_slots)
    if (.not. est%full .and. est%pos == 0) est%full = .true.
    est%prev_pos = new_pos
    est%prev_time = now
  end subroutine progress_estimator_record

  pure function progress_estimator_average(est) result(average)
    type(progress_estimator_t), intent(in) :: est
    real(real64) :: average
    integer :: count

    if (est%full) then
       count = progress_estimator_slots
    else
       count = est%pos
    end if
    if (count <= 0) then
       average = 0.0_real64
    else
       average = sum(est%steps(1:count)) / real(count, real64)
    end if
  end function progress_estimator_average

  pure function progress_estimator_eta(est, position, length) result(eta)
    type(progress_estimator_t), intent(in) :: est
    integer(int64), intent(in) :: position, length
    real(real64) :: eta
    integer(int64) :: remaining

    if (length <= 0_int64) then
       eta = 0.0_real64
       return
    end if
    remaining = length - position
    if (remaining < 0_int64) remaining = 0_int64
    eta = progress_estimator_average(est) * real(remaining, real64)
  end function progress_estimator_eta

  subroutine progress_configure(visible, color_enabled)
    logical, intent(in) :: visible, color_enabled

    visible_configured = visible
    color_mode = visible .and. color_enabled
    bar_active = .false.
    initial_template = .false.
    have_drawn = .false.
    timer_installed = .false.
    bar_length = 0_int64
    bar_position = 0_int64
    tick_index = 0
    previous_rows = 0
    initial_started = 0.0_real64
    if (allocated(current_message)) deallocate(current_message)
    if (allocated(current_header)) deallocate(current_header)
  end subroutine progress_configure

  function progress_is_active() result(active)
    logical :: active

    active = bar_active
  end function progress_is_active

  subroutine install_tick_timer()
    if (timer_installed) return
    if (progress_timer_install() == 0) then
       timer_installed = .true.
       call set_progress_tick_hook(progress_tick_handler)
    end if
  end subroutine install_tick_timer

  subroutine remove_tick_timer()
    if (.not. timer_installed) return
    call clear_progress_tick_hook()
    call progress_timer_uninstall()
    timer_installed = .false.
  end subroutine remove_tick_timer

  subroutine release_progress_state()
    if (allocated(current_message)) deallocate(current_message)
    if (allocated(current_header)) deallocate(current_header)
    bar_active = .false.
    initial_template = .false.
    have_drawn = .false.
    bar_length = 0_int64
    bar_position = 0_int64
    tick_index = 0
    previous_rows = 0
    initial_started = 0.0_real64
    call progress_estimator_init(estimator, 0.0_real64)
    call remove_tick_timer()
  end subroutine release_progress_state

  subroutine progress_start_bar(length, message)
    integer(int64), intent(in) :: length
    character(len=*), intent(in) :: message
    real(real64) :: now
    logical :: clock_ok

    if (.not. visible_configured) return
    if (allocated(current_message)) deallocate(current_message)
    if (allocated(current_header)) deallocate(current_header)
    bar_length = length
    bar_position = 0_int64
    tick_index = 0
    previous_rows = 0
    have_drawn = .false.
    initial_template = .false.
    bar_active = .true.
    current_message = message
    now = monotonic_seconds(clock_ok)
    call progress_estimator_init(estimator, now)
    call install_tick_timer()
    call update_estimate_and_draw()
  end subroutine progress_start_bar

  subroutine progress_set_header(number, display_text)
    integer, intent(in) :: number
    character(len=*), intent(in) :: display_text
    character(len=:), allocatable :: title

    if (.not. bar_active) return
    title = 'Benchmark ' // progress_int_text(int(number, int64))
    if (color_mode) then
       current_header = escape_char // '[1m' // title // escape_char // '[0m' // ': ' // &
            escape_char // '[1;37m' // display_text // escape_char // '[0m'
    else
       current_header = title // ': ' // display_text
    end if
    call update_estimate_and_draw()
  end subroutine progress_set_header

  subroutine progress_set_message(message)
    character(len=*), intent(in) :: message

    if (.not. bar_active) return
    current_message = message
    call update_estimate_and_draw()
  end subroutine progress_set_message

  subroutine progress_set_initial_template()
    logical :: clock_ok

    if (.not. bar_active) return
    initial_template = .true.
    initial_started = monotonic_seconds(clock_ok)
    call update_estimate_and_draw()
  end subroutine progress_set_initial_template

  subroutine progress_finish_initial(estimate)
    character(len=*), intent(in) :: estimate

    if (.not. bar_active) return
    current_message = 'Current estimate: ' // style_estimate(estimate)
    call update_estimate_and_draw()
    initial_template = .false.
  end subroutine progress_finish_initial

  subroutine progress_set_estimate(estimate)
    character(len=*), intent(in) :: estimate

    if (.not. bar_active) return
    current_message = 'Current estimate: ' // style_estimate(estimate)
    call update_estimate_and_draw()
  end subroutine progress_set_estimate

  function style_estimate(estimate) result(styled)
    character(len=*), intent(in) :: estimate
    character(len=:), allocatable :: styled

    if (color_mode) then
       styled = escape_char // '[32m' // estimate // escape_char // '[0m'
    else
       styled = estimate
    end if
  end function style_estimate

  subroutine progress_set_length(length)
    integer(int64), intent(in) :: length

    if (.not. bar_active) return
    bar_length = length
    call update_estimate_and_draw()
  end subroutine progress_set_length

  subroutine progress_inc(delta)
    integer(int64), intent(in) :: delta

    if (.not. bar_active) return
    bar_position = bar_position + delta
  end subroutine progress_inc

  subroutine progress_finish_clear()
    if (.not. bar_active) return
    if (have_drawn) call write_stderr(progress_clear_sequence(previous_rows))
    call release_progress_state()
  end subroutine progress_finish_clear

  subroutine progress_abort()
    call progress_finish_clear()
  end subroutine progress_abort

  subroutine progress_tick_handler()
    if (.not. bar_active) return
    tick_index = modulo(tick_index + 1, progress_tick_count)
    call update_estimate_and_draw()
  end subroutine progress_tick_handler

  subroutine update_estimate_and_draw()
    real(real64) :: now
    logical :: clock_ok

    now = monotonic_seconds(clock_ok)
    call progress_estimator_record(estimator, bar_position, now)
    call draw_current_frame(now)
  end subroutine update_estimate_and_draw

  function query_terminal_width() result(width)
    integer :: width
    logical :: width_ok
    integer :: raw_width

    raw_width = stderr_width(width_ok)
    if (width_ok .and. raw_width > 0) then
       width = raw_width
    else
       width = progress_default_width
    end if
  end function query_terminal_width

  subroutine draw_current_frame(now)
    real(real64), intent(in) :: now
    character(len=:), allocatable :: spinner, eta_text, line, frame
    real(real64) :: fraction, elapsed
    integer :: width
    logical :: has_header

    width = query_terminal_width()
    spinner = progress_spinner_glyph(tick_index)
    eta_text = progress_format_duration( &
         progress_estimator_eta(estimator, bar_position, bar_length))
    fraction = progress_fraction(bar_position, bar_length)
    if (initial_template) then
       elapsed = now - initial_started
       if (elapsed < 0.0_real64) elapsed = 0.0_real64
       line = progress_initial_line(spinner, progress_format_duration(elapsed), &
            eta_text, fraction, width)
    else
       line = progress_default_line(spinner, current_message, eta_text, fraction, width)
    end if
    has_header = allocated(current_header)
    if (has_header) has_header = len(current_header) > 0
    if (has_header) then
       frame = current_header // achar(10) // line
    else
       frame = line
    end if
    if (have_drawn) call write_stderr(progress_clear_sequence(previous_rows))
    call write_stderr(frame)
    if (has_header) then
       previous_rows = progress_row_count(current_header, line, width)
    else
       previous_rows = progress_row_count('', line, width)
    end if
    have_drawn = .true.
  end subroutine draw_current_frame

end module progress_mod
