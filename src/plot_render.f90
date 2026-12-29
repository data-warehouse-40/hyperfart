module plot_render_mod
  use, intrinsic :: iso_fortran_env, only: real64
  implicit none
  private

  public :: histogram_t, command_histogram_t, compute_histogram, &
            render_terminal_histogram, render_svg_histogram, xml_escape, &
            histogram_bin_count_min, histogram_bin_count_max, &
            histogram_bar_width

  ! Bounded bin count accepted by the CLI and the renderer.
  integer, parameter :: histogram_bin_count_min = 1
  integer, parameter :: histogram_bin_count_max = 100
  integer, parameter :: histogram_bar_width = 40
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

  pure function xml_escape(text) result(out)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: out
    character(len=6) :: escaped
    integer :: i, pos, n, esc_len

    n = len(text)
    allocate(character(len=max(1, n * 6)) :: out)
    pos = 0
    do i = 1, n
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
