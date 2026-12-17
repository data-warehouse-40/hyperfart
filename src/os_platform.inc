  subroutine get_platform(os_name, arch_name)
    character(len=:), allocatable, intent(out) :: os_name, arch_name
    type(utsname_t) :: info
    integer(c_int) :: rc

    rc = c_uname(info)
    if (rc /= 0_c_int) then
       os_name = ''
       arch_name = ''
       return
    end if
    os_name = c_chars_to_string(info%sysname)
    arch_name = c_chars_to_string(info%machine)
  end subroutine

  function c_chars_to_string(chars) result(text)
    character(c_char), intent(in) :: chars(:)
    character(len=:), allocatable :: text
    integer :: i, length

    length = 0
    do i = 1, size(chars)
       if (chars(i) == c_null_char) exit
       length = i
    end do
    allocate(character(len=length) :: text)
    do i = 1, length
       text(i:i) = chars(i)
    end do
  end function
