module plot_render_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use plot_stats_mod, only: whisker_t, comparison_data_t, &
                            comparison_label_t, summary_stats_t, &
                            percentiles_t, welch_result_t, &
                            compute_percentiles, convert_time_value, &
                            comparison_bar_width, comparison_svg_y, &
                            parametrized_data_t, &
                            parametrized_terminal_column, &
                            parametrized_svg_x, parametrized_svg_y, &
                            is_time_metric
  implicit none
  private

  public :: histogram_t, command_histogram_t, compute_histogram, &
            render_terminal_histogram, render_svg_histogram, xml_escape, &
            histogram_bin_count_min, histogram_bin_count_max, &
            histogram_bar_width, histogram_log_bar, &
            progression_t, command_progression_t, &
            render_terminal_progression, render_svg_progression, &
            progression_plot_width, command_whisker_t, &
            render_terminal_whisker, render_svg_whisker, &
            whisker_plot_width, render_terminal_comparison, &
            render_svg_comparison, render_terminal_parametrized, &
            render_svg_parametrized, parametrized_plot_width, &
            parametrized_cap_half_width, render_html_document, &
            json_escape, json_string, json_number, json_integer, &
            json_optional_number, json_command_record, json_file_record, &
            json_comparison_member, json_parametrized_member, &
            json_summary_document, summary_table_row_t, &
            summary_width_function, render_summary_table, &
            render_command_summary_table, format_human_number, &
            summary_unit_suffix, format_summary_real_cell

  abstract interface
     pure function summary_width_function(text) result(width)
       character(len=*), intent(in) :: text
       integer :: width
     end function summary_width_function
  end interface

  type :: summary_table_row_t
    character(len=:), allocatable :: field
    character(len=:), allocatable :: value
  end type summary_table_row_t

  ! Bounded bin count accepted by the CLI and the renderer.
  integer, parameter :: histogram_bin_count_min = 1
  integer, parameter :: histogram_bin_count_max = 100
  integer, parameter :: histogram_bar_width = 40
  integer, parameter :: progression_plot_width = 32
  integer, parameter :: whisker_plot_width = 32
  integer, parameter :: svg_width = 800
  integer, parameter :: svg_margin = 40
  integer, parameter :: svg_top = 50
  integer, parameter :: svg_panel_height = 220
  integer, parameter :: svg_plot_height = 100
  integer, parameter :: svg_axis_offset = 170
  integer, parameter :: whisker_svg_panel_height = 240
  integer, parameter :: progression_svg_panel_height = 240
  integer, parameter :: parametrized_svg_panel_height = 240
  integer, parameter :: whisker_svg_box_width = 64
  integer, parameter :: whisker_svg_cap_half_width = 16
  integer, parameter :: whisker_svg_min_box_height = 8
  integer, parameter :: whisker_svg_min_whisker_reach = 2
  integer, parameter :: histogram_svg_tick_font = 10
  integer, parameter :: histogram_svg_bar_label_font = 9
  integer, parameter :: histogram_svg_max_ticks = 5
  integer, parameter :: histogram_svg_label_len = 512
  integer, parameter :: histogram_svg_max_boxes = 256
  integer, parameter :: comparison_bar_columns = 40
  integer, parameter :: comparison_plot_height = 100
  integer, parameter :: comparison_header_height = 78
  integer, parameter :: comparison_file_line_height = 14
  integer, parameter :: comparison_panel_footer = 24
  integer, parameter :: parametrized_plot_width = 32
  integer, parameter :: parametrized_cap_half_width = 5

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

  type :: command_whisker_t
    character(len=:), allocatable :: command
    type(whisker_t) :: whisk
  end type command_whisker_t

