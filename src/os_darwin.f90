module os_bindings
  use, intrinsic :: iso_c_binding
  implicit none
  private
  public :: timespec_t, timeval_t, rusage_t, clock_monotonic, errno_eintr, rss_scale, &
            c_errno_location, environment_address, get_platform, platform_kind

  integer(c_int), parameter :: clock_monotonic = 6_c_int, errno_eintr = 4_c_int
  integer, parameter :: platform_kind = 2
  integer, parameter :: rss_scale = 1
  type, bind(c) :: timespec_t
    integer(c_long) :: tv_sec, tv_nsec
  end type
  type, bind(c) :: timeval_t
    integer(c_long) :: tv_sec
    integer(c_int) :: tv_usec
  end type
  include 'os_rusage.inc'
  type, bind(c) :: utsname_t
    character(c_char) :: sysname(256), nodename(256), release(256), version(256), machine(256)
  end type
  interface
    function c_errno_location() bind(c, name='__error') result(ptr)
      import :: c_ptr
      type(c_ptr) :: ptr
    end function
    function c_ns_get_environ() bind(c, name='_NSGetEnviron') result(ptr)
      import :: c_ptr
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
    ptr = c_ns_get_environ()
  end function
  include 'os_platform.inc'
end module os_bindings
