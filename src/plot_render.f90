module plot_render_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  implicit none
  private

  public :: histogram_t, command_histogram_t, compute_histogram, &
            render_terminal_histogram, render_svg_histogram, xml_escape, &
            histogram_bin_count_min, histogram_bin_count_max, &
            histogram_bar_width, progression_t, command_progression_t, &
            render_terminal_progression, render_svg_progression, &
            progression_plot_width

  ! Bounded bin count accepted by the CLI and the renderer.
  integer, parameter :: histogram_bin_count_min = 1
  integer, parameter :: histogram_bin_count_max = 100
  integer, parameter :: histogram_bar_width = 40
  integer, parameter :: progression_plot_width = 32
  integer, parameter :: svg_width = 800
  integer, parameter :: svg_margin = 40
  integer, parameter :: svg_top = 50
  integer, parameter :: svg_panel_height = 220
  integer, parameter :: svg_plot_height = 100
  integer, parameter :: svg_axis_offset = 170

  type :: histogram_t
    integer :: bin_count = 0
    integer :: sample_count = 0
    logical :: all_equal = .false.
    real(real64) :: minimum = 0.0_real64
    real(real64) :: maximum = 0.0_real64
    integer, allocatable :: counts(:)
    real(real64), allocatable :: lows(:)
    real(real64), allocatable :: highs(:)
  end type histogram_t

  type :: command_histogram_t
    character(len=:), allocatable :: command
    type(histogram_t) :: hist
  end type command_histogram_t

  type :: progression_t
    integer :: sample_count = 0
    logical :: moving_average_enabled = .false.
    integer :: moving_average_width = 0
    real(real64) :: minimum = 0.0_real64
    real(real64) :: maximum = 0.0_real64
    real(real64), allocatable :: values(:)
    real(real64), allocatable :: average(:)
  end type progression_t

  type :: command_progression_t
    character(len=:), allocatable :: command
    type(progression_t) :: prog
  end type command_progression_t

