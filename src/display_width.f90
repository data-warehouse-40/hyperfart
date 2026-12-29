module display_width_mod
  implicit none
  private
  public :: unicode_display_width

  include 'display_width_tables.inc'

  integer, parameter :: zwj = int(z'200D')
  integer, parameter :: tifinagh_joiner = int(z'2D7F')
  integer, parameter :: hangul_choseong_filler = int(z'115F')
  integer, parameter :: khmer_vowel_qaa = int(z'17A4')
  integer, parameter :: khmer_sign_beyyal = int(z'17D8')
  integer, parameter :: hangul_v_start = int(z'1160')
  integer, parameter :: hangul_v_end = int(z'11FF')
  integer, parameter :: hangul_t_start = int(z'D7B0')
  integer, parameter :: hangul_t_end = int(z'D7FF')

contains

  ! Unicode display-width core for progress rendering (F7).
  !
  ! Width classes implemented, in precedence order:
  !   1. Printable ASCII width 1; C0 and C1 controls width 0; four explicit
  !      codepoints (U+2D7F width 1, U+115F width 2, U+17A4 width 2, U+17D8
  !      width 3).
  !   2. Zero width for East Asian Mn/Me/Cf ranges, Hangul V/T ranges
  !      U+1160..U+11FF and U+D7B0..U+D7FF, the explicit U+A8FA,
  !      and the prepended marks U+0605, U+070F, U+0890, U+0891, and U+08E2.
  !   3. East Asian Wide/Fullwidth ranges width 2.
  !   4. Wide emoji ZWJ clusters: a U+200D after a width-2 base joins the next
  !      wide codepoint, which adds 0 and remains the active base. Intervening
  !      zero-width marks preserve the join state.
  !   5. All other codepoints width 1.
  !
  ! Invalid or truncated UTF-8 counts 1 column per invalid byte and advances
  ! one byte. ANSI escape sequences are not stripped here.
  !
  ! The range tables are generated from Unicode 16 data in
  ! src/display_width_tables.inc, matching the reference unicode-width 0.2.2
  ! data version. Not ported: CRLF handling; VS16 and emoji presentation;
  ! keycap and emoji modifier sequences; punctuation variation-selector pairs;
  ! script ligatures (Arabic, Buginese, Hebrew, Khmer, Kirat Rai, Lisu, Old
  ! Turkic, Tifinagh); Prepend characters outside the five prepended marks
  ! U+0605, U+070F, U+0890, U+0891, and U+08E2; and unassigned-property edge
  ! cases beyond these tables. These residuals are tracked as finding F20.
  pure function unicode_display_width(text) result(width)
    character(len=*), intent(in) :: text
    integer :: width
    integer :: index, n, code, used, cell, added
    logical :: wide, active_base, pending_join

    width = 0
    index = 1
    n = len(text)
    active_base = .false.
    pending_join = .false.

    do while (index <= n)
       call decode_utf8(text, index, n, code, used)
       if (used == 0) then
          width = width + 1
          active_base = .false.
          pending_join = .false.
          index = index + 1
          cycle
       end if
       index = index + used

       call classify_code(code, cell, wide)
       if (cell == 0) then
          if (code == zwj) pending_join = active_base
          cycle
       end if

       if (wide .and. pending_join) then
          added = 0
          active_base = .true.
          pending_join = .false.
       else
          added = cell
          active_base = wide
          pending_join = .false.
       end if
       width = width + added
    end do
  end function unicode_display_width

  pure subroutine classify_code(code, width, wide)
    integer, intent(in) :: code
    integer, intent(out) :: width
    logical, intent(out) :: wide

    width = 1
    wide = .false.

    if (code >= 32 .and. code <= 126) then
       width = 1
       return
    else if (code < 32 .or. (code >= 127 .and. code <= 159)) then
       width = 0
       return
    end if

    if (code == tifinagh_joiner) then
       width = 1
       return
    else if (code == hangul_choseong_filler .or. code == khmer_vowel_qaa) then
       width = 2
       wide = .true.
       return
    else if (code == khmer_sign_beyyal) then
       width = 3
       return
    end if

    if (is_zero_width(code)) then
       width = 0
       return
    end if

    if (range_contains(code, wide_range_low, wide_range_high, wide_range_count)) then
       width = 2
       wide = .true.
       return
    end if
  end subroutine classify_code

  pure function is_zero_width(code) result(zero)
    integer, intent(in) :: code
    logical :: zero

    zero = .false.
    if (range_contains(code, zero_range_low, zero_range_high, zero_range_count)) then
       zero = .true.
       return
    end if
    if (code >= hangul_v_start .and. code <= hangul_v_end) then
       zero = .true.
       return
    end if
    if (code >= hangul_t_start .and. code <= hangul_t_end) then
       zero = .true.
       return
    end if
    select case (code)
    case (int(z'0605'), int(z'070F'), int(z'0890'), int(z'0891'), int(z'08E2'), &
          int(z'A8FA'))
       zero = .true.
    end select
  end function is_zero_width

  pure function range_contains(code, lows, highs, count) result(found)
    integer, intent(in) :: code, count
    integer, intent(in) :: lows(count), highs(count)
    logical :: found
    integer :: low, high, middle

    found = .false.
    low = 1
    high = count
    do while (low <= high)
       middle = (low + high) / 2
       if (code < lows(middle)) then
          high = middle - 1
       else if (code > highs(middle)) then
          low = middle + 1
       else
          found = .true.
          return
       end if
    end do
  end function range_contains

  pure subroutine decode_utf8(text, index, n, code, used)
    character(len=*), intent(in) :: text
    integer, intent(in) :: index, n
    integer, intent(out) :: code, used
    integer :: b0, b1, b2, b3

    code = -1
    used = 0
    b0 = iachar(text(index:index))

    if (b0 < 128) then
       code = b0
       used = 1
    else if (b0 >= 194 .and. b0 <= 223) then
       if (index + 1 <= n) then
          b1 = iachar(text(index + 1:index + 1))
          if (is_continuation(b1)) then
             code = (b0 - 192) * 64 + (b1 - 128)
             used = 2
          end if
       end if
    else if (b0 >= 224 .and. b0 <= 239) then
       if (index + 2 <= n) then
          b1 = iachar(text(index + 1:index + 1))
          b2 = iachar(text(index + 2:index + 2))
          if (is_continuation(b2)) then
             if (valid_three_byte_second(b0, b1)) then
                code = (b0 - 224) * 4096 + (b1 - 128) * 64 + (b2 - 128)
                used = 3
             end if
          end if
       end if
    else if (b0 >= 240 .and. b0 <= 244) then
       if (index + 3 <= n) then
          b1 = iachar(text(index + 1:index + 1))
          b2 = iachar(text(index + 2:index + 2))
          b3 = iachar(text(index + 3:index + 3))
          if (is_continuation(b2) .and. is_continuation(b3)) then
             if (valid_four_byte_second(b0, b1)) then
                code = (b0 - 240) * 262144 + (b1 - 128) * 4096 + &
                     (b2 - 128) * 64 + (b3 - 128)
                used = 4
             end if
          end if
       end if
    end if
  end subroutine decode_utf8

  pure function is_continuation(byte) result(valid)
    integer, intent(in) :: byte
    logical :: valid

    valid = byte >= 128 .and. byte <= 191
  end function is_continuation

  pure function valid_three_byte_second(first, second) result(valid)
    integer, intent(in) :: first, second
    logical :: valid

    if (first == 224) then
       valid = second >= 160 .and. second <= 191
    else if (first == 237) then
       valid = second >= 128 .and. second <= 159
    else
       valid = is_continuation(second)
    end if
  end function valid_three_byte_second

  pure function valid_four_byte_second(first, second) result(valid)
    integer, intent(in) :: first, second
    logical :: valid

    if (first == 240) then
       valid = second >= 144 .and. second <= 191
    else if (first == 244) then
       valid = second >= 128 .and. second <= 143
    else
       valid = is_continuation(second)
    end if
  end function valid_four_byte_second

end module display_width_mod
