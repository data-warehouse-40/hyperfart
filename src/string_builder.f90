module string_builder_mod
  implicit none
  private
  public :: string_builder_t, sb_init, sb_reset, sb_append, sb_append_char, &
            sb_to_string

  integer, parameter :: default_initial_capacity = 1024
  integer, parameter :: minimum_capacity = 16

  type :: string_builder_t
    character(len=:), allocatable :: buffer
    integer :: length = 0
  end type string_builder_t

contains

  pure subroutine sb_init(builder, initial_capacity)
    type(string_builder_t), intent(out) :: builder
    integer, intent(in), optional :: initial_capacity
    integer :: capacity

    capacity = default_initial_capacity
    if (present(initial_capacity)) capacity = initial_capacity
    if (capacity < minimum_capacity) capacity = minimum_capacity
    allocate(character(len=capacity) :: builder%buffer)
    builder%length = 0
  end subroutine sb_init

  pure subroutine sb_reset(builder)
    type(string_builder_t), intent(inout) :: builder
    builder%length = 0
  end subroutine sb_reset

  pure subroutine sb_ensure_capacity(builder, needed)
    type(string_builder_t), intent(inout) :: builder
    integer, intent(in) :: needed
    integer :: capacity
    character(len=:), allocatable :: grown

    if (needed <= len(builder%buffer)) return
    capacity = max(len(builder%buffer) * 2, needed)
    if (capacity < minimum_capacity) capacity = minimum_capacity
    allocate(character(len=capacity) :: grown)
    if (builder%length > 0) grown(1:builder%length) = builder%buffer(1:builder%length)
    call move_alloc(grown, builder%buffer)
  end subroutine sb_ensure_capacity

  pure subroutine sb_append(builder, text)
    type(string_builder_t), intent(inout) :: builder
    character(len=*), intent(in) :: text
    integer :: text_length, new_length

    text_length = len(text)
    if (text_length == 0) return
    new_length = builder%length + text_length
    call sb_ensure_capacity(builder, new_length)
    builder%buffer(builder%length + 1:new_length) = text
    builder%length = new_length
  end subroutine sb_append

  pure subroutine sb_append_char(builder, c)
    type(string_builder_t), intent(inout) :: builder
    character(len=1), intent(in) :: c
    integer :: new_length

    new_length = builder%length + 1
    call sb_ensure_capacity(builder, new_length)
    builder%buffer(new_length:new_length) = c
    builder%length = new_length
  end subroutine sb_append_char

  pure function sb_to_string(builder) result(text)
    type(string_builder_t), intent(in) :: builder
    character(len=:), allocatable :: text

    if (builder%length == 0) then
       text = ''
    else
       text = builder%buffer(1:builder%length)
    end if
  end function sb_to_string

end module string_builder_mod
