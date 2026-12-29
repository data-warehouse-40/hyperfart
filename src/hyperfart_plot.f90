program hyperfart_plot
  use, intrinsic :: iso_fortran_env, only: real64, output_unit, error_unit
  use, intrinsic :: iso_c_binding, only: c_int
  use plot_json_mod, only: plot_document_t, parse_export_json, read_text_file
  use plot_stats_mod, only: summary_stats_t, welch_result_t, compute_summary, &
                            welch_t_test, cohens_d_effect
  implicit none

  interface
    subroutine c_exit(status) bind(c, name='exit')
      import :: c_int
      integer(c_int), value :: status
    end subroutine c_exit
  end interface

  type :: path_arg_t
    character(len=:), allocatable :: value
  end type path_arg_t

  type :: command_analysis_t
    type(summary_stats_t) :: stats
    type(welch_result_t) :: welch
    real(real64) :: cohens_d_value = 0.0_real64
    logical :: cohens_d_valid = .false.
  end type command_analysis_t

  type :: file_analysis_t
    character(len=:), allocatable :: path
    type(plot_document_t) :: doc
    type(command_analysis_t), allocatable :: commands(:)
  end type file_analysis_t

  integer :: argc, i, nfiles, file_index, cmd_index, rcount
  character(len=:), allocatable :: arg, metric, errmsg, text
  logical :: arg_ok, metric_set, ok, d_valid
  type(path_arg_t), allocatable :: files(:)
  type(file_analysis_t), allocatable :: analyses(:)
  real(real64) :: d_value

  argc = command_argument_count()
  allocate(files(max(0, argc)))
  nfiles = 0
  metric = ''
  metric_set = .false.

  i = 1
  do while (i <= argc)
     call get_argument(i, arg, arg_ok)
     if (.not. arg_ok) call fail_cli('could not read command-line argument')
     if (arg == '--help') then
        call print_help()
        call exit_with_code(0)
     else if (arg == '--version') then
        write(output_unit, '(A)') 'hyperfart-plot 0.1.0'
        flush(output_unit)
        call exit_with_code(0)
     else if (arg == '--metric') then
        if (metric_set) call fail_cli("option '--metric' specified more than once")
        if (i == argc) call fail_cli("option '--metric' requires a value")
        i = i + 1
        call get_argument(i, arg, arg_ok)
        if (.not. arg_ok) call fail_cli('could not read command-line argument')
        metric = arg
        metric_set = .true.
        if (len(metric) == 0) then
           call fail_cli("option '--metric' requires a non-empty value")
        end if
     else if (len(arg) >= 9 .and. arg(1:9) == '--metric=') then
        if (metric_set) call fail_cli("option '--metric' specified more than once")
        if (len(arg) > 9) then
           metric = arg(10:)
        else
           metric = ''
        end if
        metric_set = .true.
        if (len(metric) == 0) then
           call fail_cli("option '--metric' requires a non-empty value")
        end if
     else if (len(arg) > 0 .and. arg(1:1) == '-') then
        call fail_cli("unknown option '" // arg // "'")
     else
        nfiles = nfiles + 1
        files(nfiles)%value = arg
     end if
     i = i + 1
  end do

  if (nfiles == 0) call fail_cli('no input files')

  allocate(analyses(nfiles))
  do file_index = 1, nfiles
     call read_text_file(files(file_index)%value, text, ok, errmsg)
     if (.not. ok) call fail_runtime('Error: ' // errmsg)
     call parse_export_json(text, metric, analyses(file_index)%doc, ok, errmsg)
     if (.not. ok) then
        call fail_runtime('Error: ' // files(file_index)%value // ': ' // errmsg)
     end if
     analyses(file_index)%path = files(file_index)%value
     rcount = size(analyses(file_index)%doc%results)
     allocate(analyses(file_index)%commands(rcount))
     do cmd_index = 1, rcount
        call compute_summary(analyses(file_index)%doc%results(cmd_index)%values, &
                             analyses(file_index)%commands(cmd_index)%stats)
        if (cmd_index > 1) then
           call welch_t_test( &
                analyses(file_index)%doc%results(cmd_index)%values, &
                analyses(file_index)%doc%results(1)%values, &
                analyses(file_index)%commands(cmd_index)%welch)
           call cohens_d_effect( &
                analyses(file_index)%doc%results(cmd_index)%values, &
                analyses(file_index)%doc%results(1)%values, d_value, d_valid)
           analyses(file_index)%commands(cmd_index)%cohens_d_value = d_value
           analyses(file_index)%commands(cmd_index)%cohens_d_valid = d_valid
        end if
     end do
  end do

  do file_index = 1, nfiles
     if (file_index > 1) write(output_unit, '(A)') ''
     call write_file_analysis(analyses(file_index))
  end do
  flush(output_unit)

contains

  subroutine write_file_analysis(analysis)
    type(file_analysis_t), intent(in) :: analysis
    integer :: idx
    character(len=:), allocatable :: provider

    provider = version_provider(analysis%doc%version_key)
    write(output_unit, '(A)') 'File: ' // analysis%path
    write(output_unit, '(A,I0)') 'Schema: ', analysis%doc%schema_version
    write(output_unit, '(A)') 'Version: ' // provider // ' ' // &
                              analysis%doc%version_value
    write(output_unit, '(A)') 'Metric: ' // analysis%doc%metric
    do idx = 1, size(analysis%doc%results)
       write(output_unit, '(A,I0,A)') 'Command ', idx, ': ' // &
            analysis%doc%results(idx)%command
       write(output_unit, '(A,I0)') '  Count: ', analysis%commands(idx)%stats%count
       call write_real_line('  Mean: ', analysis%commands(idx)%stats%mean)
       call write_real_line('  StdDev: ', analysis%commands(idx)%stats%stddev)
       call write_real_line('  Median: ', analysis%commands(idx)%stats%median)
       call write_real_line('  Min: ', analysis%commands(idx)%stats%minimum)
       call write_real_line('  Max: ', analysis%commands(idx)%stats%maximum)
       call write_optional_real_line('  Ci95Lower: ', &
            analysis%commands(idx)%stats%ci_lower, &
            analysis%commands(idx)%stats%ci_valid)
       call write_optional_real_line('  Ci95Upper: ', &
            analysis%commands(idx)%stats%ci_upper, &
            analysis%commands(idx)%stats%ci_valid)
       write(output_unit, '(A,I0)') '  Outliers: ', &
            analysis%commands(idx)%stats%outliers
       if (idx > 1) then
          call write_optional_real_line('  WelchT: ', &
               analysis%commands(idx)%welch%t, &
               analysis%commands(idx)%welch%valid)
          call write_optional_real_line('  WelchDf: ', &
               analysis%commands(idx)%welch%df, &
               analysis%commands(idx)%welch%valid)
          call write_optional_real_line('  WelchP: ', &
               analysis%commands(idx)%welch%p, &
               analysis%commands(idx)%welch%valid)
          call write_optional_real_line("  CohensD: ", &
               analysis%commands(idx)%cohens_d_value, &
               analysis%commands(idx)%cohens_d_valid)
       end if
    end do
  end subroutine write_file_analysis

  subroutine write_real_line(label, value)
    character(len=*), intent(in) :: label
    real(real64), intent(in) :: value

    write(output_unit, '(A)') label // format_real(value)
  end subroutine write_real_line

  subroutine write_optional_real_line(label, value, valid)
    character(len=*), intent(in) :: label
    real(real64), intent(in) :: value
    logical, intent(in) :: valid

    if (valid) then
       call write_real_line(label, value)
    else
       write(output_unit, '(A)') label // 'N/A'
    end if
  end subroutine write_optional_real_line

  pure function format_real(value) result(text)
    real(real64), intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(ES24.16E3)') value
    text = trim(adjustl(buffer))
  end function format_real

  pure function version_provider(key) result(provider)
    character(len=*), intent(in) :: key
    character(len=:), allocatable :: provider

    select case (key)
    case ('hyperfine_version')
       provider = 'hyperfine'
    case ('hyperfart_version')
       provider = 'hyperfart'
    case default
       provider = key
    end select
  end function version_provider

  subroutine get_argument(index, value, ok)
    integer, intent(in) :: index
    character(len=:), allocatable, intent(out) :: value
    logical, intent(out) :: ok
    integer :: length, status

    ok = .false.
    call get_command_argument(index, length=length, status=status)
    if (status /= 0) return
    allocate(character(len=length) :: value)
    if (length > 0) then
       call get_command_argument(index, value, status=status)
       if (status /= 0) return
    end if
    ok = .true.
  end subroutine get_argument

  subroutine print_help()
    write(output_unit, '(A)') &
         'Usage: hyperfart-plot [--metric NAME] [--help] [--version] FILE...'
    write(output_unit, '(A)') ''
    write(output_unit, '(A)') &
         'Read hyperfine 2.0 or hyperfart schema-version-2 JSON exports and print'
    write(output_unit, '(A)') &
         'a deterministic terminal summary with per-command statistics, 95%'
    write(output_unit, '(A)') &
         'confidence intervals, outlier counts, Cohen''s d, and two-sided Welch'
    write(output_unit, '(A)') &
         't-tests against the first command in each file.'
    write(output_unit, '(A)') ''
    write(output_unit, '(A)') 'Options:'
    write(output_unit, '(A)') &
         '  --metric NAME  select NAME from every measurement (default: primary_metric)'
    write(output_unit, '(A)') &
         '  --help         print this help and exit 0'
    write(output_unit, '(A)') &
         '  --version      print hyperfart-plot 0.1.0 and exit 0'
    flush(output_unit)
  end subroutine print_help

  subroutine fail_cli(message)
    character(len=*), intent(in) :: message

    write(error_unit, '(A)') 'error: ' // message
    write(error_unit, '(A)') &
         'Usage: hyperfart-plot [--metric NAME] [--help] [--version] FILE...'
    flush(error_unit)
    flush(output_unit)
    call exit_with_code(2)
  end subroutine fail_cli

  subroutine fail_runtime(message)
    character(len=*), intent(in) :: message

    write(error_unit, '(A)') message
    flush(error_unit)
    flush(output_unit)
    call exit_with_code(1)
  end subroutine fail_runtime

  subroutine exit_with_code(code)
    integer, intent(in) :: code

    if (code == 0) then
       call c_exit(0_c_int)
    else if (code == 2) then
       call c_exit(2_c_int)
    else
       call c_exit(1_c_int)
    end if
  end subroutine exit_with_code

end program hyperfart_plot
