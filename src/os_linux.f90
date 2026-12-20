module os_bindings
  use, intrinsic :: iso_c_binding
  implicit none
  private
  public :: timespec_t, timeval_t, rusage_t, clock_monotonic, errno_eintr, rss_scale, &
            c_errno_location, environment_address, get_platform, platform_kind

  integer(c_int), parameter :: clock_monotonic = 1_c_int, errno_eintr = 4_c_int
  integer, parameter :: platform_kind = 1
  integer, parameter :: rss_scale = 1024
  type, bind(c) :: timespec_t
    integer(c_long) :: tv_sec, tv_nsec
  end type
  type, bind(c) :: timeval_t
    integer(c_long) :: tv_sec, tv_usec
  end type
  include 'os_rusage.inc'
  type, bind(c) :: utsname_t
    character(c_char) :: sysname(65), nodename(65), release(65), version(65), machine(65), domainname(65)
  end type
  interface
    function c_errno_location() bind(c, name='__errno_location') result(ptr)
      import :: c_ptr
      type(c_ptr) :: ptr
    end function
    function c_dlsym(handle, symbol) bind(c, name='dlsym') result(ptr)
      import :: c_ptr, c_char
      type(c_ptr), value :: handle
      character(c_char), intent(in) :: symbol(*)
      type(c_ptr) :: ptr
    end function
    function c_uname(buf) bind(c, name='uname') result(rc)
      import :: c_int, utsname_t
      type(utsname_t), intent(out) :: buf
      integer(c_int) :: rc
    end function
  end interface
contains
  function environment_address() result(ptr)
    type(c_ptr) :: ptr
    ptr = c_dlsym(c_null_ptr, 'environ' // c_null_char)
  end function
  include 'os_platform.inc'
end module os_bindings