contains

  pure subroutine compute_histogram(values, n_bins, hist)
    real(real64), intent(in) :: values(:)
    integer, intent(in) :: n_bins
    type(histogram_t), intent(out) :: hist
    integer :: i, idx, count
    real(real64) :: minimum, maximum, span, width, position

    hist = histogram_t()
    count = size(values)
    hist%sample_count = count
    if (count < 1) return
    if (n_bins < histogram_bin_count_min .or. &
        n_bins > histogram_bin_count_max) return

    minimum = values(1)
    maximum = values(1)
    do i = 2, count
       if (values(i) < minimum) minimum = values(i)
       if (values(i) > maximum) maximum = values(i)
    end do
    hist%minimum = minimum
    hist%maximum = maximum

    if (.not. (maximum > minimum)) then
       hist%all_equal = .true.
       hist%bin_count = 1
       allocate(hist%counts(1))
       allocate(hist%lows(1))
       allocate(hist%highs(1))
       hist%counts(1) = count
       hist%lows(1) = minimum
       hist%highs(1) = minimum
       return
    end if

    hist%bin_count = n_bins
    allocate(hist%counts(n_bins))
    allocate(hist%lows(n_bins))
    allocate(hist%highs(n_bins))
    hist%counts = 0

    span = maximum - minimum
    width = span / real(n_bins, real64)
    do i = 1, n_bins
       hist%lows(i) = minimum + width * real(i - 1, real64)
       hist%highs(i) = minimum + width * real(i, real64)
    end do
    hist%lows(1) = minimum
    hist%highs(n_bins) = maximum

    do i = 1, count
       position = (values(i) - minimum) / span * real(n_bins, real64)
       idx = int(floor(position))
       if (idx < 0) idx = 0
       if (idx > n_bins - 1) idx = n_bins - 1
       hist%counts(idx + 1) = hist%counts(idx + 1) + 1
    end do
  end subroutine compute_histogram

  pure function histogram_range_label(hist, bin_index) result(label)
    type(histogram_t), intent(in) :: hist
    integer, intent(in) :: bin_index
    character(len=:), allocatable :: label
    character(len=1) :: close_char

    if (hist%all_equal) then
       label = '[' // format_hist_number(hist%lows(bin_index)) // ']'
       return
    end if
    if (bin_index == hist%bin_count) then
       close_char = ']'
    else
       close_char = ')'
    end if
    label = '[' // format_hist_number(hist%lows(bin_index)) // ', ' // &
            format_hist_number(hist%highs(bin_index)) // close_char
  end function histogram_range_label

  pure function histogram_bar(count, max_count) result(width)
    integer, intent(in) :: count, max_count
    integer :: width

    if (count <= 0 .or. max_count <= 0) then
       width = 0
       return
    end if
    width = (count * histogram_bar_width) / max_count
    if (width < 1) width = 1
    if (width > histogram_bar_width) width = histogram_bar_width
  end function histogram_bar

  pure function histogram_max_count(hist) result(max_count)
    type(histogram_t), intent(in) :: hist
    integer :: max_count, i

    max_count = 0
    do i = 1, size(hist%counts)
       if (hist%counts(i) > max_count) max_count = hist%counts(i)
    end do
  end function histogram_max_count

  function render_terminal_histogram(command_index, hist) result(text)
    integer, intent(in) :: command_index
    type(histogram_t), intent(in) :: hist
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)
    integer :: i, max_count, bar
    character(len=:), allocatable :: line

    text = '  Histogram for Command ' // int_to_text(command_index) // &
           ' (bins=' // int_to_text(hist%bin_count) // ', samples=' // &
           int_to_text(hist%sample_count) // '):'
    max_count = histogram_max_count(hist)
    do i = 1, hist%bin_count
       bar = histogram_bar(hist%counts(i), max_count)
       line = '    bin ' // int_to_text(i) // ' ' // &
              histogram_range_label(hist, i) // ' count=' // &
              int_to_text(hist%counts(i)) // ' |' // repeat('#', bar)
       text = text // nl // line
    end do
  end function render_terminal_histogram

  function render_svg_histogram(metric, commands) result(svg)
    character(len=*), intent(in) :: metric
    type(command_histogram_t), intent(in) :: commands(:)
    character(len=:), allocatable :: svg
    character(len=1), parameter :: nl = achar(10)
    integer :: total_height, i

    total_height = svg_top + max(1, size(commands)) * svg_panel_height + 20
    svg = '<?xml version="1.0" encoding="UTF-8"?>' // nl // &
          '<svg xmlns="http://www.w3.org/2000/svg" width="' // &
          int_to_text(svg_width) // '" height="' // &
          int_to_text(total_height) // '" viewBox="0 0 ' // &
          int_to_text(svg_width) // ' ' // int_to_text(total_height) // '">' // nl // &
          '<title>hyperfart-plot histogram: ' // xml_escape(metric) // '</title>' // nl // &
          '<rect x="0" y="0" width="' // int_to_text(svg_width) // &
          '" height="' // int_to_text(total_height) // &
          '" fill="#ffffff"/>' // nl
    do i = 1, size(commands)
       call append_svg_panel(svg, i, metric, commands(i))
    end do
    svg = svg // '</svg>' // nl
  end function render_svg_histogram

  subroutine append_svg_panel(svg, command_index, metric, item)
    character(len=:), allocatable, intent(inout) :: svg
    integer, intent(in) :: command_index
    character(len=*), intent(in) :: metric
    type(command_histogram_t), intent(in) :: item
    character(len=1), parameter :: nl = achar(10)
    integer :: top, baseline, plot_left, plot_right, plot_width
    integer :: bin_width, i, bar_height, max_count, x, rect_width, rect_y
    character(len=:), allocatable :: text

    top = svg_top + (command_index - 1) * svg_panel_height
    baseline = top + svg_axis_offset
    plot_left = svg_margin
    plot_right = svg_width - svg_margin
    plot_width = plot_right - plot_left

    svg = svg // '<g>' // nl
    svg = svg // '<text x="' // int_to_text(plot_left) // '" y="' // &
          int_to_text(top + 24) // '" font-size="14" fill="#000000">' // &
          'Command ' // int_to_text(command_index) // ': ' // &
          xml_escape(item%command) // '</text>' // nl
    svg = svg // '<text x="' // int_to_text(plot_left) // '" y="' // &
          int_to_text(top + 44) // '" font-size="12" fill="#333333">' // &
          'Metric: ' // xml_escape(metric) // '</text>' // nl
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline) // '" x2="' // int_to_text(plot_right) // &
          '" y2="' // int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl

    if (item%hist%bin_count > 0) then
       max_count = histogram_max_count(item%hist)
       bin_width = plot_width / item%hist%bin_count
       if (bin_width < 1) bin_width = 1
       do i = 1, item%hist%bin_count
          x = plot_left + (i - 1) * bin_width
          rect_width = bin_width - 2
          if (rect_width < 1) rect_width = 1
          if (rect_width > plot_width) rect_width = plot_width
          bar_height = 0
          if (max_count > 0) then
             bar_height = (item%hist%counts(i) * svg_plot_height) / max_count
             if (item%hist%counts(i) > 0 .and. bar_height < 1) bar_height = 1
          end if
          rect_y = baseline - bar_height
          svg = svg // '<rect x="' // int_to_text(x) // '" y="' // &
                int_to_text(rect_y) // '" width="' // int_to_text(rect_width) // &
                '" height="' // int_to_text(bar_height) // &
                '" fill="#4c72b0"/>' // nl
          text = histogram_range_label(item%hist, i) // &
                 ' count=' // int_to_text(item%hist%counts(i))
          svg = svg // '<text x="' // int_to_text(x) // '" y="' // &
                int_to_text(baseline + 16) // &
                '" font-size="8" fill="#000000">' // xml_escape(text) // &
                '</text>' // nl
       end do
    end if
    svg = svg // '</g>' // nl
  end subroutine append_svg_panel

  pure function progression_column(value, minimum, maximum) result(column)
    real(real64), intent(in) :: value, minimum, maximum
    integer :: column
    real(real64) :: relative

    if (.not. (maximum > minimum)) then
       column = 0
       return
    end if
    relative = (value - minimum) / (maximum - minimum)
    column = int(floor(relative * real(progression_plot_width - 1, real64)))
    if (column < 0) column = 0
    if (column > progression_plot_width - 1) column = progression_plot_width - 1
  end function progression_column

  function render_terminal_progression(command_index, prog) result(text)
    integer, intent(in) :: command_index
    type(progression_t), intent(in) :: prog
    character(len=:), allocatable :: text, line, average_label
    character(len=1), parameter :: nl = achar(10)
    logical :: has_average
    integer :: i, column, row_count

    if (prog%moving_average_enabled) then
       average_label = int_to_text(prog%moving_average_width)
    else
       average_label = 'none'
    end if
    text = '  Progression for Command ' // int_to_text(command_index) // ':' // nl // &
           '    samples=' // int_to_text(prog%sample_count) // &
           ' moving_average_width=' // average_label // nl // &
           '    min=' // format_hist_number(prog%minimum) // &
           ' max=' // format_hist_number(prog%maximum)
    if (prog%moving_average_enabled) then
       text = text // nl // '    ' // left_pad('index', 6) // ' ' // &
              left_pad('sample', 15) // ' ' // left_pad('moving_avg', 15) // &
              ' |plot'
    else
       text = text // nl // '    ' // left_pad('index', 6) // ' ' // &
              left_pad('sample', 15) // ' |plot'
    end if
    has_average = .false.
    if (prog%moving_average_enabled) then
       if (allocated(prog%average)) then
          if (size(prog%average) == prog%sample_count) has_average = .true.
       end if
    end if
    row_count = 0
    if (allocated(prog%values)) then
       row_count = min(prog%sample_count, size(prog%values))
    end if
    do i = 1, row_count
       line = repeat('.', progression_plot_width)
       column = progression_column(prog%values(i), prog%minimum, prog%maximum)
       line(column + 1:column + 1) = '*'
       if (has_average) then
          column = progression_column(prog%average(i), prog%minimum, &
                                      prog%maximum)
          if (line(column + 1:column + 1) /= '*') then
             line(column + 1:column + 1) = 'o'
          end if
       end if
       if (has_average) then
          text = text // nl // '    ' // left_pad(int_to_text(i), 6) // ' ' // &
                 left_pad(format_hist_number(prog%values(i)), 15) // ' ' // &
                 left_pad(format_hist_number(prog%average(i)), 15) // &
                 ' |' // line
       else
          text = text // nl // '    ' // left_pad(int_to_text(i), 6) // ' ' // &
                 left_pad(format_hist_number(prog%values(i)), 15) // &
                 ' |' // line
       end if
    end do
  end function render_terminal_progression

  pure function left_pad(text, width) result(out)
    character(len=*), intent(in) :: text
    integer, intent(in) :: width
    character(len=:), allocatable :: out

    if (len(text) >= width) then
       out = text
    else
       out = repeat(' ', width - len(text)) // text
    end if
  end function left_pad

  function render_svg_progression(metric, commands) result(svg)
    character(len=*), intent(in) :: metric
    type(command_progression_t), intent(in) :: commands(:)
    character(len=:), allocatable :: svg
    character(len=1), parameter :: nl = achar(10)
    integer :: total_height, i

    total_height = svg_top + max(1, size(commands)) * svg_panel_height + 20
    svg = '<?xml version="1.0" encoding="UTF-8"?>' // nl // &
          '<svg xmlns="http://www.w3.org/2000/svg" width="' // &
          int_to_text(svg_width) // '" height="' // &
          int_to_text(total_height) // '" viewBox="0 0 ' // &
          int_to_text(svg_width) // ' ' // int_to_text(total_height) // '">' // nl // &
          '<title>hyperfart-plot progression: ' // xml_escape(metric) // &
          '</title>' // nl // &
          '<rect x="0" y="0" width="' // int_to_text(svg_width) // &
          '" height="' // int_to_text(total_height) // &
          '" fill="#ffffff"/>' // nl
    do i = 1, size(commands)
       call append_svg_progression_panel(svg, i, metric, commands(i))
    end do
    svg = svg // '</svg>' // nl
  end function render_svg_progression

  subroutine append_svg_progression_panel(svg, command_index, metric, item)
    character(len=:), allocatable, intent(inout) :: svg
    integer, intent(in) :: command_index
    character(len=*), intent(in) :: metric
    type(command_progression_t), intent(in) :: item
    character(len=1), parameter :: nl = achar(10)
    integer :: top, baseline, plot_left, plot_right, plot_width
    integer :: i, x, y, row_count
    real(real64) :: span
    character(len=:), allocatable :: text, points

    top = svg_top + (command_index - 1) * svg_panel_height
    baseline = top + svg_axis_offset
    plot_left = svg_margin
    plot_right = svg_width - svg_margin
    plot_width = plot_right - plot_left
    span = item%prog%maximum - item%prog%minimum

    svg = svg // '<g>' // nl
    svg = svg // '<text x="' // int_to_text(plot_left) // '" y="' // &
          int_to_text(top + 24) // '" font-size="14" fill="#000000">' // &
          'Command ' // int_to_text(command_index) // ': ' // &
          xml_escape(item%command) // '</text>' // nl
    svg = svg // '<text x="' // int_to_text(plot_left) // '" y="' // &
          int_to_text(top + 44) // '" font-size="12" fill="#333333">' // &
          'Metric: ' // xml_escape(metric) // '</text>' // nl
    if (item%prog%moving_average_enabled) then
       text = 'samples=' // int_to_text(item%prog%sample_count) // &
              ' moving_average_width=' // &
              int_to_text(item%prog%moving_average_width)
    else
       text = 'samples=' // int_to_text(item%prog%sample_count) // &
              ' moving_average_width=none'
    end if
    text = text // ' min=' // format_hist_number(item%prog%minimum) // &
           ' max=' // format_hist_number(item%prog%maximum)
    svg = svg // '<text x="' // int_to_text(plot_left) // '" y="' // &
          int_to_text(top + 60) // '" font-size="10" fill="#333333">' // &
          xml_escape(text) // '</text>' // nl
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline) // '" x2="' // int_to_text(plot_right) // &
          '" y2="' // int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl

    row_count = 0
    if (allocated(item%prog%values)) then
       row_count = min(item%prog%sample_count, size(item%prog%values))
    end if
    do i = 1, row_count
       x = progression_svg_x(i, item%prog%sample_count, plot_left, plot_width)
       y = progression_svg_y(item%prog%values(i), item%prog%minimum, span, &
                             baseline)
       svg = svg // '<circle cx="' // int_to_text(x) // '" cy="' // &
             int_to_text(y) // '" r="3" fill="#4c72b0"/>' // nl
    end do

    if (item%prog%moving_average_enabled .and. row_count > 0) then
       if (allocated(item%prog%average)) then
          if (size(item%prog%average) == item%prog%sample_count) then
             points = ''
             do i = 1, row_count
                x = progression_svg_x(i, item%prog%sample_count, plot_left, &
                                      plot_width)
                y = progression_svg_y(item%prog%average(i), item%prog%minimum, &
                                      span, baseline)
                if (i == 1) then
                   points = int_to_text(x) // ',' // int_to_text(y)
                else
                   points = points // ' ' // int_to_text(x) // ',' // &
                            int_to_text(y)
                end if
             end do
             svg = svg // '<polyline fill="none" stroke="#dd8452" ' // &
                   'stroke-width="2" points="' // points // '"/>' // nl
          end if
       end if
    end if
    svg = svg // '</g>' // nl
  end subroutine append_svg_progression_panel

  pure integer function progression_svg_x(index, count, left, width) result(x)
    integer, intent(in) :: index, count, left, width
    integer(int64) :: offset

    if (count <= 1) then
       x = left + width / 2
       return
    end if
    offset = int(index - 1, int64) * int(width, int64) / int(count - 1, int64)
    x = left + int(offset)
  end function progression_svg_x

  pure integer function progression_svg_y(value, minimum, span, baseline) result(y)
    real(real64), intent(in) :: value, minimum, span
    integer, intent(in) :: baseline
    integer :: offset
    real(real64) :: relative

    if (.not. (span > 0.0_real64)) then
       y = baseline - svg_plot_height / 2
       return
    end if
    relative = (value - minimum) / span
    offset = int(floor(relative * real(svg_plot_height, real64)))
    if (offset < 0) offset = 0
    if (offset > svg_plot_height) offset = svg_plot_height
    y = baseline - offset
  end function progression_svg_y

  pure function xml_escape(text) result(out)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: out
    character(len=6) :: escaped
    character(len=3), parameter :: replacement = char(239) // char(191) // char(189)
    integer :: i, pos, n, esc_len, code

    n = len(text)
    allocate(character(len=max(1, n * 6)) :: out)
    pos = 0
    do i = 1, n
       code = ichar(text(i:i))
       if (code >= 0 .and. code <= 31) then
          if (code == 9 .or. code == 10 .or. code == 13) then
             escaped = ' '
             escaped(1:1) = text(i:i)
             esc_len = 1
          else
             escaped = replacement
             esc_len = 3
          end if
       else
          select case (text(i:i))
          case ('&')
             escaped = '&amp;'
             esc_len = 5
          case ('<')
             escaped = '&lt;'
             esc_len = 4
          case ('>')
             escaped = '&gt;'
             esc_len = 4
          case ('"')
             escaped = '&quot;'
             esc_len = 6
          case ("'")
             escaped = '&apos;'
             esc_len = 6
          case default
             escaped = ' '
             escaped(1:1) = text(i:i)
             esc_len = 1
          end select
       end if
       out(pos + 1:pos + esc_len) = escaped(1:esc_len)
       pos = pos + esc_len
    end do
    out = out(1:pos)
  end function xml_escape

  pure function format_hist_number(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(ES15.6E3)') value
    text = trim(adjustl(buffer))
  end function format_hist_number

  pure function int_to_text(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int_to_text

end module plot_render_mod