contains

  pure subroutine compute_histogram(values, n_bins, hist, lower_bound, &
                                    upper_bound)
    real(real64), intent(in) :: values(:)
    integer, intent(in) :: n_bins
    type(histogram_t), intent(out) :: hist
    real(real64), intent(in), optional :: lower_bound, upper_bound
    integer :: i, idx, count
    real(real64) :: minimum, maximum, range_lower, range_upper
    real(real64) :: span, width, position
    logical :: has_lower, has_upper, has_bounds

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
    hist%maximum = maximum
    has_lower = present(lower_bound)
    has_upper = present(upper_bound)
    has_bounds = has_lower .or. has_upper

    if (.not. has_bounds) then
       range_lower = minimum
       range_upper = maximum
       hist%minimum = minimum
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
    else
       if (has_lower) then
          range_lower = lower_bound
       else
          range_lower = minimum
       end if
       if (has_upper) then
          range_upper = upper_bound
       else
          range_upper = maximum
       end if
       if (.not. (range_upper > range_lower)) return
       hist%minimum = range_lower
       hist%maximum = range_upper
    end if

    hist%bin_count = n_bins
    allocate(hist%counts(n_bins))
    allocate(hist%lows(n_bins))
    allocate(hist%highs(n_bins))
    hist%counts = 0

    span = range_upper - range_lower
    width = span / real(n_bins, real64)
    do i = 1, n_bins
       hist%lows(i) = range_lower + width * real(i - 1, real64)
       hist%highs(i) = range_lower + width * real(i, real64)
    end do
    hist%lows(1) = range_lower
    hist%highs(n_bins) = range_upper

    do i = 1, count
       if (has_bounds) then
          if (values(i) < range_lower .or. values(i) > range_upper) cycle
       end if
       position = (values(i) - range_lower) / span * real(n_bins, real64)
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

  pure function histogram_log_bar(count, max_count, extent) result(size)
    integer, intent(in) :: count, max_count, extent
    integer :: size

    if (count <= 0 .or. max_count <= 0 .or. extent <= 0) then
       size = 0
       return
    end if
    size = int(floor(log(real(count + 1, real64)) / &
                     log(real(max_count + 1, real64)) * &
                     real(extent, real64)))
    if (size < 1) size = 1
    if (size > extent) size = extent
  end function histogram_log_bar

  pure function histogram_max_count(hist) result(max_count)
    type(histogram_t), intent(in) :: hist
    integer :: max_count, i

    max_count = 0
    do i = 1, size(hist%counts)
       if (hist%counts(i) > max_count) max_count = hist%counts(i)
    end do
  end function histogram_max_count

  function render_terminal_histogram(command_index, hist, log_count, label) &
       result(text)
    integer, intent(in) :: command_index
    type(histogram_t), intent(in) :: hist
    logical, intent(in), optional :: log_count
    character(len=*), intent(in), optional :: label
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)
    integer :: i, max_count, bar
    logical :: log_scale
    character(len=:), allocatable :: line

    log_scale = .false.
    if (present(log_count)) log_scale = log_count
    if (present(label)) then
       text = '  Histogram for Command ' // int_to_text(command_index) // &
              ': ' // label // ' (bins=' // int_to_text(hist%bin_count) // &
              ', samples=' // int_to_text(hist%sample_count) // '):'
    else
       text = '  Histogram for Command ' // int_to_text(command_index) // &
              ' (bins=' // int_to_text(hist%bin_count) // ', samples=' // &
              int_to_text(hist%sample_count) // '):'
    end if
    max_count = histogram_max_count(hist)
    do i = 1, hist%bin_count
       if (log_scale) then
          bar = histogram_log_bar(hist%counts(i), max_count, &
                                  histogram_bar_width)
       else
          bar = histogram_bar(hist%counts(i), max_count)
       end if
       line = '    bin ' // int_to_text(i) // ' ' // &
              histogram_range_label(hist, i) // ' count=' // &
              int_to_text(hist%counts(i)) // ' |' // repeat('#', bar)
       text = text // nl // line
    end do
  end function render_terminal_histogram

  function render_svg_histogram(metric, commands, title, log_count) result(svg)
    character(len=*), intent(in) :: metric
    type(command_histogram_t), intent(in) :: commands(:)
    character(len=*), intent(in), optional :: title
    logical, intent(in), optional :: log_count
    character(len=:), allocatable :: svg, title_text
    character(len=1), parameter :: nl = achar(10)
    integer :: total_height, i

    if (present(title)) then
       title_text = xml_escape(title)
    else
       title_text = 'hyperfart-plot histogram: ' // xml_escape(metric)
    end if
    total_height = svg_top + max(1, size(commands)) * svg_panel_height + 20
    svg = '<?xml version="1.0" encoding="UTF-8"?>' // nl // &
          '<svg xmlns="http://www.w3.org/2000/svg" width="' // &
          int_to_text(svg_width) // '" height="' // &
          int_to_text(total_height) // '" viewBox="0 0 ' // &
          int_to_text(svg_width) // ' ' // int_to_text(total_height) // '">' // nl // &
          '<title>' // title_text // '</title>' // nl // &
          '<rect x="0" y="0" width="' // int_to_text(svg_width) // &
          '" height="' // int_to_text(total_height) // &
          '" fill="#ffffff"/>' // nl
    do i = 1, size(commands)
       if (present(log_count)) then
          call append_svg_panel(svg, i, metric, commands(i), log_count)
       else
          call append_svg_panel(svg, i, metric, commands(i))
       end if
    end do
    svg = svg // '</svg>' // nl
  end function render_svg_histogram

  pure function format_hist_svg_number(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=histogram_svg_label_len) :: buffer
    integer :: i, last, dot
    logical :: nonzero

    if (abs(value) < epsilon(1.0_real64)) then
       text = '0'
       return
    end if
    write(buffer, '(F0.4)') value
    text = trim(adjustl(buffer))
    if (len(text) > 0) then
       if (text(1:1) == '.') then
          text = '0' // text
       else if (len(text) >= 2) then
          if (text(1:2) == '-.') text = '-0' // text(2:)
       end if
    end if
    dot = index(text, '.')
    if (dot > 0) then
       last = len(text)
       do while (last > dot .and. text(last:last) == '0')
          last = last - 1
       end do
       if (last == dot) last = last - 1
       if (last >= 1) then
          text = text(1:last)
       else
          text = '0'
       end if
    end if
    if (len(text) > 0) then
       if (text(1:1) == '-') then
          nonzero = .false.
          do i = 2, len(text)
             if (text(i:i) /= '0' .and. text(i:i) /= '.') then
                nonzero = .true.
             end if
          end do
          if (.not. nonzero) text = '0'
       end if
    end if
  end function format_hist_svg_number

  pure function histogram_svg_unit(metric) result(unit)
    character(len=*), intent(in) :: metric
    character(len=:), allocatable :: unit
    integer :: lb, rb

    unit = ''
    lb = index(metric, '[')
    if (lb > 0) then
       rb = index(metric(lb + 1:), ']')
       if (rb > 1) then
          unit = metric(lb + 1:lb + rb - 1)
          return
       end if
    end if
    if (is_time_metric(metric)) then
       unit = 's'
    else if (metric == 'memory_peak_resident') then
       unit = 'B'
    end if
  end function histogram_svg_unit

  pure function histogram_svg_tick_label(value, unit) result(label)
    real(real64), intent(in) :: value
    character(len=*), intent(in) :: unit
    character(len=:), allocatable :: label

    label = format_hist_svg_number(value)
    if (len(unit) > 0) label = label // ' ' // unit
  end function histogram_svg_tick_label

  pure function whisker_svg_tick_label(value, unit, use_ms) result(label)
    real(real64), intent(in) :: value
    character(len=*), intent(in) :: unit
    logical, intent(in) :: use_ms
    character(len=:), allocatable :: label
    real(real64) :: display_value

    display_value = value
    if (use_ms) then
       display_value = real(nint(value * 10000.0_real64), real64) / &
                      10.0_real64
    end if
    label = format_hist_svg_number(display_value)
    if (use_ms) then
       label = label // ' ms'
    else if (len(unit) > 0) then
       label = label // ' ' // unit
    end if
  end function whisker_svg_tick_label

  pure function histogram_svg_bar_height(count, max_count, log_scale) &
       result(height)
    integer, intent(in) :: count, max_count
    logical, intent(in) :: log_scale
    integer :: height

    height = 0
    if (max_count <= 0) return
    if (log_scale) then
       height = histogram_log_bar(count, max_count, svg_plot_height)
    else
       height = (count * svg_plot_height) / max_count
       if (count > 0 .and. height < 1) height = 1
    end if
  end function histogram_svg_bar_height

  pure function histogram_svg_text_width(chars, font_size) result(width)
    integer, intent(in) :: chars, font_size
    integer :: width

    width = (chars * 3 * font_size + 4) / 5 + 4
  end function histogram_svg_text_width

  pure integer function histogram_svg_anchor(chars, x, font_size) &
       result(anchor)
    integer, intent(in) :: chars, x, font_size
    integer :: width, left2, right2

    width = histogram_svg_text_width(chars, font_size)
    anchor = -1
    left2 = 2 * x - width
    right2 = 2 * x + width
    if (left2 >= 0 .and. right2 <= 2 * svg_width) then
       anchor = 1
       return
    end if
    left2 = 2 * x
    right2 = 2 * (x + width)
    if (left2 >= 0 .and. right2 <= 2 * svg_width) then
       anchor = 0
       return
    end if
    left2 = 2 * (x - width)
    right2 = 2 * x
    if (left2 >= 0 .and. right2 <= 2 * svg_width) then
       anchor = 2
    end if
  end function histogram_svg_anchor

  pure subroutine histogram_svg_text_box(chars, x, y, font_size, anchor, &
       left2, right2, top5, bottom5)
    integer, intent(in) :: chars, x, y, font_size, anchor
    integer, intent(out) :: left2, right2, top5, bottom5
    integer :: width

    width = histogram_svg_text_width(chars, font_size)
    if (anchor == 1) then
       left2 = 2 * x - width
       right2 = 2 * x + width
    else if (anchor == 2) then
       left2 = 2 * x - 2 * width
       right2 = 2 * x
    else
       left2 = 2 * x
       right2 = 2 * x + 2 * width
    end if
    top5 = 5 * y - 4 * font_size
    bottom5 = 5 * y + font_size
  end subroutine histogram_svg_text_box

  pure logical function histogram_svg_boxes_overlap(l1, r1, t1, b1, &
       l2, r2, t2, b2)
    integer, intent(in) :: l1, r1, t1, b1, l2, r2, t2, b2

    histogram_svg_boxes_overlap = l1 < r2 .and. r1 > l2 .and. &
         t1 < b2 .and. b1 > t2
  end function histogram_svg_boxes_overlap

  pure integer function svg_tick_gutter(tick_count, labels) result(plot_left)
    integer, intent(in) :: tick_count
    character(len=histogram_svg_label_len), intent(in) :: labels(:)
    integer :: k, max_len

    max_len = 0
    do k = 1, tick_count
       max_len = max(max_len, len_trim(labels(k)))
    end do
    plot_left = min(300, max(svg_margin, 12 + 6 * max_len + 6))
  end function svg_tick_gutter

  pure subroutine svg_select_y_ticks(tick_count, labels, ys, plot_left, &
       keep)
    integer, intent(in) :: tick_count
    character(len=histogram_svg_label_len), intent(in) :: labels(:)
    integer, intent(in) :: ys(:), plot_left
    logical, intent(out) :: keep(:)
    integer :: order(histogram_svg_max_ticks), order_count
    integer :: kept_l2(histogram_svg_max_ticks)
    integer :: kept_r2(histogram_svg_max_ticks)
    integer :: kept_t5(histogram_svg_max_ticks)
    integer :: kept_b5(histogram_svg_max_ticks)
    character(len=histogram_svg_label_len) :: &
         kept_labels(histogram_svg_max_ticks)
    integer :: p, k, label_chars, kept_count, c_l2, c_r2, c_t5, c_b5, j
    logical :: duplicate, collides

    keep = .false.
    kept_count = 0
    order_count = 0
    if (tick_count < 1) return
    order_count = 1
    order(1) = 1
    if (tick_count > 1) then
       order_count = order_count + 1
       order(order_count) = tick_count
    end if
    do k = 2, tick_count - 1
       order_count = order_count + 1
       order(order_count) = k
    end do
    do p = 1, order_count
       k = order(p)
       label_chars = len_trim(labels(k))
       call histogram_svg_text_box(label_chars, plot_left - 6, ys(k) + 3, &
            histogram_svg_tick_font, 2, c_l2, c_r2, c_t5, c_b5)
       if (c_l2 < 0 .or. c_r2 > 2 * svg_width .or. c_t5 < 0) cycle
       duplicate = .false.
       do j = 1, kept_count
          if (trim(labels(k)) == trim(kept_labels(j))) duplicate = .true.
       end do
       collides = .false.
       if (.not. duplicate) then
          do j = 1, kept_count
             if (histogram_svg_boxes_overlap(c_l2, c_r2, c_t5, c_b5, &
                  kept_l2(j), kept_r2(j), kept_t5(j), kept_b5(j))) then
                collides = .true.
             end if
          end do
       end if
       if (duplicate .or. collides) cycle
       keep(k) = .true.
       kept_count = kept_count + 1
       kept_labels(kept_count) = labels(k)
       kept_l2(kept_count) = c_l2
       kept_r2(kept_count) = c_r2
       kept_t5(kept_count) = c_t5
       kept_b5(kept_count) = c_b5
    end do
  end subroutine svg_select_y_ticks

  pure subroutine svg_select_x_ticks(tick_count, labels, xs, tick_y, &
       keep)
    integer, intent(in) :: tick_count, tick_y
    character(len=histogram_svg_label_len), intent(in) :: labels(:)
    integer, intent(in) :: xs(:)
    logical, intent(out) :: keep(:)
    integer :: order(histogram_svg_max_ticks), order_count
    integer :: kept_l2(histogram_svg_max_ticks)
    integer :: kept_r2(histogram_svg_max_ticks)
    integer :: kept_t5(histogram_svg_max_ticks)
    integer :: kept_b5(histogram_svg_max_ticks)
    character(len=histogram_svg_label_len) :: &
         kept_labels(histogram_svg_max_ticks)
    integer :: p, k, label_chars, anchor, kept_count
    integer :: c_l2, c_r2, c_t5, c_b5, j
    logical :: duplicate, collides

    keep = .false.
    kept_count = 0
    order_count = 0
    if (tick_count < 1) return
    order_count = 1
    order(1) = 1
    if (tick_count > 1) then
       order_count = order_count + 1
       order(order_count) = tick_count
    end if
    do k = 2, tick_count - 1
       order_count = order_count + 1
       order(order_count) = k
    end do
    do p = 1, order_count
       k = order(p)
       label_chars = len_trim(labels(k))
       anchor = histogram_svg_anchor(label_chars, xs(k), &
            histogram_svg_tick_font)
       if (anchor < 0) cycle
       call histogram_svg_text_box(label_chars, xs(k), tick_y, &
            histogram_svg_tick_font, anchor, c_l2, c_r2, c_t5, c_b5)
       if (c_l2 < 0 .or. c_r2 > 2 * svg_width .or. c_t5 < 0) cycle
       duplicate = .false.
       do j = 1, kept_count
          if (trim(labels(k)) == trim(kept_labels(j))) duplicate = .true.
       end do
       collides = .false.
       if (.not. duplicate) then
          do j = 1, kept_count
             if (histogram_svg_boxes_overlap(c_l2, c_r2, c_t5, c_b5, &
                  kept_l2(j), kept_r2(j), kept_t5(j), kept_b5(j))) then
                collides = .true.
             end if
          end do
       end if
       if (duplicate .or. collides) cycle
       keep(k) = .true.
       kept_count = kept_count + 1
       kept_labels(kept_count) = labels(k)
       kept_l2(kept_count) = c_l2
       kept_r2(kept_count) = c_r2
       kept_t5(kept_count) = c_t5
       kept_b5(kept_count) = c_b5
    end do
  end subroutine svg_select_x_ticks

  pure subroutine histogram_svg_select_x_ticks(hist, unit, plot_left, &
       bin_width, indices, labels, xs, tick_count)
    type(histogram_t), intent(in) :: hist
    character(len=*), intent(in) :: unit
    integer, intent(in) :: plot_left, bin_width
    integer, intent(out) :: indices(histogram_svg_max_ticks)
    integer, intent(out) :: xs(histogram_svg_max_ticks), tick_count
    character(len=histogram_svg_label_len), intent(out) :: &
         labels(histogram_svg_max_ticks)
    integer :: boundary_count, j, max_len, max_width, required_spacing
    integer :: stride_fit, stride_cap, stride, bw, n, k
    integer :: keep_count, p, idx, label_chars, tick_x, anchor
    integer :: l2, r2, t5, b5
    integer :: first_x, first_anchor, first_l2, first_r2
    integer :: last_x, last_anchor, last_l2, last_r2
    integer :: sel(histogram_svg_max_ticks)
    integer :: sel_l2(histogram_svg_max_ticks)
    integer :: sel_r2(histogram_svg_max_ticks)
    integer, allocatable :: cand(:)
    character(len=histogram_svg_label_len) :: all_labels(hist%bin_count + 1)
    logical :: keep_first, keep_last, duplicate, collides
    real(real64) :: value

    tick_count = 0
    if (hist%bin_count < 1) return
    if (hist%all_equal .or. (hist%bin_count == 1 .and. &
         .not. (hist%highs(1) > hist%lows(1)))) then
       labels(1) = histogram_svg_tick_label(hist%lows(1), unit)
       label_chars = len_trim(labels(1))
       anchor = histogram_svg_anchor(label_chars, plot_left, &
            histogram_svg_tick_font)
       if (anchor >= 0) then
          indices(1) = 0
          xs(1) = plot_left
          tick_count = 1
       end if
       return
    end if
    boundary_count = hist%bin_count + 1
    max_len = 0
    do j = 1, boundary_count
       if (j == 1) then
          value = hist%lows(1)
       else
          value = hist%highs(j - 1)
       end if
       all_labels(j) = histogram_svg_tick_label(value, unit)
       max_len = max(max_len, len_trim(all_labels(j)))
    end do
    max_width = histogram_svg_text_width(max_len, histogram_svg_tick_font)
    required_spacing = max_width + 4
    bw = max(1, bin_width)
    stride_fit = (required_spacing + bw - 1) / bw
    if (stride_fit < 1) stride_fit = 1
    stride_cap = max(1, (hist%bin_count + 3) / 4)
    stride = max(stride_fit, stride_cap)
    allocate(cand(hist%bin_count + 2))
    n = 0
    j = 0
    do while (j < hist%bin_count)
       n = n + 1
       cand(n) = j
       j = j + stride
    end do
    n = n + 1
    cand(n) = hist%bin_count

    first_x = plot_left
    label_chars = len_trim(all_labels(1))
    first_anchor = histogram_svg_anchor(label_chars, first_x, &
         histogram_svg_tick_font)
    keep_first = first_anchor >= 0
    if (keep_first) then
       call histogram_svg_text_box(label_chars, first_x, 0, &
            histogram_svg_tick_font, first_anchor, first_l2, first_r2, &
            t5, b5)
    end if
    last_x = plot_left + hist%bin_count * bw
    label_chars = len_trim(all_labels(boundary_count))
    last_anchor = histogram_svg_anchor(label_chars, last_x, &
         histogram_svg_tick_font)
    keep_last = last_anchor >= 0
    if (keep_last) then
       call histogram_svg_text_box(label_chars, last_x, 0, &
            histogram_svg_tick_font, last_anchor, last_l2, last_r2, t5, b5)
    end if
    if (keep_first .and. keep_last) then
       if (first_l2 < last_r2 .and. first_r2 > last_l2) keep_last = .false.
    end if

    keep_count = 0
    if (keep_first) then
       keep_count = 1
       sel(1) = 0
       sel_l2(1) = first_l2
       sel_r2(1) = first_r2
    end if
    do p = 2, n - 1
       idx = cand(p)
       label_chars = len_trim(all_labels(idx + 1))
       tick_x = plot_left + idx * bw
       anchor = histogram_svg_anchor(label_chars, tick_x, &
            histogram_svg_tick_font)
       if (anchor < 0) cycle
       call histogram_svg_text_box(label_chars, tick_x, 0, &
            histogram_svg_tick_font, anchor, l2, r2, t5, b5)
       duplicate = .false.
       do k = 1, keep_count
          if (all_labels(idx + 1) == all_labels(sel(k) + 1)) then
             duplicate = .true.
          end if
       end do
       if (.not. duplicate .and. keep_last) then
          if (all_labels(idx + 1) == all_labels(boundary_count)) then
             duplicate = .true.
          end if
       end if
       collides = .false.
       if (.not. duplicate) then
          do k = 1, keep_count
             if (l2 < sel_r2(k) .and. r2 > sel_l2(k)) then
                collides = .true.
             end if
          end do
          if (.not. collides .and. keep_last) then
             if (l2 < last_r2 .and. r2 > last_l2) collides = .true.
          end if
       end if
       if (.not. duplicate .and. .not. collides) then
          keep_count = keep_count + 1
          sel(keep_count) = idx
          sel_l2(keep_count) = l2
          sel_r2(keep_count) = r2
       end if
    end do
    if (keep_last) then
       keep_count = keep_count + 1
       sel(keep_count) = hist%bin_count
    end if
    tick_count = keep_count
    do k = 1, keep_count
       indices(k) = sel(k)
       labels(k) = all_labels(sel(k) + 1)
       xs(k) = plot_left + sel(k) * bw
    end do
    deallocate(cand)
  end subroutine histogram_svg_select_x_ticks

  subroutine append_svg_panel(svg, command_index, metric, item, log_count)
    character(len=:), allocatable, intent(inout) :: svg
    integer, intent(in) :: command_index
    character(len=*), intent(in) :: metric
    type(command_histogram_t), intent(in) :: item
    logical, intent(in), optional :: log_count
    character(len=1), parameter :: nl = achar(10)
    integer :: top, baseline, plot_left, plot_right, plot_width
    integer :: bin_width, i, bar_height, max_count, x, rect_width, rect_y
    integer :: y_counts(3), y_count_n, y_px, y_text_y
    integer :: max_y_label_len, candidate, k
    integer :: x_text, tick_count, tick_x, label_chars, tick_anchor
    integer :: tick_indices(histogram_svg_max_ticks)
    integer :: tick_xs(histogram_svg_max_ticks)
    character(len=histogram_svg_label_len) :: &
         tick_labels(histogram_svg_max_ticks)
    character(len=:), allocatable :: anchor_text
    integer :: box_count
    integer :: box_left2(histogram_svg_max_boxes)
    integer :: box_right2(histogram_svg_max_boxes)
    integer :: box_top5(histogram_svg_max_boxes)
    integer :: box_bottom5(histogram_svg_max_boxes)
    integer :: c_left2, c_right2, c_top5, c_bottom5
    logical :: log_scale, duplicate, collides
    character(len=:), allocatable :: text, unit, y_text

    log_scale = .false.
    if (present(log_count)) log_scale = log_count

    top = svg_top + (command_index - 1) * svg_panel_height
    baseline = top + svg_axis_offset
    plot_right = svg_width - svg_margin
    unit = histogram_svg_unit(metric)

    max_count = 0
    if (item%hist%bin_count > 0) max_count = histogram_max_count(item%hist)
    y_count_n = 0
    do i = 1, 3
       if (i == 1) then
          candidate = 0
       else if (i == 2) then
          candidate = max_count / 2
       else
          candidate = max_count
       end if
       duplicate = .false.
       do k = 1, y_count_n
          if (y_counts(k) == candidate) duplicate = .true.
       end do
       if (.not. duplicate) then
          y_count_n = y_count_n + 1
          y_counts(y_count_n) = candidate
       end if
    end do
    max_y_label_len = 0
    do k = 1, y_count_n
       y_text = int_to_text(y_counts(k))
       max_y_label_len = max(max_y_label_len, len(y_text))
    end do
    plot_left = max(svg_margin, 12 + 6 * max_y_label_len + 6)
    plot_width = plot_right - plot_left
    if (plot_width < 1) plot_width = 1

    svg = svg // '<g>' // nl
    text = 'Command ' // int_to_text(command_index) // ': ' // item%command
    svg = svg // '<text x="' // int_to_text(plot_left) // '" y="' // &
          int_to_text(top + 24) // '" font-size="14" fill="#000000">' // &
          xml_escape(text) // '</text>' // nl
    box_count = 1
    call histogram_svg_text_box(len(text), plot_left, top + 24, 14, 0, &
         box_left2(1), box_right2(1), box_top5(1), box_bottom5(1))
    text = 'Metric: ' // metric
    svg = svg // '<text x="' // int_to_text(plot_left) // '" y="' // &
          int_to_text(top + 44) // '" font-size="12" fill="#333333">' // &
          xml_escape(text) // '</text>' // nl
    box_count = box_count + 1
    call histogram_svg_text_box(len(text), plot_left, top + 44, 12, 0, &
         box_left2(box_count), box_right2(box_count), &
         box_top5(box_count), box_bottom5(box_count))
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline) // '" x2="' // int_to_text(plot_right) // &
          '" y2="' // int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline - svg_plot_height) // '" x2="' // &
          int_to_text(plot_left) // '" y2="' // &
          int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl

    do k = 1, y_count_n
       y_text = int_to_text(y_counts(k))
       bar_height = histogram_svg_bar_height(y_counts(k), max_count, &
                                              log_scale)
       y_px = baseline - bar_height
       y_text_y = y_px + 3
       call histogram_svg_text_box(len(y_text), plot_left - 6, y_text_y, &
            histogram_svg_tick_font, 2, c_left2, c_right2, c_top5, c_bottom5)
       box_count = box_count + 1
       box_left2(box_count) = c_left2
       box_right2(box_count) = c_right2
       box_top5(box_count) = c_top5
       box_bottom5(box_count) = c_bottom5
       svg = svg // '<text x="' // int_to_text(plot_left - 6) // &
             '" y="' // int_to_text(y_text_y) // &
             '" font-size="10" fill="#000000" text-anchor="end">' // &
             xml_escape(y_text) // '</text>' // nl
    end do

    bin_width = 0
    if (item%hist%bin_count > 0) then
       bin_width = plot_width / item%hist%bin_count
       if (bin_width < 1) bin_width = 1
       call histogram_svg_select_x_ticks(item%hist, unit, plot_left, &
            bin_width, tick_indices, tick_labels, tick_xs, tick_count)
       do k = 1, tick_count
          tick_x = tick_xs(k)
          label_chars = len_trim(tick_labels(k))
          tick_anchor = histogram_svg_anchor(label_chars, tick_x, &
               histogram_svg_tick_font)
          if (tick_anchor == 0) then
             anchor_text = 'start'
          else if (tick_anchor == 2) then
             anchor_text = 'end'
          else
             anchor_text = 'middle'
          end if
          call histogram_svg_text_box(label_chars, tick_x, baseline + 16, &
               histogram_svg_tick_font, tick_anchor, c_left2, c_right2, &
               c_top5, c_bottom5)
          box_count = box_count + 1
          box_left2(box_count) = c_left2
          box_right2(box_count) = c_right2
          box_top5(box_count) = c_top5
          box_bottom5(box_count) = c_bottom5
          svg = svg // '<text x="' // int_to_text(tick_x) // '" y="' // &
                int_to_text(baseline + 16) // &
                '" font-size="10" fill="#000000" text-anchor="' // &
                anchor_text // '">' // &
                xml_escape(trim(tick_labels(k))) // '</text>' // nl
       end do
    end if

    if (item%hist%bin_count > 0) then
       do i = 1, item%hist%bin_count
          x = plot_left + (i - 1) * bin_width
          rect_width = bin_width - 2
          if (rect_width < 1) rect_width = 1
          if (rect_width > plot_width) rect_width = plot_width
          bar_height = histogram_svg_bar_height(item%hist%counts(i), &
                                                 max_count, log_scale)
          rect_y = baseline - bar_height
          svg = svg // '<rect x="' // int_to_text(x) // '" y="' // &
                int_to_text(rect_y) // '" width="' // &
                int_to_text(rect_width) // '" height="' // &
                int_to_text(bar_height) // '" fill="#4c72b0"/>' // nl
          if (item%hist%counts(i) > 0) then
             text = int_to_text(item%hist%counts(i))
             x_text = x + rect_width / 2
             y_text_y = rect_y - 3
             call histogram_svg_text_box(len(text), x_text, y_text_y, &
                  histogram_svg_bar_label_font, 1, c_left2, c_right2, &
                  c_top5, c_bottom5)
             collides = c_left2 < 0 .or. c_right2 > 2 * svg_width .or. &
                        c_top5 < 0
             if (.not. collides) then
                do k = 1, box_count
                   if (histogram_svg_boxes_overlap(c_left2, c_right2, &
                        c_top5, c_bottom5, box_left2(k), box_right2(k), &
                        box_top5(k), box_bottom5(k))) then
                      collides = .true.
                      exit
                   end if
                end do
             end if
             if (.not. collides) then
                box_count = box_count + 1
                box_left2(box_count) = c_left2
                box_right2(box_count) = c_right2
                box_top5(box_count) = c_top5
                box_bottom5(box_count) = c_bottom5
                svg = svg // '<text x="' // int_to_text(x_text) // &
                      '" y="' // int_to_text(y_text_y) // &
                      '" font-size="9" fill="#000000" text-anchor="middle">' // &
                      xml_escape(text) // '</text>' // nl
             end if
          end if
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

  function render_svg_progression(metric, commands, title) result(svg)
    character(len=*), intent(in) :: metric
    type(command_progression_t), intent(in) :: commands(:)
    character(len=*), intent(in), optional :: title
    character(len=:), allocatable :: svg, title_text
    character(len=1), parameter :: nl = achar(10)
    integer :: total_height, i

    if (present(title)) then
       title_text = xml_escape(title)
    else
       title_text = 'hyperfart-plot progression: ' // xml_escape(metric)
    end if
    total_height = svg_top + max(1, size(commands)) * &
                   progression_svg_panel_height + 20
    svg = '<?xml version="1.0" encoding="UTF-8"?>' // nl // &
          '<svg xmlns="http://www.w3.org/2000/svg" width="' // &
          int_to_text(svg_width) // '" height="' // &
          int_to_text(total_height) // '" viewBox="0 0 ' // &
          int_to_text(svg_width) // ' ' // int_to_text(total_height) // '">' // nl // &
          '<title>' // title_text // '</title>' // nl // &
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
    integer :: i, x, y, row_count, sample_count
    integer :: y_tick_count, x_tick_count, k, idx, last_idx, stride
    integer :: label_chars, anchor
    integer :: y_ys(histogram_svg_max_ticks)
    integer :: x_positions(histogram_svg_max_ticks)
    logical :: y_keep(histogram_svg_max_ticks)
    logical :: x_keep(histogram_svg_max_ticks)
    character(len=histogram_svg_label_len) :: &
         y_labels(histogram_svg_max_ticks)
    character(len=histogram_svg_label_len) :: &
         x_labels(histogram_svg_max_ticks)
    real(real64) :: span, value_k
    character(len=:), allocatable :: text, points, unit, anchor_text

    top = svg_top + (command_index - 1) * progression_svg_panel_height
    baseline = top + 200
    plot_right = svg_width - svg_margin
    span = item%prog%maximum - item%prog%minimum
    unit = histogram_svg_unit(metric)

    if (span > 0.0_real64) then
       y_tick_count = histogram_svg_max_ticks
       do k = 1, y_tick_count
          value_k = item%prog%minimum + &
                    span * real(k - 1, real64) / 4.0_real64
          y_labels(k) = histogram_svg_tick_label(value_k, unit)
          y_ys(k) = progression_svg_y(value_k, item%prog%minimum, span, &
                                      baseline)
       end do
    else
       y_tick_count = 1
       y_labels(1) = histogram_svg_tick_label(item%prog%minimum, unit)
       y_ys(1) = baseline - svg_plot_height / 2
    end if
    plot_left = svg_tick_gutter(y_tick_count, y_labels)
    plot_width = plot_right - plot_left
    if (plot_width < 1) plot_width = 1
    call svg_select_y_ticks(y_tick_count, y_labels, y_ys, plot_left, &
         y_keep)

    sample_count = item%prog%sample_count
    x_tick_count = 0
    if (sample_count >= 1) then
       if (sample_count == 1) then
          x_tick_count = 1
          x_labels(1) = int_to_text(1)
          x_positions(1) = progression_svg_x(1, 1, plot_left, plot_width)
       else
          stride = max(1, (sample_count - 1 + 3) / 4)
          x_tick_count = 1
          x_labels(1) = int_to_text(1)
          x_positions(1) = progression_svg_x(1, sample_count, plot_left, &
                                             plot_width)
          idx = 1 + stride
          do while (idx < sample_count .and. &
               x_tick_count < histogram_svg_max_ticks - 1)
             x_tick_count = x_tick_count + 1
             x_labels(x_tick_count) = int_to_text(idx)
             x_positions(x_tick_count) = progression_svg_x( &
                  idx, sample_count, plot_left, plot_width)
             idx = idx + stride
          end do
          last_idx = x_tick_count
          if (trim(x_labels(last_idx)) /= int_to_text(sample_count)) then
             x_tick_count = x_tick_count + 1
             x_labels(x_tick_count) = int_to_text(sample_count)
             x_positions(x_tick_count) = progression_svg_x( &
                  sample_count, sample_count, plot_left, plot_width)
          end if
       end if
       call svg_select_x_ticks(x_tick_count, x_labels, x_positions, &
            baseline + 16, x_keep)
    end if

    svg = svg // '<g>' // nl
    svg = svg // '<text x="40" y="' // &
          int_to_text(top + 24) // '" font-size="14" fill="#000000">' // &
          'Command ' // int_to_text(command_index) // ': ' // &
          xml_escape(item%command) // '</text>' // nl
    svg = svg // '<text x="40" y="' // &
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
    svg = svg // '<text x="40" y="' // &
          int_to_text(top + 66) // '" font-size="10" fill="#333333">' // &
          xml_escape(text) // '</text>' // nl
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline) // '" x2="' // int_to_text(plot_right) // &
          '" y2="' // int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline - svg_plot_height) // '" x2="' // &
          int_to_text(plot_left) // '" y2="' // &
          int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl
    do k = 1, y_tick_count
       if (.not. y_keep(k)) cycle
       svg = svg // '<text x="' // int_to_text(plot_left - 6) // &
             '" y="' // int_to_text(y_ys(k) + 3) // &
             '" font-size="10" fill="#000000" text-anchor="end">' // &
             xml_escape(trim(y_labels(k))) // '</text>' // nl
    end do
    do k = 1, x_tick_count
       if (.not. x_keep(k)) cycle
       label_chars = len_trim(x_labels(k))
       anchor = histogram_svg_anchor(label_chars, x_positions(k), &
            histogram_svg_tick_font)
       if (anchor == 0) then
          anchor_text = 'start'
       else if (anchor == 2) then
          anchor_text = 'end'
       else
          anchor_text = 'middle'
       end if
       svg = svg // '<text x="' // int_to_text(x_positions(k)) // &
             '" y="' // int_to_text(baseline + 16) // &
             '" font-size="10" fill="#000000" text-anchor="' // &
             anchor_text // '">' // &
             xml_escape(trim(x_labels(k))) // '</text>' // nl
    end do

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

  pure function whisker_column(value, minimum, maximum) result(column)
    real(real64), intent(in) :: value, minimum, maximum
    integer :: column
    real(real64) :: relative

    if (.not. (maximum > minimum)) then
       column = 0
       return
    end if
    relative = (value - minimum) / (maximum - minimum)
    column = int(floor(relative * real(whisker_plot_width - 1, real64)))
    if (column < 0) column = 0
    if (column > whisker_plot_width - 1) column = whisker_plot_width - 1
  end function whisker_column

  function format_whisker_fliers(whisk) result(text)
    type(whisker_t), intent(in) :: whisk
    character(len=:), allocatable :: text, current, value_text
    character(len=1), parameter :: nl = achar(10)
    integer :: i

    current = '    fliers=' // int_to_text(whisk%flier_count)
    if (whisk%flier_count <= 0) then
       text = current // ' none'
       return
    end if
    text = ''
    do i = 1, whisk%flier_count
       value_text = format_hist_number(whisk%fliers(i))
       if (len(current) + 1 + len(value_text) <= 80) then
          current = current // ' ' // value_text
       else
          if (len(text) > 0) text = text // nl
          text = text // current
          current = '      ' // value_text
       end if
    end do
    if (len(text) > 0) text = text // nl
    text = text // current
  end function format_whisker_fliers

  function render_terminal_whisker(command_index, whisk, label) result(text)
    integer, intent(in) :: command_index
    type(whisker_t), intent(in) :: whisk
    character(len=*), intent(in), optional :: label
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)
    character(len=whisker_plot_width) :: plot
    integer :: i, column, low_col, high_col, q1_col, q3_col, med_col

    if (present(label)) then
       text = '  Whisker for Command ' // int_to_text(command_index) // &
              ': ' // label // ' (samples=' // &
              int_to_text(whisk%sample_count) // '):'
    else
       text = '  Whisker for Command ' // int_to_text(command_index) // &
              ' (samples=' // int_to_text(whisk%sample_count) // '):'
    end if
    text = text // nl // '    min=' // format_hist_number(whisk%minimum) // &
           ' q1=' // format_hist_number(whisk%q1) // &
           ' median=' // format_hist_number(whisk%median)
    text = text // nl // '    q3=' // format_hist_number(whisk%q3) // &
           ' max=' // format_hist_number(whisk%maximum)
    text = text // nl // '    lower_whisker=' // &
           format_hist_number(whisk%whisker_low) // &
           ' upper_whisker=' // format_hist_number(whisk%whisker_high)
    text = text // nl // '    iqr=' // format_hist_number(whisk%iqr)
    text = text // nl // format_whisker_fliers(whisk)

    plot = repeat('.', whisker_plot_width)
    if (whisk%sample_count > 0) then
       low_col = whisker_column(whisk%whisker_low, whisk%minimum, &
                                whisk%maximum)
       high_col = whisker_column(whisk%whisker_high, whisk%minimum, &
                                 whisk%maximum)
       q1_col = whisker_column(whisk%q1, whisk%minimum, whisk%maximum)
       q3_col = whisker_column(whisk%q3, whisk%minimum, whisk%maximum)
       med_col = whisker_column(whisk%median, whisk%minimum, whisk%maximum)
       do column = min(low_col, high_col), max(low_col, high_col)
          plot(column + 1:column + 1) = '-'
       end do
       do column = min(q1_col, q3_col), max(q1_col, q3_col)
          plot(column + 1:column + 1) = '='
       end do
       plot(low_col + 1:low_col + 1) = '<'
       plot(high_col + 1:high_col + 1) = '>'
       do i = 1, whisk%flier_count
          column = whisker_column(whisk%fliers(i), whisk%minimum, &
                                  whisk%maximum)
          plot(column + 1:column + 1) = 'x'
       end do
       plot(med_col + 1:med_col + 1) = '|'
    end if
    text = text // nl // '    plot [' // plot // ']'
  end function render_terminal_whisker

  function render_svg_whisker(metric, commands, title) result(svg)
    character(len=*), intent(in) :: metric
    type(command_whisker_t), intent(in) :: commands(:)
    character(len=*), intent(in), optional :: title
    character(len=:), allocatable :: svg, title_text
    character(len=1), parameter :: nl = achar(10)
    integer :: total_height, i
    logical :: has_values
    real(real64) :: global_min, global_max, span

    has_values = .false.
    global_min = 0.0_real64
    global_max = 0.0_real64
    do i = 1, size(commands)
       if (commands(i)%whisk%sample_count > 0) then
          if (.not. has_values) then
             global_min = commands(i)%whisk%minimum
             global_max = commands(i)%whisk%maximum
             has_values = .true.
          else
             if (commands(i)%whisk%minimum < global_min) then
                global_min = commands(i)%whisk%minimum
             end if
             if (commands(i)%whisk%maximum > global_max) then
                global_max = commands(i)%whisk%maximum
             end if
          end if
       end if
    end do
    span = global_max - global_min
    if (present(title)) then
       title_text = xml_escape(title)
    else
       title_text = 'hyperfart-plot whisker: ' // xml_escape(metric)
    end if

    total_height = svg_top + max(1, size(commands)) * &
                   whisker_svg_panel_height + 20
    svg = '<?xml version="1.0" encoding="UTF-8"?>' // nl // &
          '<svg xmlns="http://www.w3.org/2000/svg" width="' // &
          int_to_text(svg_width) // '" height="' // &
          int_to_text(total_height) // '" viewBox="0 0 ' // &
          int_to_text(svg_width) // ' ' // int_to_text(total_height) // '">' // nl // &
          '<title>' // title_text // '</title>' // nl // &
          '<rect x="0" y="0" width="' // int_to_text(svg_width) // &
          '" height="' // int_to_text(total_height) // &
          '" fill="#ffffff"/>' // nl
    do i = 1, size(commands)
       call append_svg_whisker_panel(svg, i, metric, commands(i), &
                                     global_min, global_max, span, has_values)
    end do
    svg = svg // '</svg>' // nl
  end function render_svg_whisker

  subroutine append_svg_whisker_panel(svg, command_index, metric, item, &
                                      global_min, global_max, span, has_values)
    character(len=:), allocatable, intent(inout) :: svg
    integer, intent(in) :: command_index
    character(len=*), intent(in) :: metric
    type(command_whisker_t), intent(in) :: item
    real(real64), intent(in) :: global_min, global_max, span
    logical, intent(in) :: has_values
    character(len=1), parameter :: nl = achar(10)
    integer, parameter :: center_x = 400
    integer, parameter :: box_left = center_x - whisker_svg_box_width / 2
    integer, parameter :: box_right = center_x + whisker_svg_box_width / 2
    integer, parameter :: cap_left = center_x - whisker_svg_cap_half_width
    integer, parameter :: cap_right = center_x + whisker_svg_cap_half_width
    integer, parameter :: flier_cx = 448
    integer :: top, baseline, plot_left, plot_right
    integer :: i, y_q1, y_q3, y_med, y_low, y_high, y_flier, flier_offset
    integer :: box_y, box_height
    integer :: tick_count, k, order_index, label_chars, max_label_len
    integer :: tick_ys(5), tick_order(5), kept_index(5)
    integer :: kept_l2(5), kept_r2(5), kept_t5(5), kept_b5(5)
    integer :: kept_count, c_l2, c_r2, c_t5, c_b5
    integer :: tick_label_x, j
    logical :: keep(5), duplicate, collides, use_ms
    logical :: lower_visible, upper_visible
    character(len=histogram_svg_label_len) :: tick_labels(5)
    character(len=:), allocatable :: text, unit, annotation
    real(real64) :: value_k, max_abs

    top = svg_top + (command_index - 1) * whisker_svg_panel_height
    baseline = top + 200
    plot_right = svg_width - svg_margin
    unit = histogram_svg_unit(metric)
    max_abs = max(abs(global_min), abs(global_max))
    use_ms = unit == 's' .and. max_abs < 1.0_real64

    tick_count = 0
    if (has_values) then
       if (span > 0.0_real64) then
          tick_count = 5
          do k = 1, 5
             value_k = global_min + span * real(k - 1, real64) / 4.0_real64
             tick_labels(k) = whisker_svg_tick_label(value_k, unit, use_ms)
             tick_ys(k) = whisker_svg_y(value_k, global_min, span, baseline)
          end do
       else
          tick_count = 1
          tick_labels(1) = whisker_svg_tick_label(global_min, unit, use_ms)
          tick_ys(1) = baseline - svg_plot_height / 2
       end if
    end if
    max_label_len = 0
    do k = 1, tick_count
       max_label_len = max(max_label_len, len_trim(tick_labels(k)))
    end do
    plot_left = min(300, max(svg_margin, 12 + 6 * max_label_len + 6))

    keep = .false.
    kept_count = 0
    tick_order(1) = 1
    if (tick_count == 5) tick_order(1:5) = (/1, 5, 2, 3, 4/)
    do order_index = 1, tick_count
       k = tick_order(order_index)
       label_chars = len_trim(tick_labels(k))
       tick_label_x = plot_left - 6
       call histogram_svg_text_box(label_chars, tick_label_x, &
            tick_ys(k) + 3, histogram_svg_tick_font, 2, &
            c_l2, c_r2, c_t5, c_b5)
       if (c_l2 < 0 .or. c_r2 > 2 * svg_width .or. c_t5 < 0) cycle
       duplicate = .false.
       do j = 1, kept_count
          if (tick_labels(k) == tick_labels(kept_index(j))) then
             duplicate = .true.
          end if
       end do
       collides = .false.
       if (.not. duplicate) then
          do j = 1, kept_count
             if (histogram_svg_boxes_overlap(c_l2, c_r2, c_t5, c_b5, &
                  kept_l2(j), kept_r2(j), kept_t5(j), kept_b5(j))) then
                collides = .true.
             end if
          end do
       end if
       if (duplicate .or. collides) cycle
       keep(k) = .true.
       kept_count = kept_count + 1
       kept_index(kept_count) = k
       kept_l2(kept_count) = c_l2
       kept_r2(kept_count) = c_r2
       kept_t5(kept_count) = c_t5
       kept_b5(kept_count) = c_b5
    end do

    svg = svg // '<g>' // nl
    svg = svg // '<text x="40" y="' // &
          int_to_text(top + 24) // '" font-size="14" fill="#000000">' // &
          'Command ' // int_to_text(command_index) // ': ' // &
          xml_escape(item%command) // '</text>' // nl
    svg = svg // '<text x="40" y="' // &
          int_to_text(top + 44) // '" font-size="12" fill="#333333">' // &
          'Metric: ' // xml_escape(metric) // '</text>' // nl
    text = 'samples=' // int_to_text(item%whisk%sample_count) // &
           ' fliers=' // int_to_text(item%whisk%flier_count) // &
           ' shared scale'
    svg = svg // '<text x="40" y="' // &
          int_to_text(top + 66) // '" font-size="10" fill="#333333">' // &
          text // '</text>' // nl
    annotation = ''
    lower_visible = .false.
    upper_visible = .false.
    box_y = 0
    box_height = 0
    if (item%whisk%sample_count > 0) then
       y_q1 = whisker_svg_y(item%whisk%q1, global_min, span, baseline)
       y_q3 = whisker_svg_y(item%whisk%q3, global_min, span, baseline)
       y_low = whisker_svg_y(item%whisk%whisker_low, global_min, span, &
                             baseline)
       y_high = whisker_svg_y(item%whisk%whisker_high, global_min, span, &
                              baseline)
       box_y = min(y_q1, y_q3)
       box_height = abs(y_q1 - y_q3)
       if (box_height < whisker_svg_min_box_height) then
          box_height = whisker_svg_min_box_height
          box_y = (y_q1 + y_q3) / 2 - whisker_svg_min_box_height / 2
       end if
       if (box_y < baseline - svg_plot_height) then
          box_y = baseline - svg_plot_height
       end if
       if (box_y > baseline - box_height) then
          box_y = baseline - box_height
       end if
       lower_visible = y_low >= box_y + box_height + &
                       whisker_svg_min_whisker_reach
       upper_visible = y_high <= box_y - whisker_svg_min_whisker_reach
       if (.not. lower_visible .and. .not. upper_visible) then
          annotation = 'Whiskers equal quartiles; stems omitted'
       else if (.not. lower_visible) then
          annotation = 'Lower whisker equals quartile; stem omitted'
       else if (.not. upper_visible) then
          annotation = 'Upper whisker equals quartile; stem omitted'
       end if
    end if
    if (len(annotation) > 0) then
       svg = svg // '<text x="40" y="' // int_to_text(top + 84) // &
             '" font-size="10" fill="#333333">' // annotation // &
             '</text>' // nl
    end if
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline) // '" x2="' // int_to_text(plot_right) // &
          '" y2="' // int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline - svg_plot_height) // '" x2="' // &
          int_to_text(plot_left) // '" y2="' // &
          int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl
    do k = 1, tick_count
       if (.not. keep(k)) cycle
       svg = svg // '<text x="' // int_to_text(plot_left - 6) // &
             '" y="' // int_to_text(tick_ys(k) + 3) // &
             '" font-size="10" fill="#000000" text-anchor="end">' // &
             xml_escape(trim(tick_labels(k))) // '</text>' // nl
    end do

    if (item%whisk%sample_count > 0) then
       y_med = whisker_svg_y(item%whisk%median, global_min, span, baseline)
       svg = svg // '<rect x="' // int_to_text(box_left) // '" y="' // &
             int_to_text(box_y) // '" width="' // &
             int_to_text(whisker_svg_box_width) // &
             '" height="' // int_to_text(box_height) // &
             '" fill="#4c72b0" stroke="#333333" stroke-width="1"/>' // nl
       if (lower_visible) then
          svg = svg // '<line x1="' // int_to_text(center_x) // '" y1="' // &
                int_to_text(box_y + box_height) // '" x2="' // &
                int_to_text(center_x) // '" y2="' // &
                int_to_text(y_low) // &
                '" stroke="#666666" stroke-width="1"/>' // nl
       end if
       if (upper_visible) then
          svg = svg // '<line x1="' // int_to_text(center_x) // '" y1="' // &
                int_to_text(box_y) // '" x2="' // &
                int_to_text(center_x) // '" y2="' // &
                int_to_text(y_high) // &
                '" stroke="#666666" stroke-width="1"/>' // nl
       end if
       if (lower_visible) then
          svg = svg // '<line x1="' // int_to_text(cap_left) // '" y1="' // &
                int_to_text(y_low) // '" x2="' // int_to_text(cap_right) // &
                '" y2="' // int_to_text(y_low) // &
                '" stroke="#333333" stroke-width="2"/>' // nl
       end if
       if (upper_visible) then
          svg = svg // '<line x1="' // int_to_text(cap_left) // '" y1="' // &
                int_to_text(y_high) // '" x2="' // &
                int_to_text(cap_right) // '" y2="' // &
                int_to_text(y_high) // &
                '" stroke="#333333" stroke-width="2"/>' // nl
       end if
       svg = svg // '<line x1="' // int_to_text(box_left) // '" y1="' // &
             int_to_text(y_med) // '" x2="' // int_to_text(box_right) // &
             '" y2="' // int_to_text(y_med) // &
             '" stroke="#000000" stroke-width="2"/>' // nl
       do i = 1, item%whisk%flier_count
          y_flier = whisker_svg_y(item%whisk%fliers(i), global_min, span, &
                                  baseline)
          j = mod(i - 1, 3)
          if (j == 1) then
             flier_offset = 10
          else if (j == 2) then
             flier_offset = -10
          else
             flier_offset = 0
          end if
          svg = svg // '<circle cx="' // &
                int_to_text(flier_cx + flier_offset) // &
                '" cy="' // int_to_text(y_flier) // &
                '" r="3" fill="#dd8452"/>' // nl
       end do
    end if
    svg = svg // '</g>' // nl
  end subroutine append_svg_whisker_panel

  pure integer function whisker_svg_y(value, minimum, span, baseline) result(y)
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
  end function whisker_svg_y

  function render_terminal_comparison(data) result(text)
    type(comparison_data_t), intent(in) :: data
    character(len=:), allocatable :: text, bar, mean_text
    character(len=1), parameter :: nl = achar(10)
    integer :: c, f, width

    text = 'Comparison (metric: ' // data%metric // '):'
    do c = 1, data%command_count
       text = text // nl // '  Command ' // int_to_text(c) // ': ' // &
              data%commands(c)%text
       do f = 1, data%file_count
          width = comparison_bar_width(data%means(c, f), &
                                       data%global_max_mean)
          bar = repeat('#', width) // &
                repeat('.', comparison_bar_columns - width)
          mean_text = format_comparison_number(data%means(c, f))
          text = text // nl // '    ' // data%paths(f)%text // '  ' // &
                 mean_text // ' |' // bar
       end do
    end do
  end function render_terminal_comparison

  function render_svg_comparison(data, title) result(svg)
    type(comparison_data_t), intent(in) :: data
    character(len=*), intent(in), optional :: title
    character(len=:), allocatable :: svg, title_text
    character(len=1), parameter :: nl = achar(10)
    integer :: panel_height, total_height, i
    real(real64) :: low, high, span

    low = min(0.0_real64, data%global_min_mean)
    high = max(0.0_real64, data%global_max_mean)
    span = high - low
    panel_height = comparison_header_height + &
                   data%file_count * comparison_file_line_height + &
                   comparison_plot_height + comparison_panel_footer
    total_height = svg_top + max(1, data%command_count) * panel_height + 20
    if (present(title)) then
       title_text = xml_escape(title)
    else
       title_text = 'hyperfart-plot comparison: ' // xml_escape(data%metric)
    end if
    svg = '<?xml version="1.0" encoding="UTF-8"?>' // nl // &
          '<svg xmlns="http://www.w3.org/2000/svg" width="' // &
          int_to_text(svg_width) // '" height="' // &
          int_to_text(total_height) // '" viewBox="0 0 ' // &
          int_to_text(svg_width) // ' ' // int_to_text(total_height) // &
          '">' // nl // &
          '<title>' // title_text // '</title>' // nl // &
          '<rect x="0" y="0" width="' // int_to_text(svg_width) // &
          '" height="' // int_to_text(total_height) // &
          '" fill="#ffffff"/>' // nl
    do i = 1, data%command_count
       call append_svg_comparison_panel(svg, i, data, low, span, &
                                        panel_height)
    end do
    svg = svg // '</svg>' // nl
  end function render_svg_comparison

  subroutine append_svg_comparison_panel(svg, command_index, data, low, &
                                         span, panel_height)
    character(len=:), allocatable, intent(inout) :: svg
    integer, intent(in) :: command_index, panel_height
    type(comparison_data_t), intent(in) :: data
    real(real64), intent(in) :: low, span
    character(len=1), parameter :: nl = achar(10)
    character(len=:), allocatable :: text, label, unit
    integer :: top, baseline, plot_left, plot_right, plot_width
    integer :: slot_width, bar_width, f, x, y0, ym, rect_y, rect_height
    integer :: y_tick_count, k, label_chars, bar_label_y
    integer :: y_ys(histogram_svg_max_ticks)
    logical :: y_keep(histogram_svg_max_ticks)
    character(len=histogram_svg_label_len) :: &
         y_labels(histogram_svg_max_ticks)
    integer :: box_count
    integer :: box_left2(histogram_svg_max_boxes)
    integer :: box_right2(histogram_svg_max_boxes)
    integer :: box_top5(histogram_svg_max_boxes)
    integer :: box_bottom5(histogram_svg_max_boxes)
    integer :: c_l2, c_r2, c_t5, c_b5
    logical :: collides
    real(real64) :: value_k

    top = svg_top + (command_index - 1) * panel_height
    baseline = top + comparison_header_height + &
               data%file_count * comparison_file_line_height + &
               comparison_plot_height
    plot_right = svg_width - svg_margin
    unit = histogram_svg_unit(data%metric)

    if (span > 0.0_real64) then
       y_tick_count = histogram_svg_max_ticks
       do k = 1, y_tick_count
          value_k = low + span * real(k - 1, real64) / 4.0_real64
          y_labels(k) = histogram_svg_tick_label(value_k, unit)
          y_ys(k) = comparison_svg_y(value_k, low, span, baseline)
       end do
    else
       y_tick_count = 1
       y_labels(1) = histogram_svg_tick_label(0.0_real64, unit)
       y_ys(1) = baseline
    end if
    plot_left = svg_tick_gutter(y_tick_count, y_labels)
    plot_width = plot_right - plot_left
    if (plot_width < 1) plot_width = 1
    call svg_select_y_ticks(y_tick_count, y_labels, y_ys, plot_left, &
         y_keep)

    svg = svg // '<g>' // nl
    svg = svg // '<text x="40" y="' // &
          int_to_text(top + 24) // '" font-size="14" fill="#000000">' // &
          'Command ' // int_to_text(command_index) // ': ' // &
          xml_escape(data%commands(command_index)%text) // '</text>' // nl
    svg = svg // '<text x="40" y="' // &
          int_to_text(top + 44) // '" font-size="12" fill="#000000">' // &
          'Metric: ' // xml_escape(data%metric) // '</text>' // nl
    svg = svg // '<text x="40" y="' // &
          int_to_text(top + 60) // '" font-size="10" fill="#000000">' // &
          'files=' // int_to_text(data%file_count) // &
          ' metric=' // xml_escape(data%metric) // '</text>' // nl
    do f = 1, data%file_count
       if (allocated(data%svg_paths)) then
          if (size(data%svg_paths) >= f) then
             if (allocated(data%svg_paths(f)%text)) then
                label = data%svg_paths(f)%text
             else
                label = data%paths(f)%text
             end if
          else
             label = data%paths(f)%text
          end if
       else
          label = data%paths(f)%text
       end if
       svg = svg // '<text x="40" y="' // &
             int_to_text(top + comparison_header_height + &
                         (f - 1) * comparison_file_line_height) // &
             '" font-size="10" fill="#000000">' // &
             int_to_text(f) // ': ' // xml_escape(label) // &
             '</text>' // nl
    end do
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline) // '" x2="' // int_to_text(plot_right) // &
          '" y2="' // int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline - comparison_plot_height) // &
          '" x2="' // int_to_text(plot_left) // '" y2="' // &
          int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl

    box_count = 0
    do k = 1, y_tick_count
       if (.not. y_keep(k)) cycle
       svg = svg // '<text x="' // int_to_text(plot_left - 6) // &
             '" y="' // int_to_text(y_ys(k) + 3) // &
             '" font-size="10" fill="#000000" text-anchor="end">' // &
             xml_escape(trim(y_labels(k))) // '</text>' // nl
       label_chars = len_trim(y_labels(k))
       call histogram_svg_text_box(label_chars, plot_left - 6, &
            y_ys(k) + 3, histogram_svg_tick_font, 2, &
            c_l2, c_r2, c_t5, c_b5)
       box_count = box_count + 1
       box_left2(box_count) = c_l2
       box_right2(box_count) = c_r2
       box_top5(box_count) = c_t5
       box_bottom5(box_count) = c_b5
    end do

    slot_width = plot_width / max(1, data%file_count)
    if (slot_width < 1) slot_width = 1
    bar_width = (slot_width * 3) / 4
    if (bar_width < 1) bar_width = 1
    y0 = comparison_svg_y(0.0_real64, low, span, baseline)
    bar_label_y = baseline + 14
    do f = 1, data%file_count
       x = plot_left + (f - 1) * slot_width + &
           (slot_width - bar_width) / 2
       if (x + bar_width > plot_right) x = plot_right - bar_width
       if (x < plot_left) x = plot_left
       ym = comparison_svg_y(data%means(command_index, f), low, span, &
                             baseline)
       rect_y = min(y0, ym)
       rect_height = abs(ym - y0)
       svg = svg // '<rect x="' // int_to_text(x) // '" y="' // &
             int_to_text(rect_y) // '" width="' // &
             int_to_text(bar_width) // '" height="' // &
             int_to_text(rect_height) // '" fill="#4c72b0"/>' // nl
       text = int_to_text(f) // ': ' // &
              histogram_svg_tick_label(data%means(command_index, f), unit)
       label_chars = len(text)
       call histogram_svg_text_box(label_chars, x + bar_width / 2, &
            bar_label_y, histogram_svg_bar_label_font, 1, &
            c_l2, c_r2, c_t5, c_b5)
       collides = c_l2 < 0 .or. c_r2 > 2 * svg_width .or. c_t5 < 0
       if (.not. collides) then
          do k = 1, box_count
             if (histogram_svg_boxes_overlap(c_l2, c_r2, c_t5, c_b5, &
                  box_left2(k), box_right2(k), box_top5(k), &
                  box_bottom5(k))) then
                collides = .true.
                exit
             end if
          end do
       end if
       if (collides) cycle
       box_count = box_count + 1
       box_left2(box_count) = c_l2
       box_right2(box_count) = c_r2
       box_top5(box_count) = c_t5
       box_bottom5(box_count) = c_b5
       svg = svg // '<text x="' // int_to_text(x + bar_width / 2) // &
             '" y="' // int_to_text(bar_label_y) // &
             '" font-size="9" fill="#000000" text-anchor="middle">' // &
             xml_escape(text) // '</text>' // nl
    end do
    svg = svg // '</g>' // nl
  end subroutine append_svg_comparison_panel

  function render_terminal_parametrized(data, log_y) result(text)
    type(parametrized_data_t), intent(in) :: data
    logical, intent(in), optional :: log_y
    character(len=:), allocatable :: text, plot
    character(len=1), parameter :: nl = achar(10)
    integer :: f, p, count, column, low_col, high_col, mean_col
    real(real64) :: low_value, high_value
    logical :: use_log_y

    use_log_y = .false.
    if (present(log_y)) use_log_y = log_y

    text = 'Parametrized (parameter: ' // data%parameter_name // &
           ', metric: ' // data%metric // '):'
    do f = 1, data%file_count
       text = text // nl // '  File: ' // data%files(f)%path
       count = 0
       if (allocated(data%files(f)%points)) then
          count = size(data%files(f)%points)
       end if
       do p = 1, count
          text = text // nl // '    Command ' // int_to_text(p) // ': ' // &
                 data%files(f)%points(p)%command
          text = text // nl // '      parameter=' // &
                 format_hist_number(data%files(f)%points(p)%parameter) // &
                 ' mean=' // &
                 format_hist_number(data%files(f)%points(p)%mean) // &
                 ' stddev=' // &
                 format_hist_number(data%files(f)%points(p)%stddev)
          plot = repeat('.', parametrized_plot_width)
          low_value = data%files(f)%points(p)%mean - &
                      data%files(f)%points(p)%stddev
          high_value = data%files(f)%points(p)%mean + &
                       data%files(f)%points(p)%stddev
          low_col = parametrized_terminal_column(low_value, data%y_min, &
                                                 data%y_max, log_y=use_log_y)
          high_col = parametrized_terminal_column(high_value, data%y_min, &
                                                  data%y_max, log_y=use_log_y)
          mean_col = parametrized_terminal_column( &
               data%files(f)%points(p)%mean, data%y_min, data%y_max, &
               log_y=use_log_y)
          do column = min(low_col, high_col), max(low_col, high_col)
             plot(column + 1:column + 1) = '-'
          end do
          plot(mean_col + 1:mean_col + 1) = '*'
          text = text // nl // '      plot [' // plot // ']'
       end do
    end do
  end function render_terminal_parametrized

  function render_svg_parametrized(data, log_x, log_y) result(svg)
    type(parametrized_data_t), intent(in) :: data
    logical, intent(in), optional :: log_x, log_y
    character(len=:), allocatable :: svg
    character(len=1), parameter :: nl = achar(10)
    logical :: log_scale, log_metric_scale
    integer :: total_height, f

    log_scale = .false.
    if (present(log_x)) log_scale = log_x
    log_metric_scale = .false.
    if (present(log_y)) log_metric_scale = log_y

    total_height = svg_top + max(1, data%file_count) * &
                   parametrized_svg_panel_height + 20
    svg = '<?xml version="1.0" encoding="UTF-8"?>' // nl // &
          '<svg xmlns="http://www.w3.org/2000/svg" width="' // &
          int_to_text(svg_width) // '" height="' // &
          int_to_text(total_height) // '" viewBox="0 0 ' // &
          int_to_text(svg_width) // ' ' // int_to_text(total_height) // &
          '">' // nl // &
          '<title>hyperfart-plot parametrized: ' // &
          xml_escape(data%parameter_name) // ' vs ' // &
          xml_escape(data%metric) // '</title>' // nl // &
          '<rect x="0" y="0" width="' // int_to_text(svg_width) // &
          '" height="' // int_to_text(total_height) // &
          '" fill="#ffffff"/>' // nl
    do f = 1, data%file_count
       call append_svg_parametrized_panel(svg, f, data, log_scale, &
                                          log_metric_scale)
    end do
    svg = svg // '</svg>' // nl
  end function render_svg_parametrized

  subroutine append_svg_parametrized_panel(svg, file_index, data, log_x, &
                                           log_y)
    character(len=:), allocatable, intent(inout) :: svg
    integer, intent(in) :: file_index
    type(parametrized_data_t), intent(in) :: data
    logical, intent(in), optional :: log_x, log_y
    character(len=1), parameter :: nl = achar(10)
    character(len=:), allocatable :: text, label, anchor_text, unit
    integer :: top, baseline, plot_left, plot_right, plot_width
    integer :: count, p, x, y_low, y_high, y_mean, cap_left, cap_right
    integer :: y_tick_count, x_tick_count, k, label_chars, anchor
    integer :: y_ys(histogram_svg_max_ticks)
    integer :: x_positions(histogram_svg_max_ticks)
    logical :: y_keep(histogram_svg_max_ticks)
    logical :: x_keep(histogram_svg_max_ticks)
    character(len=histogram_svg_label_len) :: &
         y_labels(histogram_svg_max_ticks)
    character(len=histogram_svg_label_len) :: &
         x_labels(histogram_svg_max_ticks)
    real(real64) :: point_value, mean_value, stddev_value
    real(real64) :: value_k, fraction, log_min, log_max
    logical :: use_log, use_log_y, log_x_ok, log_y_ok

    use_log = .false.
    if (present(log_x)) use_log = log_x
    use_log_y = .false.
    if (present(log_y)) use_log_y = log_y
    top = svg_top + (file_index - 1) * parametrized_svg_panel_height
    baseline = top + 200
    plot_right = svg_width - svg_margin
    count = 0
    if (allocated(data%files(file_index)%points)) then
       count = size(data%files(file_index)%points)
    end if
    unit = histogram_svg_unit(data%metric)

    if (data%y_max > data%y_min) then
       log_y_ok = use_log_y .and. ieee_is_finite(data%y_min) .and. &
            ieee_is_finite(data%y_max) .and. data%y_min > 0.0_real64 .and. &
            data%y_max > 0.0_real64
       y_tick_count = histogram_svg_max_ticks
       if (log_y_ok) then
          log_min = log(data%y_min)
          log_max = log(data%y_max)
          do k = 1, y_tick_count
             fraction = real(k - 1, real64) / 4.0_real64
             value_k = exp(log_min + (log_max - log_min) * fraction)
             y_labels(k) = histogram_svg_tick_label(value_k, unit)
             y_ys(k) = parametrized_svg_y(value_k, data%y_min, &
                  data%y_max, baseline, log_y=use_log_y)
          end do
       else
          do k = 1, y_tick_count
             fraction = real(k - 1, real64) / 4.0_real64
             value_k = data%y_min + &
                  (data%y_max - data%y_min) * fraction
             y_labels(k) = histogram_svg_tick_label(value_k, unit)
             y_ys(k) = parametrized_svg_y(value_k, data%y_min, &
                  data%y_max, baseline, log_y=use_log_y)
          end do
       end if
    else
       y_tick_count = 1
       y_labels(1) = histogram_svg_tick_label(data%y_min, unit)
       y_ys(1) = baseline - 50
    end if
    plot_left = svg_tick_gutter(y_tick_count, y_labels)
    plot_width = plot_right - plot_left
    if (plot_width < 1) plot_width = 1
    call svg_select_y_ticks(y_tick_count, y_labels, y_ys, plot_left, &
         y_keep)

    if (data%x_max > data%x_min) then
       log_x_ok = use_log .and. ieee_is_finite(data%x_min) .and. &
            ieee_is_finite(data%x_max) .and. data%x_min > 0.0_real64 .and. &
            data%x_max > 0.0_real64
       x_tick_count = histogram_svg_max_ticks
       if (log_x_ok) then
          log_min = log(data%x_min)
          log_max = log(data%x_max)
          do k = 1, x_tick_count
             fraction = real(k - 1, real64) / 4.0_real64
             value_k = exp(log_min + (log_max - log_min) * fraction)
             x_labels(k) = format_hist_svg_number(value_k)
             x_positions(k) = parametrized_svg_x(value_k, data%x_min, &
                  data%x_max, plot_left, plot_width, log_x=use_log)
          end do
       else
          do k = 1, x_tick_count
             fraction = real(k - 1, real64) / 4.0_real64
             value_k = data%x_min + &
                  (data%x_max - data%x_min) * fraction
             x_labels(k) = format_hist_svg_number(value_k)
             x_positions(k) = parametrized_svg_x(value_k, data%x_min, &
                  data%x_max, plot_left, plot_width, log_x=use_log)
          end do
       end if
    else
       x_tick_count = 1
       x_labels(1) = format_hist_svg_number(data%x_min)
       x_positions(1) = parametrized_svg_x(data%x_min, data%x_min, &
            data%x_max, plot_left, plot_width, log_x=use_log)
    end if
    call svg_select_x_ticks(x_tick_count, x_labels, x_positions, &
         baseline + 16, x_keep)

    svg = svg // '<g>' // nl
    if (allocated(data%files(file_index)%svg_label)) then
       label = data%files(file_index)%svg_label
    else
       label = data%files(file_index)%path
    end if
    svg = svg // '<text x="40" y="' // &
          int_to_text(top + 24) // '" font-size="14" fill="#000000">' // &
          'File: ' // xml_escape(label) // '</text>' // nl
    svg = svg // '<text x="40" y="' // &
          int_to_text(top + 44) // '" font-size="12" fill="#000000">' // &
          'Parameter: ' // xml_escape(data%parameter_name) // &
          ' Metric: ' // xml_escape(data%metric) // '</text>' // nl
    text = 'points=' // int_to_text(count)
    svg = svg // '<text x="40" y="' // &
          int_to_text(top + 66) // '" font-size="10" fill="#333333">' // &
          xml_escape(text) // '</text>' // nl
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline) // '" x2="' // int_to_text(plot_right) // &
          '" y2="' // int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl
    svg = svg // '<line x1="' // int_to_text(plot_left) // '" y1="' // &
          int_to_text(baseline - svg_plot_height) // '" x2="' // &
          int_to_text(plot_left) // '" y2="' // &
          int_to_text(baseline) // &
          '" stroke="#333333" stroke-width="1"/>' // nl
    do k = 1, y_tick_count
       if (.not. y_keep(k)) cycle
       svg = svg // '<text x="' // int_to_text(plot_left - 6) // &
             '" y="' // int_to_text(y_ys(k) + 3) // &
             '" font-size="10" fill="#000000" text-anchor="end">' // &
             xml_escape(trim(y_labels(k))) // '</text>' // nl
    end do
    do k = 1, x_tick_count
       if (.not. x_keep(k)) cycle
       label_chars = len_trim(x_labels(k))
       anchor = histogram_svg_anchor(label_chars, x_positions(k), &
            histogram_svg_tick_font)
       if (anchor == 0) then
          anchor_text = 'start'
       else if (anchor == 2) then
          anchor_text = 'end'
       else
          anchor_text = 'middle'
       end if
       svg = svg // '<text x="' // int_to_text(x_positions(k)) // &
             '" y="' // int_to_text(baseline + 16) // &
             '" font-size="10" fill="#000000" text-anchor="' // &
             anchor_text // '">' // &
             xml_escape(trim(x_labels(k))) // '</text>' // nl
    end do

    do p = 1, count
       point_value = data%files(file_index)%points(p)%parameter
       mean_value = data%files(file_index)%points(p)%mean
       stddev_value = data%files(file_index)%points(p)%stddev
       x = parametrized_svg_x(point_value, data%x_min, data%x_max, &
                              plot_left, plot_width, log_x=use_log)
       y_low = parametrized_svg_y(mean_value - stddev_value, data%y_min, &
                                  data%y_max, baseline, log_y=use_log_y)
       y_high = parametrized_svg_y(mean_value + stddev_value, data%y_min, &
                                   data%y_max, baseline, log_y=use_log_y)
       y_mean = parametrized_svg_y(mean_value, data%y_min, data%y_max, &
                                   baseline, log_y=use_log_y)
       cap_left = x - parametrized_cap_half_width
       if (cap_left < plot_left) cap_left = plot_left
       cap_right = x + parametrized_cap_half_width
       if (cap_right > plot_right) cap_right = plot_right
       svg = svg // '<line x1="' // int_to_text(x) // '" y1="' // &
             int_to_text(y_low) // '" x2="' // int_to_text(x) // &
             '" y2="' // int_to_text(y_high) // &
             '" stroke="#333333" stroke-width="1"/>' // nl
       svg = svg // '<line x1="' // int_to_text(cap_left) // '" y1="' // &
             int_to_text(y_low) // '" x2="' // int_to_text(cap_right) // &
             '" y2="' // int_to_text(y_low) // &
             '" stroke="#333333" stroke-width="1"/>' // nl
       svg = svg // '<line x1="' // int_to_text(cap_left) // '" y1="' // &
             int_to_text(y_high) // '" x2="' // int_to_text(cap_right) // &
             '" y2="' // int_to_text(y_high) // &
             '" stroke="#333333" stroke-width="1"/>' // nl
       svg = svg // '<circle cx="' // int_to_text(x) // '" cy="' // &
             int_to_text(y_mean) // '" r="3" fill="#4c72b0"/>' // nl
    end do
    svg = svg // '</g>' // nl
  end subroutine append_svg_parametrized_panel

  pure function format_comparison_number(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(ES24.16E3)') value
    text = trim(adjustl(buffer))
  end function format_comparison_number

  pure function render_html_document(title, svg) result(html)
    character(len=*), intent(in) :: title, svg
    character(len=:), allocatable :: html, inline_svg
    character(len=1), parameter :: nl = achar(10)
    character(len=*), parameter :: xml_declaration = &
         '<?xml version="1.0" encoding="UTF-8"?>' // achar(10)

    if (len(svg) >= len(xml_declaration)) then
       if (svg(1:len(xml_declaration)) == xml_declaration) then
          inline_svg = svg(len(xml_declaration) + 1:)
       else
          inline_svg = svg
       end if
    else
       inline_svg = svg
    end if
    html = '<!DOCTYPE html>' // nl // &
           '<html lang="en">' // nl // &
           '<head>' // nl // &
           '<meta charset="utf-8">' // nl // &
           '<title>' // xml_escape(title) // '</title>' // nl // &
           '</head>' // nl // &
           '<body>' // nl // &
           inline_svg // &
           '</body>' // nl // &
           '</html>' // nl
  end function render_html_document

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

  pure function json_escape(text) result(out)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: out
    character(len=6) :: escaped
    character(len=1) :: ch
    character(len=16), parameter :: hex = '0123456789abcdef'
    integer :: i, pos, n, code, esc_len, high, low

    n = len(text)
    allocate(character(len=max(1, n * 6)) :: out)
    pos = 0
    do i = 1, n
       ch = text(i:i)
       code = ichar(ch)
       select case (code)
       case (34)
          escaped = '\"'
          esc_len = 2
       case (92)
          escaped = '\\'
          esc_len = 2
       case (8)
          escaped = '\b'
          esc_len = 2
       case (12)
          escaped = '\f'
          esc_len = 2
       case (10)
          escaped = '\n'
          esc_len = 2
       case (13)
          escaped = '\r'
          esc_len = 2
       case (9)
          escaped = '\t'
          esc_len = 2
       case (0:7, 11, 14:31)
          high = code / 16
          low = mod(code, 16)
          escaped = '\u00' // hex(high + 1:high + 1) // &
                    hex(low + 1:low + 1)
          esc_len = 6
       case default
          escaped = ' '
          escaped(1:1) = ch
          esc_len = 1
       end select
       out(pos + 1:pos + esc_len) = escaped(1:esc_len)
       pos = pos + esc_len
    end do
    out = out(1:pos)
  end function json_escape

  pure function json_string(text) result(out)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: out

    out = '"' // json_escape(text) // '"'
  end function json_string

  pure function json_number(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    if (.not. ieee_is_finite(value)) then
       text = 'null'
       return
    end if
    write(buffer, '(ES24.16E3)') value
    text = trim(adjustl(buffer))
  end function json_number

  pure function json_integer(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function json_integer

  pure function json_optional_number(value, valid) result(text)
    real(real64), intent(in) :: value
    logical, intent(in) :: valid
    character(len=:), allocatable :: text

    if (valid .and. ieee_is_finite(value)) then
       text = json_number(value)
    else
       text = 'null'
    end if
  end function json_optional_number

  pure function json_indent(level) result(text)
    integer, intent(in) :: level
    character(len=:), allocatable :: text

    if (level <= 0) then
       text = ''
    else
       text = repeat(' ', level)
    end if
  end function json_indent

  pure function json_command_record(index, display_name, stats, percentiles, &
       welch, cohens_d_value, cohens_d_valid, indent) result(text)
    integer, intent(in) :: index, indent
    character(len=*), intent(in) :: display_name
    type(summary_stats_t), intent(in) :: stats
    type(percentiles_t), intent(in) :: percentiles
    type(welch_result_t), intent(in) :: welch
    real(real64), intent(in) :: cohens_d_value
    logical, intent(in) :: cohens_d_valid
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)
    character(len=:), allocatable :: pad, inner, inner2, welch_text
    logical :: welch_valid

    pad = json_indent(indent)
    inner = json_indent(indent + 2)
    inner2 = json_indent(indent + 4)
    welch_valid = welch%valid .and. ieee_is_finite(welch%t) .and. &
                  ieee_is_finite(welch%df) .and. &
                  ieee_is_finite(welch%p)
    if (welch_valid) then
       welch_text = '{"t": ' // json_number(welch%t) // ', "df": ' // &
                    json_number(welch%df) // ', "p": ' // &
                    json_number(welch%p) // '}'
    else
       welch_text = 'null'
    end if
    text = pad // '{' // nl // &
         inner // '"index": ' // json_integer(index) // ',' // nl // &
         inner // '"display_name": ' // &
              json_string(display_name) // ',' // nl // &
         inner // '"count": ' // json_integer(stats%count) // ',' // nl // &
         inner // '"mean": ' // json_number(stats%mean) // ',' // nl // &
         inner // '"stddev": ' // json_number(stats%stddev) // ',' // nl // &
         inner // '"median": ' // json_number(stats%median) // ',' // nl // &
         inner // '"min": ' // json_number(stats%minimum) // ',' // nl // &
         inner // '"max": ' // json_number(stats%maximum) // ',' // nl // &
         inner // '"ci95_lower": ' // &
              json_optional_number(stats%ci_lower, stats%ci_valid) // &
              ',' // nl // &
         inner // '"ci95_upper": ' // &
              json_optional_number(stats%ci_upper, stats%ci_valid) // &
              ',' // nl // &
         inner // '"outliers": ' // json_integer(stats%outliers) // ',' // nl // &
         inner // '"percentiles": {' // nl // &
         inner2 // '"p05": ' // json_number(percentiles%p05) // ',' // nl // &
         inner2 // '"p25": ' // json_number(percentiles%p25) // ',' // nl // &
         inner2 // '"p75": ' // json_number(percentiles%p75) // ',' // nl // &
         inner2 // '"p95": ' // json_number(percentiles%p95) // ',' // nl // &
         inner2 // '"iqr": ' // json_number(percentiles%iqr) // nl // &
         inner // '},' // nl // &
         inner // '"welch": ' // welch_text // ',' // nl // &
         inner // '"cohens_d": ' // &
              json_optional_number(cohens_d_value, cohens_d_valid) // &
              nl // &
         pad // '}'
  end function json_command_record

  pure function json_file_record(path, schema_version, provider, &
       version_value, metric, metric_label, commands_text, indent) result(text)
    character(len=*), intent(in) :: path, provider, version_value
    character(len=*), intent(in) :: metric, metric_label, commands_text
    integer, intent(in) :: schema_version, indent
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)
    character(len=:), allocatable :: pad, inner

    pad = json_indent(indent)
    inner = json_indent(indent + 2)
    text = pad // '{' // nl // &
         inner // '"path": ' // json_string(path) // ',' // nl // &
         inner // '"schema_version": ' // &
              json_integer(schema_version) // ',' // nl // &
         inner // '"version_provider": ' // json_string(provider) // ',' // nl // &
         inner // '"version": ' // json_string(version_value) // ',' // nl // &
         inner // '"metric": ' // json_string(metric) // ',' // nl // &
         inner // '"metric_label": ' // json_string(metric_label) // ',' // nl // &
         inner // '"commands": [' // nl // &
         commands_text // nl // &
         inner // ']' // nl // &
         pad // '}'
  end function json_file_record

  pure function json_comparison_member(metric, metric_label, data, &
       raw_paths, indent) result(text)
    character(len=*), intent(in) :: metric, metric_label
    type(comparison_data_t), intent(in) :: data
    type(comparison_label_t), intent(in) :: raw_paths(:)
    integer, intent(in) :: indent
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)
    character(len=:), allocatable :: pad, inner, inner2, inner3, inner4
    integer :: c, f

    pad = json_indent(indent)
    inner = json_indent(indent + 2)
    inner2 = json_indent(indent + 4)
    inner3 = json_indent(indent + 6)
    inner4 = json_indent(indent + 8)
    text = pad // '"comparison": {' // nl // &
         inner // '"metric": ' // json_string(metric) // ',' // nl // &
         inner // '"metric_label": ' // json_string(metric_label) // ',' // nl // &
         inner // '"commands": [' // nl
    do c = 1, data%command_count
       if (c > 1) text = text // ',' // nl
       text = text // inner2 // json_string(data%commands(c)%text)
    end do
    text = text // nl // inner // '],' // nl // &
         inner // '"files": [' // nl
    do f = 1, data%file_count
       if (f > 1) text = text // ',' // nl
       text = text // inner2 // '{' // nl // &
            inner3 // '"path": ' // json_string(raw_paths(f)%text) // &
                 ',' // nl // &
            inner3 // '"label": ' // json_string(data%paths(f)%text) // &
                 ',' // nl // &
            inner3 // '"means": [' // nl
       do c = 1, data%command_count
          if (c > 1) text = text // ',' // nl
          text = text // inner4 // json_number(data%means(c, f))
       end do
       text = text // nl // inner3 // ']' // nl // &
            inner2 // '}'
    end do
    text = text // nl // inner // ']' // nl // &
         pad // '}'
  end function json_comparison_member

  pure function json_parametrized_member(metric, metric_label, data, &
       raw_paths, indent) result(text)
    character(len=*), intent(in) :: metric, metric_label
    type(parametrized_data_t), intent(in) :: data
    type(comparison_label_t), intent(in) :: raw_paths(:)
    integer, intent(in) :: indent
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)
    character(len=:), allocatable :: pad, inner, inner2, inner3, inner4, inner5
    integer :: f, p, point_count

    pad = json_indent(indent)
    inner = json_indent(indent + 2)
    inner2 = json_indent(indent + 4)
    inner3 = json_indent(indent + 6)
    inner4 = json_indent(indent + 8)
    inner5 = json_indent(indent + 10)
    text = pad // '"parametrized": {' // nl // &
         inner // '"metric": ' // json_string(metric) // ',' // nl // &
         inner // '"metric_label": ' // json_string(metric_label) // ',' // nl // &
         inner // '"parameter_name": ' // &
              json_string(data%parameter_name) // ',' // nl // &
         inner // '"files": [' // nl
    do f = 1, data%file_count
       if (f > 1) text = text // ',' // nl
       text = text // inner2 // '{' // nl // &
            inner3 // '"path": ' // json_string(raw_paths(f)%text) // &
                 ',' // nl // &
            inner3 // '"label": ' // json_string(data%files(f)%path) // &
                 ',' // nl // &
            inner3 // '"points": [' // nl
       point_count = 0
       if (allocated(data%files(f)%points)) then
          point_count = size(data%files(f)%points)
       end if
       do p = 1, point_count
          if (p > 1) text = text // ',' // nl
          text = text // inner4 // '{' // nl // &
               inner5 // '"display_name": ' // &
                    json_string(data%files(f)%points(p)%command) // &
                    ',' // nl // &
               inner5 // '"parameter": ' // &
                    json_number(data%files(f)%points(p)%parameter) // &
                    ',' // nl // &
               inner5 // '"mean": ' // &
                    json_number(data%files(f)%points(p)%mean) // &
                    ',' // nl // &
               inner5 // '"stddev": ' // &
                    json_number(data%files(f)%points(p)%stddev) // &
                    nl // &
               inner4 // '}'
       end do
       text = text // nl // inner3 // ']' // nl // &
            inner2 // '}'
    end do
    text = text // nl // inner // ']' // nl // &
         pad // '}'
  end function json_parametrized_member

  pure function json_summary_document(files_text, comparison_member, &
       parametrized_member, include_comparison, include_parametrized) &
       result(text)
    character(len=*), intent(in) :: files_text, comparison_member, &
                                    parametrized_member
    logical, intent(in) :: include_comparison, include_parametrized
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)

    text = '{' // nl // &
         '  "schema": "hyperfart-plot-summary/v1",' // nl // &
         '  "tool": "hyperfart-plot",' // nl // &
         '  "tool_version": "0.1.0",' // nl // &
         '  "files": [' // nl // &
         files_text // nl // &
         '  ]'
    if (include_comparison) then
       text = text // ',' // nl // comparison_member
    end if
    if (include_parametrized) then
       text = text // ',' // nl // parametrized_member
    end if
    text = text // nl // '}' // nl
  end function json_summary_document

  pure function format_human_number(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=64) :: buffer, fmt
    real(real64) :: abs_value
    integer :: decimals

    if (.not. ieee_is_finite(value)) then
       text = 'N/A'
       return
    end if
    abs_value = abs(value)
    if (.not. (abs_value > 0.0_real64)) then
       text = '0'
       return
    end if
    if (abs_value >= 1.0e-3_real64 .and. abs_value < 1.0e4_real64) then
       decimals = max(0, 3 - floor(log10(abs_value)))
       write(fmt, '(A,I0,A)') '(F0.', decimals, ')'
       write(buffer, fmt) value
       text = trim(adjustl(buffer))
       text = normalize_fixed_number(text)
    else
       write(buffer, '(ES0.3E2)') value
       text = trim(adjustl(buffer))
       text = trim_scientific_number(text)
    end if
  end function format_human_number

  pure function normalize_fixed_number(raw) result(text)
    character(len=*), intent(in) :: raw
    character(len=:), allocatable :: text
    integer :: dot, last, i
    logical :: nonzero

    text = raw
    if (len(text) > 0) then
       if (text(1:1) == '.') then
          text = '0' // text
       else if (len(text) >= 2) then
          if (text(1:2) == '-.') text = '-0' // text(2:)
       end if
    end if
    dot = index(text, '.')
    if (dot > 0) then
       last = len(text)
       do while (last > dot .and. text(last:last) == '0')
          last = last - 1
       end do
       if (last == dot) last = last - 1
       if (last >= 1) then
          text = text(1:last)
       else
          text = '0'
       end if
    end if
    if (len(text) > 0) then
       if (text(1:1) == '-') then
          nonzero = .false.
          do i = 2, len(text)
             if (text(i:i) /= '0' .and. text(i:i) /= '.') then
                nonzero = .true.
             end if
          end do
          if (.not. nonzero) text = '0'
       end if
    end if
  end function normalize_fixed_number

  pure function trim_scientific_number(raw) result(text)
    character(len=*), intent(in) :: raw
    character(len=:), allocatable :: text, mantissa, exponent_text
    integer :: epos, dot, last

    epos = index(raw, 'E')
    if (epos <= 1) then
       text = raw
       return
    end if
    mantissa = raw(1:epos - 1)
    exponent_text = raw(epos:)
    dot = index(mantissa, '.')
    if (dot > 0) then
       last = len(mantissa)
       do while (last > dot .and. mantissa(last:last) == '0')
          last = last - 1
       end do
       if (last == dot) last = last - 1
       if (last >= 1) then
          mantissa = mantissa(1:last)
       else
          mantissa = '0'
       end if
    end if
    text = mantissa // exponent_text
  end function trim_scientific_number

  pure function bracketed_unit_token(label) result(unit)
    character(len=*), intent(in) :: label
    character(len=:), allocatable :: unit
    integer :: lb, rb

    unit = ''
    lb = index(label, '[')
    if (lb > 0) then
       rb = index(label(lb + 1:), ']')
       if (rb > 1) unit = label(lb + 1:lb + rb - 1)
    end if
  end function bracketed_unit_token

  pure function summary_unit_suffix(metric, metric_label, &
       reference_metrics, time_unit_set, time_unit_milliseconds, &
       dimensionless) result(suffix)
    character(len=*), intent(in) :: metric, metric_label
    logical, intent(in) :: reference_metrics, time_unit_set, &
                           time_unit_milliseconds, dimensionless
    character(len=:), allocatable :: suffix, unit

    suffix = ''
    if (dimensionless) return
    if (is_time_metric(metric)) then
       if (time_unit_set .and. time_unit_milliseconds) then
          suffix = ' ms'
       else
          suffix = ' s'
       end if
       return
    end if
    if (metric == 'memory_peak_resident') then
       if (reference_metrics) then
          suffix = ' MiB'
       else
          suffix = ' B'
       end if
       return
    end if
    unit = bracketed_unit_token(metric_label)
    if (len(unit) > 0) suffix = ' ' // unit
  end function summary_unit_suffix

  pure function format_summary_real_cell(value, valid, metric, metric_label, &
       reference_metrics, time_unit_set, time_unit_milliseconds, &
       dimensionless) result(text)
    real(real64), intent(in) :: value
    logical, intent(in) :: valid
    character(len=*), intent(in) :: metric, metric_label
    logical, intent(in) :: reference_metrics, time_unit_set, &
                           time_unit_milliseconds, dimensionless
    character(len=:), allocatable :: text
    real(real64) :: adjusted

    if (.not. valid) then
       text = 'N/A'
       return
    end if
    adjusted = value
    if (.not. dimensionless .and. is_time_metric(metric) .and. &
        time_unit_set .and. time_unit_milliseconds) then
       adjusted = convert_time_value(value, .true.)
    end if
    if (.not. ieee_is_finite(adjusted)) then
       text = 'N/A'
       return
    end if
    text = format_human_number(adjusted) // &
         summary_unit_suffix(metric, metric_label, reference_metrics, &
                             time_unit_set, time_unit_milliseconds, &
                             dimensionless)
  end function format_summary_real_cell

  pure function pad_right_display(text, width, width_fn) result(padded)
    character(len=*), intent(in) :: text
    integer, intent(in) :: width
    procedure(summary_width_function) :: width_fn
    character(len=:), allocatable :: padded
    integer :: current

    current = width_fn(text)
    if (current >= width) then
       padded = text
    else
       padded = text // repeat(' ', width - current)
    end if
  end function pad_right_display

  pure function render_summary_table(command_cell, rows, width_fn) result(text)
    character(len=*), intent(in) :: command_cell
    type(summary_table_row_t), intent(in) :: rows(:)
    procedure(summary_width_function) :: width_fn
    character(len=:), allocatable :: text
    character(len=1), parameter :: nl = achar(10)
    character(len=:), allocatable :: line, command_text
    integer :: command_width, field_width, value_width, i

    command_width = max(width_fn('Command'), width_fn(command_cell))
    field_width = width_fn('Field')
    value_width = width_fn('Value')
    do i = 1, size(rows)
       field_width = max(field_width, width_fn(rows(i)%field))
       value_width = max(value_width, width_fn(rows(i)%value))
    end do

    text = pad_right_display('Command', command_width, width_fn) // '  ' // &
         pad_right_display('Field', field_width, width_fn) // '  ' // 'Value'
    text = text // nl // repeat('-', command_width) // '  ' // &
         repeat('-', field_width) // '  ' // repeat('-', value_width)
    do i = 1, size(rows)
       if (i == 1) then
          command_text = command_cell
       else
          command_text = ''
       end if
       line = pad_right_display(command_text, command_width, width_fn) // &
            '  ' // pad_right_display(rows(i)%field, field_width, width_fn) // &
            '  ' // rows(i)%value
       text = text // nl // line
    end do
  end function render_summary_table

  pure subroutine set_summary_row(rows, index, field, value)
    type(summary_table_row_t), intent(inout) :: rows(:)
    integer, intent(in) :: index
    character(len=*), intent(in) :: field, value

    rows(index)%field = field
    rows(index)%value = value
  end subroutine set_summary_row

  pure function render_command_summary_table(command_cell, stats, welch, &
       cohens_d, cohens_valid, metric, metric_label, reference_metrics, &
       time_unit_set, time_unit_milliseconds, include_percentiles, &
       include_welch, values, width_fn) result(text)
    character(len=*), intent(in) :: command_cell
    type(summary_stats_t), intent(in) :: stats
    type(welch_result_t), intent(in) :: welch
    real(real64), intent(in) :: cohens_d, values(:)
    logical, intent(in) :: cohens_valid, reference_metrics, time_unit_set, &
                           time_unit_milliseconds, include_percentiles, &
                           include_welch
    character(len=*), intent(in) :: metric, metric_label
    procedure(summary_width_function) :: width_fn
    character(len=:), allocatable :: text
    type(summary_table_row_t), allocatable :: rows(:)
    type(percentiles_t) :: percentiles
    integer :: row_count, r

    row_count = 9
    if (include_percentiles) row_count = row_count + 5
    if (include_welch) row_count = row_count + 4
    allocate(rows(row_count))
    r = 1
    call set_summary_row(rows, r, 'Count', int_to_text(stats%count))
    r = r + 1
    call set_summary_row(rows, r, 'Mean', format_summary_real_cell(stats%mean, &
         .true., metric, metric_label, reference_metrics, time_unit_set, &
         time_unit_milliseconds, .false.))
    r = r + 1
    call set_summary_row(rows, r, 'StdDev', &
         format_summary_real_cell(stats%stddev, .true., metric, metric_label, &
         reference_metrics, time_unit_set, time_unit_milliseconds, .false.))
    r = r + 1
    call set_summary_row(rows, r, 'Median', &
         format_summary_real_cell(stats%median, .true., metric, metric_label, &
         reference_metrics, time_unit_set, time_unit_milliseconds, .false.))
    r = r + 1
    call set_summary_row(rows, r, 'Min', &
         format_summary_real_cell(stats%minimum, .true., metric, metric_label, &
         reference_metrics, time_unit_set, time_unit_milliseconds, .false.))
    r = r + 1
    call set_summary_row(rows, r, 'Max', &
         format_summary_real_cell(stats%maximum, .true., metric, metric_label, &
         reference_metrics, time_unit_set, time_unit_milliseconds, .false.))
    r = r + 1
    call set_summary_row(rows, r, 'Ci95Lower', &
         format_summary_real_cell(stats%ci_lower, stats%ci_valid, metric, &
         metric_label, reference_metrics, time_unit_set, &
         time_unit_milliseconds, .false.))
    r = r + 1
    call set_summary_row(rows, r, 'Ci95Upper', &
         format_summary_real_cell(stats%ci_upper, stats%ci_valid, metric, &
         metric_label, reference_metrics, time_unit_set, &
         time_unit_milliseconds, .false.))
    r = r + 1
    call set_summary_row(rows, r, 'Outliers', int_to_text(stats%outliers))
    r = r + 1
    if (include_percentiles) then
       call compute_percentiles(values, percentiles)
       call set_summary_row(rows, r, 'P_05', &
            format_summary_real_cell(percentiles%p05, .true., metric, &
            metric_label, reference_metrics, time_unit_set, &
            time_unit_milliseconds, .false.))
       r = r + 1
       call set_summary_row(rows, r, 'P_25', &
            format_summary_real_cell(percentiles%p25, .true., metric, &
            metric_label, reference_metrics, time_unit_set, &
            time_unit_milliseconds, .false.))
       r = r + 1
       call set_summary_row(rows, r, 'P_75', &
            format_summary_real_cell(percentiles%p75, .true., metric, &
            metric_label, reference_metrics, time_unit_set, &
            time_unit_milliseconds, .false.))
       r = r + 1
       call set_summary_row(rows, r, 'P_95', &
            format_summary_real_cell(percentiles%p95, .true., metric, &
            metric_label, reference_metrics, time_unit_set, &
            time_unit_milliseconds, .false.))
       r = r + 1
       call set_summary_row(rows, r, 'IQR', &
            format_summary_real_cell(percentiles%iqr, .true., metric, &
            metric_label, reference_metrics, time_unit_set, &
            time_unit_milliseconds, .false.))
       r = r + 1
    end if
    if (include_welch) then
       call set_summary_row(rows, r, 'WelchT', &
            format_summary_real_cell(welch%t, welch%valid, metric, &
            metric_label, reference_metrics, time_unit_set, &
            time_unit_milliseconds, .true.))
       r = r + 1
       call set_summary_row(rows, r, 'WelchDf', &
            format_summary_real_cell(welch%df, welch%valid, metric, &
            metric_label, reference_metrics, time_unit_set, &
            time_unit_milliseconds, .true.))
       r = r + 1
       call set_summary_row(rows, r, 'WelchP', &
            format_summary_real_cell(welch%p, welch%valid, metric, &
            metric_label, reference_metrics, time_unit_set, &
            time_unit_milliseconds, .true.))
       r = r + 1
       call set_summary_row(rows, r, 'CohensD', &
            format_summary_real_cell(cohens_d, cohens_valid, metric, &
            metric_label, reference_metrics, time_unit_set, &
            time_unit_milliseconds, .true.))
       r = r + 1
    end if
    text = render_summary_table(command_cell, rows, width_fn)
  end function render_command_summary_table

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
