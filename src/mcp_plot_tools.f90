module mcp_plot_tools_mod
  use, intrinsic :: iso_fortran_env, only: real64, int64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use plot_json_mod, only: plot_document_t, parse_export_json, &
       read_text_file, result_display_name
  use plot_stats_mod, only: summary_stats_t, welch_result_t, percentiles_t, &
       compute_summary, welch_t_test, cohens_d_effect, compute_percentiles
  use mcp_json_mod, only: json_quote
  implicit none
  private

  integer, parameter, public :: mcp_max_files = 16
  integer(int64), parameter :: max_file_bytes = 8388608_int64
  integer(int64), parameter :: max_total_bytes = 16777216_int64

  type, public :: mcp_path_t
     character(len=:), allocatable :: text
  end type mcp_path_t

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

  public :: mcp_plot_artifact, mcp_percent_encode, mcp_build_result_uri, &
            mcp_parse_result_uri

contains

  subroutine mcp_plot_artifact(tool, paths, metric, has_metric, artifact, &
                               err_code, err_message)
    character(len=*), intent(in) :: tool, metric
    type(mcp_path_t), intent(in) :: paths(:)
    logical, intent(in) :: has_metric
    character(len=:), allocatable, intent(out) :: artifact
    character(len=:), allocatable, intent(out) :: err_code, err_message
    type(file_analysis_t), allocatable :: analyses(:)
    character(len=:), allocatable :: text, ferr, path
    character(len=:), allocatable :: files_text, commands_text, record
    character(len=:), allocatable :: comparison_text
    character(len=:), allocatable :: welch_text, welch_t, welch_df, welch_p
    type(percentiles_t) :: percentiles
    logical :: exists, ok, d_valid
    integer :: nfiles, f, c, rcount, ios
    integer(int64) :: nbytes, total_bytes
    real(real64) :: d_value

    artifact = ''
    err_code = ''
    err_message = ''
    nfiles = size(paths)
    total_bytes = 0_int64

    do f = 1, nfiles
       path = paths(f)%text
       inquire(file=path, exist=exists, size=nbytes, iostat=ios)
       if (ios /= 0) then
          err_code = 'input_unavailable'
          err_message = "could not inspect input file '" // path // "'"
          return
       end if
       if (.not. exists) then
          err_code = 'input_unavailable'
          err_message = "input file not found: '" // path // "'"
          return
       end if
       if (nbytes < 0_int64) then
          err_code = 'input_unavailable'
          err_message = "could not determine size of input file '" // &
               path // "'"
          return
       end if
       if (nbytes > max_file_bytes) then
          err_code = 'input_too_large'
          err_message = "input file '" // path // &
               "' exceeds the 8388608-byte per-file limit"
          return
       end if
       total_bytes = total_bytes + nbytes
       if (total_bytes > max_total_bytes) then
          err_code = 'input_too_large'
          err_message = "total input size including '" // path // &
               "' exceeds the 16777216-byte limit"
          return
       end if
    end do

    allocate(analyses(nfiles))
    do f = 1, nfiles
       path = paths(f)%text
       call read_text_file(path, text, ok, ferr)
       if (.not. ok) then
          err_code = 'input_unavailable'
          err_message = "could not read input file '" // path // "': " // ferr
          return
       end if
       if (int(len(text), int64) > max_file_bytes) then
          err_code = 'input_too_large'
          err_message = "input file '" // path // &
               "' exceeds the 8388608-byte per-file limit"
          return
       end if
       if (has_metric) then
          call parse_export_json(text, metric, analyses(f)%doc, ok, ferr)
       else
          call parse_export_json(text, '', analyses(f)%doc, ok, ferr)
       end if
       if (.not. ok) then
          err_code = 'invalid_input_schema'
          err_message = "input file '" // path // "': " // ferr
          return
       end if
       analyses(f)%path = path
       rcount = size(analyses(f)%doc%results)
       allocate(analyses(f)%commands(rcount))
       do c = 1, rcount
          call compute_summary(analyses(f)%doc%results(c)%values, &
               analyses(f)%commands(c)%stats)
          if (c > 1) then
             call welch_t_test(analyses(f)%doc%results(c)%values, &
                  analyses(f)%doc%results(1)%values, &
                  analyses(f)%commands(c)%welch)
             call cohens_d_effect(analyses(f)%doc%results(c)%values, &
                  analyses(f)%doc%results(1)%values, d_value, d_valid)
             analyses(f)%commands(c)%cohens_d_value = d_value
             analyses(f)%commands(c)%cohens_d_valid = d_valid
          end if
       end do
    end do

    if (tool == 'compare') then
       do f = 2, nfiles
          if (analyses(f)%doc%metric /= analyses(1)%doc%metric) then
             err_code = 'incompatible_inputs'
             err_message = "input files select different metrics: '" // &
                  analyses(1)%path // "' selects '" // &
                  analyses(1)%doc%metric // "' and '" // analyses(f)%path // &
                  "' selects '" // analyses(f)%doc%metric // "'"
             return
          end if
          if (size(analyses(f)%doc%results) /= &
              size(analyses(1)%doc%results)) then
             err_code = 'incompatible_inputs'
             err_message = "command list mismatch in '" // analyses(f)%path // &
                  "': expected " // &
                  int_to_text(size(analyses(1)%doc%results)) // &
                  " commands, found " // &
                  int_to_text(size(analyses(f)%doc%results))
             return
          end if
          do c = 1, size(analyses(1)%doc%results)
             if (result_display_name(analyses(f)%doc%results(c)) /= &
                 result_display_name(analyses(1)%doc%results(c))) then
                err_code = 'incompatible_inputs'
                err_message = "command list mismatch in '" // &
                     analyses(f)%path // "': command " // int_to_text(c) // &
                     " display name differs"
                return
             end if
          end do
       end do
    end if

    files_text = ''
    do f = 1, nfiles
       commands_text = ''
       do c = 1, size(analyses(f)%doc%results)
          call compute_percentiles(analyses(f)%doc%results(c)%values, &
               percentiles)
          welch_text = 'null'
          if (analyses(f)%commands(c)%welch%valid .and. &
              ieee_is_finite(analyses(f)%commands(c)%welch%t) .and. &
              ieee_is_finite(analyses(f)%commands(c)%welch%df) .and. &
              ieee_is_finite(analyses(f)%commands(c)%welch%p)) then
             welch_t = json_number(analyses(f)%commands(c)%welch%t)
             welch_df = json_number(analyses(f)%commands(c)%welch%df)
             welch_p = json_number(analyses(f)%commands(c)%welch%p)
             welch_text = '{"t":' // welch_t // ',"df":' // welch_df // &
                  ',"p":' // welch_p // '}'
          end if
          record = '{"index":' // int_to_text(c) // &
               ',"display_name":' // &
               json_quote(result_display_name( &
                    analyses(f)%doc%results(c))) // &
               ',"count":' // &
               int_to_text(analyses(f)%commands(c)%stats%count) // &
               ',"mean":' // &
               json_number(analyses(f)%commands(c)%stats%mean) // &
               ',"stddev":' // &
               json_number(analyses(f)%commands(c)%stats%stddev) // &
               ',"median":' // &
               json_number(analyses(f)%commands(c)%stats%median) // &
               ',"min":' // &
               json_number(analyses(f)%commands(c)%stats%minimum) // &
               ',"max":' // &
               json_number(analyses(f)%commands(c)%stats%maximum) // &
               ',"ci95_lower":' // &
               json_optional_number(analyses(f)%commands(c)%stats%ci_lower, &
                    analyses(f)%commands(c)%stats%ci_valid) // &
               ',"ci95_upper":' // &
               json_optional_number(analyses(f)%commands(c)%stats%ci_upper, &
                    analyses(f)%commands(c)%stats%ci_valid) // &
               ',"outliers":' // &
               int_to_text(analyses(f)%commands(c)%stats%outliers) // &
               ',"percentiles":{"p05":' // json_number(percentiles%p05) // &
               ',"p25":' // json_number(percentiles%p25) // &
               ',"p75":' // json_number(percentiles%p75) // &
               ',"p95":' // json_number(percentiles%p95) // &
               ',"iqr":' // json_number(percentiles%iqr) // &
               '},"welch":' // welch_text // &
               ',"cohens_d":' // &
               json_optional_number(analyses(f)%commands(c)%cohens_d_value, &
                    analyses(f)%commands(c)%cohens_d_valid) // '}'
          if (c > 1) commands_text = commands_text // ','
          commands_text = commands_text // record
       end do
       record = '{"path":' // json_quote(analyses(f)%path) // &
            ',"schema_version":' // &
            int_to_text(analyses(f)%doc%schema_version) // &
            ',"version_provider":' // &
            json_quote(version_provider(analyses(f)%doc%version_key)) // &
            ',"version":' // json_quote(analyses(f)%doc%version_value) // &
            ',"metric":' // json_quote(analyses(f)%doc%metric) // &
            ',"metric_label":' // json_quote(analyses(f)%doc%metric) // &
            ',"commands":[' // commands_text // ']}'
       if (f > 1) files_text = files_text // ','
       files_text = files_text // record
    end do

    artifact = '{"schema":"hyperfart-plot-summary/v1",' // &
         '"tool":"hyperfart-plot","tool_version":"0.1.0",' // &
         '"files":[' // files_text // ']'

    if (tool == 'compare') then
       comparison_text = '{"metric":' // &
            json_quote(analyses(1)%doc%metric) // ',"metric_label":' // &
            json_quote(analyses(1)%doc%metric) // ',"commands":['
       do c = 1, size(analyses(1)%doc%results)
          if (c > 1) comparison_text = comparison_text // ','
          comparison_text = comparison_text // &
               json_quote(result_display_name(analyses(1)%doc%results(c)))
       end do
       comparison_text = comparison_text // '],"files":['
       do f = 1, nfiles
          if (f > 1) comparison_text = comparison_text // ','
          comparison_text = comparison_text // '{"path":' // &
               json_quote(analyses(f)%path) // ',"label":' // &
               json_quote(analyses(f)%path) // ',"means":['
          do c = 1, size(analyses(f)%doc%results)
             if (c > 1) comparison_text = comparison_text // ','
             comparison_text = comparison_text // &
                  json_number(analyses(f)%commands(c)%stats%mean)
          end do
          comparison_text = comparison_text // ']}'
       end do
       comparison_text = comparison_text // ']}'
       artifact = artifact // ',"comparison":' // comparison_text
    end if
    artifact = artifact // '}'
  end subroutine mcp_plot_artifact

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

  pure function int_to_text(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text
    character(len=32) :: buffer

    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int_to_text

  function mcp_percent_encode(text) result(encoded)
    character(len=*), intent(in) :: text
    character(len=:), allocatable :: encoded
    character(len=16), parameter :: hex = '0123456789ABCDEF'
    character(len=:), allocatable :: buffer
    character(len=1) :: ch
    integer :: i, code, pos

    allocate(character(len=max(1, len(text) * 3)) :: buffer)
    pos = 0
    do i = 1, len(text)
       ch = text(i:i)
       code = iachar(ch)
       if (is_unreserved(code)) then
          pos = pos + 1
          buffer(pos:pos) = ch
       else
          pos = pos + 1
          buffer(pos:pos) = '%'
          pos = pos + 1
          buffer(pos:pos) = hex(code / 16 + 1:code / 16 + 1)
          pos = pos + 1
          buffer(pos:pos) = hex(mod(code, 16) + 1:mod(code, 16) + 1)
       end if
    end do
    if (pos == 0) then
       encoded = ''
    else
       encoded = buffer(1:pos)
    end if
  end function mcp_percent_encode

  function mcp_build_result_uri(tool, paths, metric, has_metric) result(uri)
    character(len=*), intent(in) :: tool, metric
    type(mcp_path_t), intent(in) :: paths(:)
    logical, intent(in) :: has_metric
    character(len=:), allocatable :: uri
    integer :: i

    uri = 'hyperfart://result/' // tool // '/v1?'
    do i = 1, size(paths)
       if (i > 1) uri = uri // '&'
       uri = uri // 'file=' // mcp_percent_encode(paths(i)%text)
    end do
    if (has_metric) then
       uri = uri // '&metric=' // mcp_percent_encode(metric)
    end if
  end function mcp_build_result_uri

  subroutine mcp_parse_result_uri(uri, tool, paths, metric, has_metric, ok, &
                                  errmsg)
    character(len=*), intent(in) :: uri
    character(len=:), allocatable, intent(out) :: tool, metric
    type(mcp_path_t), allocatable, intent(out) :: paths(:)
    logical, intent(out) :: has_metric, ok
    character(len=:), allocatable, intent(out) :: errmsg
    character(len=*), parameter :: prefix = 'hyperfart://result/'
    type(mcp_path_t) :: temp_paths(mcp_max_files)
    character(len=:), allocatable :: after, rest, query, token, key
    character(len=:), allocatable :: raw_value, value, dec_message
    integer :: slash, amp, eq, pos, count_files, i
    logical :: dec_ok

    ok = .false.
    tool = ''
    metric = ''
    has_metric = .false.
    errmsg = ''
    if (len(uri) < len(prefix)) then
       errmsg = 'malformed result URI: missing hyperfart://result/ prefix'
       return
    end if
    if (uri(1:len(prefix)) /= prefix) then
       errmsg = 'malformed result URI: missing hyperfart://result/ prefix'
       return
    end if
    after = uri(len(prefix) + 1:)
    slash = index(after, '/')
    if (slash == 0) then
       errmsg = 'malformed result URI: missing tool segment'
       return
    end if
    tool = after(1:slash - 1)
    if (tool /= 'summarize' .and. tool /= 'compare') then
       errmsg = "malformed result URI: unknown result tool '" // tool // "'"
       return
    end if
    rest = after(slash:)
    if (len(rest) < 4) then
       errmsg = 'malformed result URI: missing /v1 query'
       return
    end if
    if (rest(1:4) /= '/v1?') then
       if (rest == '/v1') then
          errmsg = 'malformed result URI: missing query string'
       else
          errmsg = 'malformed result URI: unsupported result URI version'
       end if
       return
    end if
    query = rest(5:)
    if (len(query) == 0) then
       errmsg = 'malformed result URI: missing file parameter'
       return
    end if
    if (query(len(query):len(query)) == '&') then
       errmsg = 'malformed result URI: empty query parameter'
       return
    end if

    count_files = 0
    pos = 1
    do while (pos <= len(query))
       amp = index(query(pos:), '&')
       if (amp == 0) then
          token = query(pos:)
          pos = len(query) + 1
       else
          token = query(pos:pos + amp - 2)
          pos = pos + amp
       end if
       if (len(token) == 0) then
          errmsg = 'malformed result URI: empty query parameter'
          return
       end if
       eq = index(token, '=')
       if (eq == 0 .or. eq == 1) then
          errmsg = 'malformed result URI: query parameter requires key and value'
          return
       end if
       key = token(1:eq - 1)
       raw_value = token(eq + 1:)
       if (key == 'file') then
          if (len(raw_value) == 0) then
             errmsg = 'malformed result URI: empty file parameter'
             return
          end if
          call percent_decode(raw_value, value, dec_ok, dec_message)
          if (.not. dec_ok) then
             errmsg = 'malformed result URI: ' // dec_message
             return
          end if
          count_files = count_files + 1
          if (count_files > mcp_max_files) then
             errmsg = 'malformed result URI: too many file parameters'
             return
          end if
          temp_paths(count_files)%text = value
       else if (key == 'metric') then
          if (has_metric) then
             errmsg = 'malformed result URI: duplicate metric key'
             return
          end if
          if (len(raw_value) == 0) then
             errmsg = 'malformed result URI: empty metric parameter'
             return
          end if
          call percent_decode(raw_value, value, dec_ok, dec_message)
          if (.not. dec_ok) then
             errmsg = 'malformed result URI: ' // dec_message
             return
          end if
          metric = value
          has_metric = .true.
       else
          errmsg = "malformed result URI: unknown query key '" // key // "'"
          return
       end if
    end do

    if (count_files == 0) then
       errmsg = 'malformed result URI: missing file parameter'
       return
    end if
    if (tool == 'compare' .and. count_files < 2) then
       errmsg = 'malformed result URI: compare requires at least two files'
       return
    end if
    allocate(paths(count_files))
    do i = 1, count_files
       paths(i)%text = temp_paths(i)%text
    end do
    ok = .true.
  end subroutine mcp_parse_result_uri

  subroutine percent_decode(encoded, decoded, ok, errmsg)
    character(len=*), intent(in) :: encoded
    character(len=:), allocatable, intent(out) :: decoded
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(out) :: errmsg
    character(len=:), allocatable :: buffer
    character(len=1) :: ch
    integer :: i, pos, code, hi, lo

    allocate(character(len=max(1, len(encoded))) :: buffer)
    decoded = ''
    errmsg = ''
    ok = .false.
    pos = 0
    i = 1
    do while (i <= len(encoded))
       ch = encoded(i:i)
       code = iachar(ch)
       if (ch == '%') then
          if (i + 2 > len(encoded)) then
             errmsg = 'bad percent escape'
             return
          end if
          hi = hex_value(encoded(i + 1:i + 1))
          lo = hex_value(encoded(i + 2:i + 2))
          if (hi < 0 .or. lo < 0) then
             errmsg = 'bad percent escape'
             return
          end if
          pos = pos + 1
          buffer(pos:pos) = achar(hi * 16 + lo)
          i = i + 3
       else
          if (.not. is_unreserved(code)) then
             errmsg = 'non-canonical character in percent-encoded value'
             return
          end if
          pos = pos + 1
          buffer(pos:pos) = ch
          i = i + 1
       end if
    end do
    if (pos == 0) then
       decoded = ''
    else
       decoded = buffer(1:pos)
    end if
    ok = .true.
  end subroutine percent_decode

  pure function is_unreserved(code) result(unreserved)
    integer, intent(in) :: code
    logical :: unreserved

    unreserved = (code >= 48 .and. code <= 57) .or. &
                 (code >= 65 .and. code <= 90) .or. &
                 (code >= 97 .and. code <= 122) .or. &
                 code == 45 .or. code == 46 .or. code == 95 .or. code == 126
  end function is_unreserved

  pure function hex_value(ch) result(value)
    character(len=1), intent(in) :: ch
    integer :: value
    integer :: code

    code = iachar(ch)
    if (code >= 48 .and. code <= 57) then
       value = code - 48
    else if (code >= 65 .and. code <= 70) then
       value = code - 65 + 10
    else if (code >= 97 .and. code <= 102) then
       value = code - 97 + 10
    else
       value = -1
    end if
  end function hex_value

end module mcp_plot_tools_mod
