program hyperfart_mcp
  use, intrinsic :: iso_fortran_env, only: input_unit, output_unit, error_unit, &
       iostat_end, iostat_eor
  use, intrinsic :: iso_c_binding, only: c_int
  use metrics_mod, only: metric_count, metric_name, metric_label, &
       metric_json_unit, metric_is_time, metric_is_memory
  use mcp_json_mod, only: json_document, json_number, json_string, json_object, &
       json_array, json_parse, json_object_index, json_child_count, &
       json_quote, json_compact
  use mcp_plot_tools_mod, only: mcp_path_t, mcp_max_files, mcp_plot_artifact, &
       mcp_build_result_uri, mcp_parse_result_uri
  use mcp_bench_mod, only: benchmark_result_schema_text, benchmark_tool_json, &
       benchmark_tool_result, mcp_benchmark_result_uri, &
       mcp_benchmark_embedded_only_message
  implicit none

  interface
     subroutine c_exit(status) bind(c, name='exit')
       import :: c_int
       integer(c_int), value :: status
     end subroutine c_exit
  end interface

  integer :: status
  integer :: nargs
  character(len=:), allocatable :: arg
  logical :: arg_ok

  nargs = command_argument_count()
  if (nargs == 0) then
     call run_server()
     status = 0
  else if (nargs == 1) then
     call get_argument(1, arg, arg_ok)
     if (.not. arg_ok) then
        write(error_unit, '(A)') 'error: could not read command-line argument'
        status = 2
     else if (arg == '--version') then
        write(output_unit, '(A)') 'hyperfart-mcp 0.1.0'
        flush(output_unit)
        status = 0
     else if (arg == '--help') then
        call print_help()
        status = 0
     else
        write(error_unit, '(A)') "error: unsupported option '" // arg // "'"
        write(error_unit, '(A)') 'Usage: hyperfart-mcp [--version] [--help]'
        status = 2
     end if
  else
     write(error_unit, '(A)') 'error: too many command-line arguments'
     write(error_unit, '(A)') 'Usage: hyperfart-mcp [--version] [--help]'
     status = 2
  end if
  call c_exit(int(status, c_int))

contains

  subroutine get_argument(index, value, ok)
    integer, intent(in) :: index
    character(len=:), allocatable, intent(out) :: value
    logical, intent(out) :: ok
    integer :: length

    ok = .true.
    call get_command_argument(index, length=length)
    allocate(character(len=max(length, 0)) :: value)
    if (length > 0) call get_command_argument(index, value=value)
  end subroutine get_argument

  subroutine print_help()
    write(output_unit, '(A)') 'Usage: hyperfart-mcp [--version] [--help]'
    write(output_unit, '(A)') &
         'Stateless MCP 2026-07-28 stdio server for hyperfart metric discovery, ' // &
         'summarize and compare export artifacts, benchmark runs, and schema discovery.'
    write(output_unit, '(A)') ''
    write(output_unit, '(A)') 'Options:'
    write(output_unit, '(A)') '  --version  print version and exit'
    write(output_unit, '(A)') '  --help     print this usage and exit'
    write(output_unit, '(A)') ''
    write(output_unit, '(A)') &
         'With no arguments, read newline-delimited JSON-RPC 2.0 requests from stdin'
    write(output_unit, '(A)') &
         'and write responses to stdout. Protocol messages go to stdout only;'
    write(output_unit, '(A)') 'diagnostics go to stderr. EOF on stdin exits 0.'
    flush(output_unit)
  end subroutine print_help

  subroutine run_server()
    character(len=4096) :: chunk
    character(len=:), allocatable :: line
    integer :: ios, n

    do
       line = ''
       do
          chunk = ''
          n = 0
          read(input_unit, '(A)', advance='no', size=n, iostat=ios) chunk
          if (n > 0) line = line // chunk(1:n)
          if (ios == iostat_eor) then
             exit
          else if (ios == iostat_end) then
             ! Process any final unterminated record at EOF.
             if (len(line) == 0) return
             exit
          else if (ios /= 0) then
             write(error_unit, '(A)') 'error: failed to read stdin'
             return
          end if
       end do
       if (len(line) > 0) then
          if (line(len(line):len(line)) == achar(13)) then
             line = line(1:len(line) - 1)
          end if
       end if
       if (is_blank(line)) then
          ! A blank final record at EOF ends the server cleanly.
          if (ios == iostat_end) return
          cycle
       end if
       call handle_line(line)
       if (ios == iostat_end) return
    end do
  end subroutine run_server

  logical function is_blank(text) result(blank)
    character(len=*), intent(in) :: text
    integer :: i, code

    blank = .true.
    do i = 1, len(text)
       code = iachar(text(i:i))
       if (code /= 32 .and. code /= 9 .and. code /= 13) then
          blank = .false.
          return
       end if
    end do
  end function is_blank

  subroutine handle_line(line)
    character(len=*), intent(in) :: line
    type(json_document) :: doc
    character(len=:), allocatable :: message
    character(len=:), allocatable :: id_json
    character(len=:), allocatable :: safe_id
    character(len=:), allocatable :: method
    character(len=:), allocatable :: requested
    character(len=:), allocatable :: data_json
    character(len=:), allocatable :: structured
    character(len=:), allocatable :: name
    character(len=:), allocatable :: uri
    character(len=:), allocatable :: tool_message
    character(len=:), allocatable :: first_key
    integer :: root_idx, rpc_idx, method_idx, params_idx, name_idx, args_idx, uri_idx
    integer :: code
    logical :: ok
    logical :: has_id
    logical :: id_valid
    logical :: has_requested
    logical :: has_data
    logical :: found

    call json_parse(line, doc, ok, message)
    if (.not. ok) then
       call send_error_code('null', -32700, 'Parse error', '', .false.)
       return
    end if
    root_idx = doc%root
    if (doc%nodes(root_idx)%kind /= json_object) then
       call send_error_code('null', -32600, 'Invalid Request', '', .false.)
       return
    end if
    call get_request_id(doc, root_idx, has_id, id_valid, id_json)
    safe_id = 'null'
    if (id_valid) safe_id = id_json
    rpc_idx = json_object_index(doc, root_idx, 'jsonrpc')
    if (rpc_idx == 0) then
       call send_error_code(safe_id, -32600, 'Invalid Request: jsonrpc must be "2.0"', '', .false.)
       return
    end if
    if (doc%nodes(rpc_idx)%kind /= json_string) then
       call send_error_code(safe_id, -32600, 'Invalid Request: jsonrpc must be "2.0"', '', .false.)
       return
    end if
    if (doc%nodes(rpc_idx)%text /= '2.0') then
       call send_error_code(safe_id, -32600, 'Invalid Request: jsonrpc must be "2.0"', '', .false.)
       return
    end if
    method_idx = json_object_index(doc, root_idx, 'method')
    if (method_idx == 0) then
       call send_error_code(safe_id, -32600, 'Invalid Request: method string required', '', .false.)
       return
    end if
    if (doc%nodes(method_idx)%kind /= json_string) then
       call send_error_code(safe_id, -32600, 'Invalid Request: method string required', '', .false.)
       return
    end if
    method = doc%nodes(method_idx)%text
    if (.not. has_id) then
       call send_error_code('null', -32601, 'Method not found: ' // method, '', .false.)
       return
    end if
    if (.not. id_valid) then
       call send_error_code('null', -32600, 'Invalid Request: id must be a string or number', '', .false.)
       return
    end if
    params_idx = json_object_index(doc, root_idx, 'params')
    if (method == 'initialize') then
       call initialize_requested(doc, params_idx, has_requested, requested)
       data_json = supported_versions_data(requested, has_requested)
       if (has_requested) then
          message = 'Unsupported protocol version: ' // requested
       else
          message = 'Unsupported protocol version'
       end if
       call send_error_code(id_json, -32022, message, data_json, .true.)
       return
    end if
    select case (method)
    case ('server/discover', 'tools/list', 'tools/call', 'resources/list', &
         'resources/templates/list', 'resources/read')
       continue
    case default
       call send_error_code(id_json, -32601, 'Method not found: ' // method, '', .false.)
       return
    end select
    if (params_idx == 0) then
       call send_error_code(id_json, -32602, 'Invalid params: params object required', '', .false.)
       return
    end if
    if (doc%nodes(params_idx)%kind /= json_object) then
       call send_error_code(id_json, -32602, 'Invalid params: params must be an object', '', .false.)
       return
    end if
    call validate_request_meta(doc, params_idx, code, message, data_json, has_data, ok)
    if (.not. ok) then
       call send_error_code(id_json, code, message, data_json, has_data)
       return
    end if
    select case (method)
    case ('server/discover')
       call send_success(id_json, discover_result())
    case ('tools/list')
       call send_success(id_json, tools_list_result())
    case ('resources/list')
       call send_success(id_json, resources_list_result())
    case ('resources/templates/list')
       call send_success(id_json, '{"resourceTemplates":[],"resultType":"complete"}')
    case ('resources/read')
       uri_idx = json_object_index(doc, params_idx, 'uri')
       if (uri_idx == 0) then
          call send_error_code(id_json, -32602, 'Invalid params: uri string required', '', .false.)
          return
       end if
       if (doc%nodes(uri_idx)%kind /= json_string) then
          call send_error_code(id_json, -32602, 'Invalid params: uri string required', '', .false.)
          return
       end if
       uri = doc%nodes(uri_idx)%text
       if (uri == 'hyperfart://schema/export-json/v2' .or. &
           uri == 'hyperfart://schema/plot-summary/v1' .or. &
           uri == 'hyperfart://schema/mcp-benchmark-result/v1') then
          call resource_read_result(uri, structured, found)
          call send_success(id_json, structured)
          return
       end if
       if (uri == mcp_benchmark_result_uri) then
          call send_error_code(id_json, -32602, &
               'Invalid params: ' // mcp_benchmark_embedded_only_message, &
               '', .false.)
          return
       end if
       if (is_result_uri_candidate(uri)) then
          call resource_read_artifact(uri, structured, found, tool_message)
          if (.not. found) then
             call send_error_code(id_json, -32602, &
                  'Invalid params: ' // tool_message, '', .false.)
             return
          end if
          call send_success(id_json, structured)
          return
       end if
       call send_error_code(id_json, -32602, &
            "Invalid params: unknown resource URI '" // uri // "'", '', .false.)
    case ('tools/call')
       name_idx = json_object_index(doc, params_idx, 'name')
       if (name_idx == 0) then
          call send_error_code(id_json, -32602, 'Invalid params: name string required', '', .false.)
          return
       end if
       if (doc%nodes(name_idx)%kind /= json_string) then
          call send_error_code(id_json, -32602, 'Invalid params: name string required', '', .false.)
          return
       end if
       name = doc%nodes(name_idx)%text
       args_idx = json_object_index(doc, params_idx, 'arguments')
       if (args_idx > 0) then
          if (doc%nodes(args_idx)%kind /= json_object) then
             call send_error_code(id_json, -32602, &
                  'Invalid params: arguments must be an object', '', .false.)
             return
          end if
       end if
       if (name == 'list_metrics') then
          if (args_idx > 0) then
             if (json_child_count(doc, args_idx) > 0) then
                first_key = doc%nodes(doc%nodes(args_idx)%first_child)%key
                tool_message = "list_metrics accepts no arguments; unexpected argument '" // &
                     trim(first_key) // "'"
                structured = '{"error":{"code":"invalid_arguments","message":' // &
                     json_quote(tool_message) // '}}'
                call send_success(id_json, tool_result(structured, .true.))
                return
             end if
          end if
          structured = list_metrics_json()
          call send_success(id_json, tool_result(structured, .false.))
       else if (name == 'summarize' .or. name == 'compare') then
          call call_plot_tool(doc, args_idx, name, id_json)
       else if (name == 'benchmark') then
          call benchmark_tool_result(doc, args_idx, structured)
          call send_success(id_json, structured)
       else
          call send_error_code(id_json, -32602, &
               "Invalid params: unknown tool '" // name // "'", '', .false.)
       end if
    end select
  end subroutine handle_line

  subroutine call_plot_tool(doc, args_idx, tool_name, id_json)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: args_idx
    character(len=*), intent(in) :: tool_name
    character(len=*), intent(in) :: id_json
    type(mcp_path_t), allocatable :: paths(:)
    character(len=:), allocatable :: key_name, metric, artifact
    character(len=:), allocatable :: err_code, err_message, uri, result_text
    integer :: files_idx, metric_idx, child, index, count, item
    logical :: has_metric

    if (args_idx == 0) then
       call send_tool_error(id_json, 'invalid_arguments', &
            "missing required argument 'files'")
       return
    end if
    child = doc%nodes(args_idx)%first_child
    do while (child /= 0)
       key_name = doc%nodes(child)%key
       if (key_name /= 'files' .and. key_name /= 'metric') then
          call send_tool_error(id_json, 'invalid_arguments', &
               "unknown argument '" // trim(key_name) // "'")
          return
       end if
       child = doc%nodes(child)%next_sibling
    end do
    files_idx = json_object_index(doc, args_idx, 'files')
    if (files_idx == 0) then
       call send_tool_error(id_json, 'invalid_arguments', &
            "missing required argument 'files'")
       return
    end if
    if (doc%nodes(files_idx)%kind /= json_array) then
       call send_tool_error(id_json, 'invalid_arguments', &
            "argument 'files' must be an array")
       return
    end if
    count = json_child_count(doc, files_idx)
    if (tool_name == 'compare') then
       if (count < 2) then
          call send_tool_error(id_json, 'invalid_arguments', &
               "argument 'files' must contain at least two files")
          return
       end if
    else if (count == 0) then
       call send_tool_error(id_json, 'invalid_arguments', &
            "argument 'files' must contain at least one file")
       return
    end if
    if (count > mcp_max_files) then
       call send_tool_error(id_json, 'invalid_arguments', &
            "argument 'files' must contain at most 16 files")
       return
    end if
    allocate(paths(count))
    child = doc%nodes(files_idx)%first_child
    index = 0
    do while (child /= 0)
       index = index + 1
       if (doc%nodes(child)%kind /= json_string) then
          call send_tool_error(id_json, 'invalid_arguments', &
               "argument 'files[" // int_to_text(index) // &
               "]' must be a non-empty string")
          return
       end if
       if (len(doc%nodes(child)%text) == 0) then
          call send_tool_error(id_json, 'invalid_arguments', &
               "argument 'files[" // int_to_text(index) // &
               "]' must be a non-empty string")
          return
       end if
       item = index
       paths(item)%text = doc%nodes(child)%text
       child = doc%nodes(child)%next_sibling
    end do
    metric = ''
    has_metric = .false.
    metric_idx = json_object_index(doc, args_idx, 'metric')
    if (metric_idx > 0) then
       if (doc%nodes(metric_idx)%kind /= json_string) then
          call send_tool_error(id_json, 'invalid_arguments', &
               "argument 'metric' must be a non-empty string")
          return
       end if
       if (len(doc%nodes(metric_idx)%text) == 0) then
          call send_tool_error(id_json, 'invalid_arguments', &
               "argument 'metric' must be a non-empty string")
          return
       end if
       metric = doc%nodes(metric_idx)%text
       has_metric = .true.
    end if
    call mcp_plot_artifact(tool_name, paths, metric, has_metric, artifact, &
         err_code, err_message)
    if (len(err_code) > 0) then
       call send_tool_error(id_json, err_code, err_message)
       return
    end if
    uri = mcp_build_result_uri(tool_name, paths, metric, has_metric)
    result_text = '{"content":[{"type":"resource","resource":{' // &
         '"uri":' // json_quote(uri) // ',"mimeType":"application/json",' // &
         '"text":' // json_quote(artifact) // '}}],"structuredContent":' // &
         artifact // ',"isError":false,"resultType":"complete"}'
    call send_success(id_json, result_text)
  end subroutine call_plot_tool

  subroutine send_tool_error(id_json, code, message_text)
    character(len=*), intent(in) :: id_json, code, message_text
    character(len=:), allocatable :: structured

    structured = '{"error":{"code":' // json_quote(code) // &
         ',"message":' // json_quote(message_text) // '}}'
    call send_success(id_json, tool_result(structured, .true.))
  end subroutine send_tool_error

  logical function is_result_uri_candidate(uri) result(candidate)
    character(len=*), intent(in) :: uri
    character(len=*), parameter :: prefix = 'hyperfart://result'

    candidate = .false.
    if (len(uri) >= len(prefix)) then
       candidate = uri(1:len(prefix)) == prefix
    end if
  end function is_result_uri_candidate

  subroutine resource_read_artifact(uri, result_text, ok, errmsg)
    character(len=*), intent(in) :: uri
    character(len=:), allocatable, intent(out) :: result_text
    logical, intent(out) :: ok
    character(len=:), allocatable, intent(out) :: errmsg
    type(mcp_path_t), allocatable :: paths(:)
    character(len=:), allocatable :: tool, metric, artifact
    character(len=:), allocatable :: err_code, err_message
    logical :: has_metric

    result_text = ''
    errmsg = ''
    call mcp_parse_result_uri(uri, tool, paths, metric, has_metric, ok, &
         errmsg)
    if (.not. ok) return
    call mcp_plot_artifact(tool, paths, metric, has_metric, artifact, &
         err_code, err_message)
    if (len(err_code) > 0) then
       ok = .false.
       errmsg = 'result artifact recomputation failed (' // trim(err_code) // &
            '): ' // err_message
       return
    end if
    result_text = '{"contents":[{"uri":' // json_quote(uri) // &
         ',"mimeType":"application/json","text":' // &
         json_quote(artifact) // '}],"resultType":"complete"}'
    ok = .true.
  end subroutine resource_read_artifact

  subroutine get_request_id(doc, root_idx, has_id, id_valid, id_json)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: root_idx
    logical, intent(out) :: has_id
    logical, intent(out) :: id_valid
    character(len=:), allocatable, intent(out) :: id_json
    integer :: idx

    idx = json_object_index(doc, root_idx, 'id')
    has_id = idx > 0
    id_valid = .false.
    id_json = 'null'
    if (.not. has_id) return
    if (doc%nodes(idx)%kind == json_string) then
       id_valid = .true.
       id_json = json_quote(doc%nodes(idx)%text)
    else if (doc%nodes(idx)%kind == json_number) then
       id_valid = .true.
       id_json = doc%nodes(idx)%text
    end if
  end subroutine get_request_id

  subroutine initialize_requested(doc, params_idx, found, requested)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: params_idx
    logical, intent(out) :: found
    character(len=:), allocatable, intent(out) :: requested
    integer :: idx, meta_idx

    found = .false.
    requested = ''
    if (params_idx == 0) return
    if (doc%nodes(params_idx)%kind /= json_object) return
    idx = json_object_index(doc, params_idx, 'protocolVersion')
    if (idx > 0) then
       if (doc%nodes(idx)%kind == json_string) then
          found = .true.
          requested = doc%nodes(idx)%text
          return
       end if
    end if
    meta_idx = json_object_index(doc, params_idx, '_meta')
    if (meta_idx == 0) return
    if (doc%nodes(meta_idx)%kind /= json_object) return
    idx = json_object_index(doc, meta_idx, 'io.modelcontextprotocol/protocolVersion')
    if (idx > 0) then
       if (doc%nodes(idx)%kind == json_string) then
          found = .true.
          requested = doc%nodes(idx)%text
       end if
    end if
  end subroutine initialize_requested

  function supported_versions_data(requested, has_requested) result(data_json)
    character(len=*), intent(in) :: requested
    logical, intent(in) :: has_requested
    character(len=:), allocatable :: data_json

    data_json = '{"supported":["2026-07-28"]'
    if (has_requested) then
       data_json = data_json // ',"requested":' // json_quote(requested)
    end if
    data_json = data_json // '}'
  end function supported_versions_data

  subroutine validate_request_meta(doc, params_idx, code, message, data_json, has_data, ok)
    type(json_document), intent(in) :: doc
    integer, intent(in) :: params_idx
    integer, intent(out) :: code
    character(len=:), allocatable, intent(out) :: message
    character(len=:), allocatable, intent(out) :: data_json
    logical, intent(out) :: has_data
    logical, intent(out) :: ok
    character(len=:), allocatable :: version
    character(len=:), allocatable :: log_level
    integer :: meta_idx, idx, client_idx, name_idx, version_idx

    code = 0
    message = ''
    data_json = ''
    has_data = .false.
    ok = .false.
    meta_idx = json_object_index(doc, params_idx, '_meta')
    if (meta_idx == 0) then
       code = -32602
       message = 'Invalid params: _meta object required'
       return
    end if
    if (doc%nodes(meta_idx)%kind /= json_object) then
       code = -32602
       message = 'Invalid params: _meta must be an object'
       return
    end if
    idx = json_object_index(doc, meta_idx, 'io.modelcontextprotocol/protocolVersion')
    if (idx == 0) then
       code = -32022
       message = 'Unsupported protocol version'
       data_json = supported_versions_data('', .false.)
       has_data = .true.
       return
    end if
    if (doc%nodes(idx)%kind /= json_string) then
       code = -32602
       message = 'Invalid params: protocolVersion must be a string'
       return
    end if
    version = doc%nodes(idx)%text
    if (version /= '2026-07-28') then
       code = -32022
       message = 'Unsupported protocol version: ' // version
       data_json = supported_versions_data(version, .true.)
       has_data = .true.
       return
    end if
    idx = json_object_index(doc, meta_idx, 'io.modelcontextprotocol/clientInfo')
    if (idx == 0) then
       code = -32602
       message = 'Invalid params: clientInfo object required'
       return
    end if
    if (doc%nodes(idx)%kind /= json_object) then
       code = -32602
       message = 'Invalid params: clientInfo must be an object'
       return
    end if
    client_idx = idx
    name_idx = json_object_index(doc, client_idx, 'name')
    version_idx = json_object_index(doc, client_idx, 'version')
    if (name_idx == 0 .or. version_idx == 0) then
       code = -32602
       message = 'Invalid params: clientInfo requires name and version strings'
       return
    end if
    if (doc%nodes(name_idx)%kind /= json_string .or. &
         doc%nodes(version_idx)%kind /= json_string) then
       code = -32602
       message = 'Invalid params: clientInfo requires name and version strings'
       return
    end if
    idx = json_object_index(doc, meta_idx, 'io.modelcontextprotocol/clientCapabilities')
    if (idx == 0) then
       code = -32602
       message = 'Invalid params: clientCapabilities object required'
       return
    end if
    if (doc%nodes(idx)%kind /= json_object) then
       code = -32602
       message = 'Invalid params: clientCapabilities must be an object'
       return
    end if
    idx = json_object_index(doc, meta_idx, 'io.modelcontextprotocol/logLevel')
    if (idx > 0) then
       if (doc%nodes(idx)%kind /= json_string) then
          code = -32602
          message = 'Invalid params: logLevel must be a string'
          return
       end if
       log_level = doc%nodes(idx)%text
       select case (log_level)
       case ('debug', 'info', 'notice', 'warning', 'error', 'critical', &
            'alert', 'emergency')
          continue
       case default
          code = -32602
          message = 'Invalid params: unsupported logLevel'
          return
       end select
    end if
    ok = .true.
  end subroutine validate_request_meta

  subroutine send_success(id_json, result_json)
    character(len=*), intent(in) :: id_json
    character(len=*), intent(in) :: result_json

    call send_raw('{"jsonrpc":"2.0","id":' // id_json // ',"result":' // &
         result_json // '}')
  end subroutine send_success

  subroutine send_error_code(id_json, code, message, data_json, has_data)
    character(len=*), intent(in) :: id_json
    integer, intent(in) :: code
    character(len=*), intent(in) :: message
    character(len=*), intent(in) :: data_json
    logical, intent(in) :: has_data
    character(len=:), allocatable :: text

    text = '{"jsonrpc":"2.0","id":' // id_json // ',"error":{"code":' // &
         int_to_text(code) // ',"message":' // json_quote(message)
    if (has_data) text = text // ',"data":' // data_json
    text = text // '}}'
    call send_raw(text)
  end subroutine send_error_code

  subroutine send_raw(text)
    character(len=*), intent(in) :: text

    write(output_unit, '(A)') text
    flush(output_unit)
  end subroutine send_raw

  function int_to_text(value) result(text)
    integer, intent(in) :: value
    character(len=:), allocatable :: text

    character(len=32) :: buffer
    write(buffer, '(I0)') value
    text = trim(buffer)
  end function int_to_text

  function discover_result() result(text)
    character(len=:), allocatable :: text

    text = '{"supportedVersions":["2026-07-28"],' // &
         '"capabilities":{"tools":{},"resources":{}},' // &
         '"instructions":"Stateless MCP 2026-07-28 server for hyperfart ' // &
         'metric and schema discovery, summarize and compare export ' // &
         'artifacts, and benchmark runs.",' // &
         '"resultType":"complete",' // &
         '"_meta":{"io.modelcontextprotocol/serverInfo":' // &
         '{"name":"hyperfart-mcp","version":"0.1.0"}}}'
  end function discover_result

  function tools_list_result() result(text)
    character(len=:), allocatable :: text
    character(len=:), allocatable :: output_schema

    output_schema = plot_summary_output_schema_json()
    text = '{"tools":[' // &
         list_metrics_tool_json() // ',' // &
         plot_tool_json('summarize', 'Summarize export JSON', &
         'Parse one or more hyperfart or hyperfine schema-2 export JSON ' // &
         'files and return a deterministic hyperfart-plot-summary/v1 ' // &
         'artifact without a comparison block.', 1, output_schema) // ',' // &
         plot_tool_json('compare', 'Compare export JSON', &
         'Parse two or more schema-2 export JSON files with matching ' // &
         'metrics and command lists and return a deterministic ' // &
         'hyperfart-plot-summary/v1 artifact with a comparison block.', &
         2, output_schema) // ',' // &
         benchmark_tool_json() // &
         '],"resultType":"complete"}'
  end function tools_list_result

  function list_metrics_tool_json() result(text)
    character(len=:), allocatable :: text

    text = '{"name":"list_metrics","title":"List metrics",' // &
         '"description":"Return the 10 hyperfart metrics in canonical order ' // &
         'with name, label, unit, and kind.",' // &
         '"inputSchema":{"type":"object","properties":{},' // &
         '"additionalProperties":false},' // &
         '"outputSchema":{"type":"object","required":["metrics"],' // &
         '"additionalProperties":false,"properties":{"metrics":{' // &
         '"type":"array","items":{"type":"object",' // &
         '"required":["name","label","unit","kind"],' // &
         '"additionalProperties":false,"properties":{' // &
         '"name":{"type":"string"},"label":{"type":"string"},' // &
         '"unit":{"type":"string"},' // &
         '"kind":{"type":"string","enum":["time","memory","counter"]}}}}}},' // &
         '"annotations":{"title":"List metrics","readOnlyHint":true,' // &
         '"destructiveHint":false,"idempotentHint":true,' // &
         '"openWorldHint":false}}'
  end function list_metrics_tool_json

  function plot_tool_json(name, title, description, min_items, &
       output_schema) result(text)
    character(len=*), intent(in) :: name, title, description, output_schema
    integer, intent(in) :: min_items
    character(len=:), allocatable :: text

    text = '{"name":' // json_quote(name) // ',"title":' // &
         json_quote(title) // ',"description":' // &
         json_quote(description) // ',"inputSchema":{' // &
         '"type":"object","additionalProperties":false,' // &
         '"required":["files"],"properties":{' // &
         '"files":{"type":"array","minItems":' // &
         int_to_text(min_items) // ',"maxItems":16,"items":{' // &
         '"type":"string","minLength":1}},' // &
         '"metric":{"type":"string","minLength":1}}},' // &
         '"outputSchema":' // output_schema // ',' // &
         '"annotations":{"readOnlyHint":true,"destructiveHint":false,' // &
         '"idempotentHint":true,"openWorldHint":false}}'
  end function plot_tool_json

  function plot_summary_output_schema_json() result(text)
    character(len=:), allocatable :: text
    character(len=:), allocatable :: schema_text, message
    type(json_document) :: doc
    logical :: ok

    schema_text = plot_summary_schema_text()
    call json_parse(schema_text, doc, ok, message)
    if (.not. ok) error stop 'plot summary schema parse failed'
    text = json_compact(doc, doc%root)
  end function plot_summary_output_schema_json

  function list_metrics_json() result(text)
    character(len=:), allocatable :: text
    character(len=:), allocatable :: kind
    integer :: i

    text = '{"metrics":['
    do i = 1, metric_count
       if (i > 1) text = text // ','
       if (metric_is_time(i)) then
          kind = 'time'
       else if (metric_is_memory(i)) then
          kind = 'memory'
       else
          kind = 'counter'
       end if
       text = text // '{"name":' // json_quote(metric_name(i)) // &
            ',"label":' // json_quote(metric_label(i)) // &
            ',"unit":' // json_quote(metric_json_unit(i)) // &
            ',"kind":' // json_quote(kind) // '}'
    end do
    text = text // ']}'
  end function list_metrics_json

  function tool_result(structured_json, is_error) result(text)
    character(len=*), intent(in) :: structured_json
    logical, intent(in) :: is_error
    character(len=:), allocatable :: text
    character(len=:), allocatable :: flag

    if (is_error) then
       flag = 'true'
    else
       flag = 'false'
    end if
    text = '{"content":[{"type":"text","text":' // json_quote(structured_json) // &
         '}],"structuredContent":' // structured_json // &
         ',"isError":' // flag // ',"resultType":"complete"}'
  end function tool_result

  function resources_list_result() result(text)
    character(len=:), allocatable :: text
    character(len=:), allocatable :: export_text
    character(len=:), allocatable :: summary_text
    character(len=:), allocatable :: benchmark_text

    export_text = export_json_schema_text()
    summary_text = plot_summary_schema_text()
    benchmark_text = benchmark_result_schema_text()
    text = '{"resources":[' // &
         '{"uri":"hyperfart://schema/export-json/v2",' // &
         '"name":"export-json-schema-v2",' // &
         '"title":"Export JSON schema version 2",' // &
         '"description":"JSON Schema for hyperfart --export-json schema ' // &
         'version 2 output.",' // &
         '"mimeType":"application/json","size":' // &
         int_to_text(len(export_text)) // '},' // &
         '{"uri":"hyperfart://schema/plot-summary/v1",' // &
         '"name":"plot-summary-schema-v1",' // &
         '"title":"Plot summary JSON schema version 1",' // &
         '"description":"JSON Schema for hyperfart-plot --summary-json ' // &
         'schema hyperfart-plot-summary/v1 output.",' // &
         '"mimeType":"application/json","size":' // &
         int_to_text(len(summary_text)) // '},' // &
         '{"uri":"hyperfart://schema/mcp-benchmark-result/v1",' // &
         '"name":"mcp-benchmark-result-schema-v1",' // &
         '"title":"MCP benchmark result schema version 1",' // &
         '"description":"JSON Schema for hyperfart-mcp benchmark tool ' // &
         'structuredContent output.",' // &
         '"mimeType":"application/json","size":' // &
         int_to_text(len(benchmark_text)) // '}],' // &
         '"resultType":"complete"}'
  end function resources_list_result

  subroutine resource_read_result(uri, result_text, found)
    character(len=*), intent(in) :: uri
    character(len=:), allocatable, intent(out) :: result_text
    logical, intent(out) :: found
    character(len=:), allocatable :: document

    found = .true.
    if (uri == 'hyperfart://schema/export-json/v2') then
       document = export_json_schema_text()
    else if (uri == 'hyperfart://schema/plot-summary/v1') then
       document = plot_summary_schema_text()
    else if (uri == 'hyperfart://schema/mcp-benchmark-result/v1') then
       document = benchmark_result_schema_text()
    else
       found = .false.
       result_text = ''
       return
    end if
    result_text = '{"contents":[{"uri":' // json_quote(uri) // &
         ',"mimeType":"application/json","text":' // json_quote(document) // &
         '}],"resultType":"complete"}'
  end subroutine resource_read_result

  subroutine add_line(text, line)
    character(len=:), allocatable, intent(inout) :: text
    character(len=*), intent(in) :: line

    text = text // line // achar(10)
  end subroutine add_line

  function export_json_schema_text() result(text)
    character(len=:), allocatable :: text

    text = ''
    call add_line(text, '{')
    call add_line(text, '  "$schema": "https://json-schema.org/draft/2020-12/schema",')
    call add_line(text, '  "$id": "hyperfart://schema/export-json/v2",')
    call add_line(text, '  "title": "hyperfart --export-json schema version 2",')
    call add_line(text, '  "type": "object",')
    call add_line(text, '  "required": ["schema_version", "metadata", "primary_metric", "results"],')
    call add_line(text, '  "additionalProperties": false,')
    call add_line(text, '  "properties": {')
    call add_line(text, '    "schema_version": {"const": 2},')
    call add_line(text, '    "metadata": {')
    call add_line(text, '      "type": "object",')
    call add_line(text, '      "required": ["hyperfart_version", "start_time", "platform"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {')
    call add_line(text, '        "hyperfart_version": {"type": "string"},')
    call add_line(text, '        "start_time": {"type": "string"},')
    call add_line(text, '        "platform": {')
    call add_line(text, '          "type": "object",')
    call add_line(text, '          "required": ["os", "architecture"],')
    call add_line(text, '          "additionalProperties": false,')
    call add_line(text, '          "properties": {')
    call add_line(text, '            "os": {"type": "string"},')
    call add_line(text, '            "architecture": {"type": "string"}')
    call add_line(text, '          }')
    call add_line(text, '        }')
    call add_line(text, '      }')
    call add_line(text, '    },')
    call add_line(text, '    "primary_metric": {"type": "string"},')
    call add_line(text, '    "results": {')
    call add_line(text, '      "type": "array",')
    call add_line(text, '      "items": {')
    call add_line(text, '        "type": "object",')
    call add_line(text, '        "required": ["command", "measurements", "summary"],')
    call add_line(text, '        "additionalProperties": false,')
    call add_line(text, '        "properties": {')
    call add_line(text, '          "command": {"type": "string"},')
    call add_line(text, '          "name": {"type": "string"},')
    call add_line(text, '          "measurements": {')
    call add_line(text, '            "type": "array",')
    call add_line(text, '            "items": {')
    call add_line(text, '              "type": "object",')
    call add_line(text, '              "required": [')
    call add_line(text, '                "time_wall_clock", "time_cpu", "time_user",')
    call add_line(text, '                "time_system", "memory_peak_resident", "exit_code"')
    call add_line(text, '              ],')
    call add_line(text, '              "additionalProperties": false,')
    call add_line(text, '              "properties": {')
    call add_line(text, '                "time_wall_clock": {"$ref": "#/$defs/time_value"},')
    call add_line(text, '                "time_cpu": {"$ref": "#/$defs/time_value"},')
    call add_line(text, '                "time_user": {"$ref": "#/$defs/time_value"},')
    call add_line(text, '                "time_system": {"$ref": "#/$defs/time_value"},')
    call add_line(text, '                "memory_peak_resident": {"$ref": "#/$defs/memory_value"},')
    call add_line(text, '                "cpu_cycles": {"$ref": "#/$defs/counter_value"},')
    call add_line(text, '                "instructions": {"$ref": "#/$defs/counter_value"},')
    call add_line(text, '                "cache_references": {"$ref": "#/$defs/counter_value"},')
    call add_line(text, '                "cache_misses": {"$ref": "#/$defs/counter_value"},')
    call add_line(text, '                "branch_misses": {"$ref": "#/$defs/counter_value"},')
    call add_line(text, '                "exit_code": {"type": "integer", "minimum": 0}')
    call add_line(text, '              }')
    call add_line(text, '            }')
    call add_line(text, '          },')
    call add_line(text, '          "parameters": {')
    call add_line(text, '            "type": "object",')
    call add_line(text, '            "additionalProperties": {')
    call add_line(text, '              "type": "object",')
    call add_line(text, '              "required": ["value"],')
    call add_line(text, '              "additionalProperties": false,')
    call add_line(text, '              "properties": {"value": {"type": "string"}}')
    call add_line(text, '            }')
    call add_line(text, '          },')
    call add_line(text, '          "environment": {')
    call add_line(text, '            "type": "object",')
    call add_line(text, '            "additionalProperties": {"type": "string"}')
    call add_line(text, '          },')
    call add_line(text, '          "summary": {')
    call add_line(text, '            "type": "object",')
    call add_line(text, '            "additionalProperties": false,')
    call add_line(text, '            "properties": {')
    call add_line(text, '              "branch_misses": {"$ref": "#/$defs/counter_summary"},')
    call add_line(text, '              "cache_misses": {"$ref": "#/$defs/counter_summary"},')
    call add_line(text, '              "cache_references": {"$ref": "#/$defs/counter_summary"},')
    call add_line(text, '              "cpu_cycles": {"$ref": "#/$defs/counter_summary"},')
    call add_line(text, '              "instructions": {"$ref": "#/$defs/counter_summary"},')
    call add_line(text, '              "memory_peak_resident": {"$ref": "#/$defs/memory_summary"},')
    call add_line(text, '              "time_cpu": {"$ref": "#/$defs/time_summary"},')
    call add_line(text, '              "time_system": {"$ref": "#/$defs/time_summary"},')
    call add_line(text, '              "time_user": {"$ref": "#/$defs/time_summary"},')
    call add_line(text, '              "time_wall_clock": {"$ref": "#/$defs/time_summary"}')
    call add_line(text, '            }')
    call add_line(text, '          }')
    call add_line(text, '        }')
    call add_line(text, '      }')
    call add_line(text, '    }')
    call add_line(text, '  },')
    call add_line(text, '  "$defs": {')
    call add_line(text, '    "time_value": {"type": "object", "required": ["value", "unit"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"value": {"type": "number"}, "unit": {"const": "second"}}},')
    call add_line(text, '    "memory_value": {"type": "object", "required": ["value", "unit"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"value": {"type": "number"}, "unit": {"const": "byte"}}},')
    call add_line(text, '    "counter_value": {"type": "object", "required": ["value"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"value": {"type": "integer"}}},')
    call add_line(text, '    "time_summary": {"type": "object", "required":')
    call add_line(text, '      ["unit", "count", "mean", "stddev", "median", "min", "max"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"unit": {"const": "second"},')
    call add_line(text, '      "count": {"type": "integer", "minimum": 1},')
    call add_line(text, '      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},')
    call add_line(text, '      "median": {"type": "number"}, "min": {"type": "number"},')
    call add_line(text, '      "max": {"type": "number"}}},')
    call add_line(text, '    "memory_summary": {"type": "object", "required":')
    call add_line(text, '      ["unit", "count", "mean", "stddev", "median", "min", "max"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"unit": {"const": "byte"},')
    call add_line(text, '      "count": {"type": "integer", "minimum": 1},')
    call add_line(text, '      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},')
    call add_line(text, '      "median": {"type": "number"}, "min": {"type": "number"},')
    call add_line(text, '      "max": {"type": "number"}}},')
    call add_line(text, '    "counter_summary": {"type": "object", "required":')
    call add_line(text, '      ["count", "mean", "stddev", "median", "min", "max"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {"count": {"type": "integer", "minimum": 1},')
    call add_line(text, '      "mean": {"type": "number"}, "stddev": {"type": ["number", "null"]},')
    call add_line(text, '      "median": {"type": "number"}, "min": {"type": "number"},')
    call add_line(text, '      "max": {"type": "number"}}}')
    call add_line(text, '  }')
    call add_line(text, '}')
    text = text(1:len(text) - 1)
  end function export_json_schema_text

  function plot_summary_schema_text() result(text)
    character(len=:), allocatable :: text

    text = ''
    call add_line(text, '{')
    call add_line(text, '  "$schema": "https://json-schema.org/draft/2020-12/schema",')
    call add_line(text, '  "$id": "hyperfart://schema/plot-summary/v1",')
    call add_line(text, '  "title": "hyperfart-plot --summary-json schema hyperfart-plot-summary/v1",')
    call add_line(text, '  "type": "object",')
    call add_line(text, '  "required": ["schema", "tool", "tool_version", "files"],')
    call add_line(text, '  "additionalProperties": false,')
    call add_line(text, '  "properties": {')
    call add_line(text, '    "schema": {"const": "hyperfart-plot-summary/v1"},')
    call add_line(text, '    "tool": {"const": "hyperfart-plot"},')
    call add_line(text, '    "tool_version": {"const": "0.1.0"},')
    call add_line(text, '    "files": {"type": "array", "items": {"$ref": "#/$defs/file"}},')
    call add_line(text, '    "comparison": {')
    call add_line(text, '      "type": "object",')
    call add_line(text, '      "required": ["metric", "metric_label", "commands", "files"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {')
    call add_line(text, '        "metric": {"type": "string"},')
    call add_line(text, '        "metric_label": {"type": "string"},')
    call add_line(text, '        "commands": {"type": "array", "items": {"type": "string"}},')
    call add_line(text, '        "files": {')
    call add_line(text, '          "type": "array",')
    call add_line(text, '          "items": {')
    call add_line(text, '            "type": "object",')
    call add_line(text, '            "required": ["path", "label", "means"],')
    call add_line(text, '            "additionalProperties": false,')
    call add_line(text, '            "properties": {')
    call add_line(text, '              "path": {"type": "string"},')
    call add_line(text, '              "label": {"type": "string"},')
    call add_line(text, '              "means": {"type": "array", "items": {"type": "number"}}')
    call add_line(text, '            }')
    call add_line(text, '          }')
    call add_line(text, '        }')
    call add_line(text, '      }')
    call add_line(text, '    },')
    call add_line(text, '    "parametrized": {')
    call add_line(text, '      "type": "object",')
    call add_line(text, '      "required": ["metric", "metric_label", "parameter_name", "files"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {')
    call add_line(text, '        "metric": {"type": "string"},')
    call add_line(text, '        "metric_label": {"type": "string"},')
    call add_line(text, '        "parameter_name": {"type": "string"},')
    call add_line(text, '        "files": {')
    call add_line(text, '          "type": "array",')
    call add_line(text, '          "items": {')
    call add_line(text, '            "type": "object",')
    call add_line(text, '            "required": ["path", "label", "points"],')
    call add_line(text, '            "additionalProperties": false,')
    call add_line(text, '            "properties": {')
    call add_line(text, '              "path": {"type": "string"},')
    call add_line(text, '              "label": {"type": "string"},')
    call add_line(text, '              "points": {')
    call add_line(text, '                "type": "array",')
    call add_line(text, '                "items": {')
    call add_line(text, '                  "type": "object",')
    call add_line(text, '                  "required": ["display_name", "parameter", "mean", "stddev"],')
    call add_line(text, '                  "additionalProperties": false,')
    call add_line(text, '                  "properties": {')
    call add_line(text, '                    "display_name": {"type": "string"},')
    call add_line(text, '                    "parameter": {"type": "number"},')
    call add_line(text, '                    "mean": {"type": "number"},')
    call add_line(text, '                    "stddev": {"type": "number"}')
    call add_line(text, '                  }')
    call add_line(text, '                }')
    call add_line(text, '              }')
    call add_line(text, '            }')
    call add_line(text, '          }')
    call add_line(text, '        }')
    call add_line(text, '      }')
    call add_line(text, '    }')
    call add_line(text, '  },')
    call add_line(text, '  "$defs": {')
    call add_line(text, '    "file": {')
    call add_line(text, '      "type": "object",')
    call add_line(text, '      "required": ["path", "schema_version", "version_provider",')
    call add_line(text, '        "version", "metric", "metric_label", "commands"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {')
    call add_line(text, '        "path": {"type": "string"},')
    call add_line(text, '        "schema_version": {"type": "integer"},')
    call add_line(text, '        "version_provider": {"type": "string"},')
    call add_line(text, '        "version": {"type": "string"},')
    call add_line(text, '        "metric": {"type": "string"},')
    call add_line(text, '        "metric_label": {"type": "string"},')
    call add_line(text, '        "commands": {"type": "array", "items": {"$ref": "#/$defs/command"}}')
    call add_line(text, '      }')
    call add_line(text, '    },')
    call add_line(text, '    "command": {')
    call add_line(text, '      "type": "object",')
    call add_line(text, '      "required": ["index", "display_name", "count", "mean", "stddev",')
    call add_line(text, '        "median", "min", "max", "ci95_lower", "ci95_upper",')
    call add_line(text, '        "outliers", "percentiles", "welch", "cohens_d"],')
    call add_line(text, '      "additionalProperties": false,')
    call add_line(text, '      "properties": {')
    call add_line(text, '        "index": {"type": "integer"},')
    call add_line(text, '        "display_name": {"type": "string"},')
    call add_line(text, '        "count": {"type": "integer"},')
    call add_line(text, '        "mean": {"type": "number"},')
    call add_line(text, '        "stddev": {"type": "number"},')
    call add_line(text, '        "median": {"type": "number"},')
    call add_line(text, '        "min": {"type": "number"},')
    call add_line(text, '        "max": {"type": "number"},')
    call add_line(text, '        "ci95_lower": {"type": ["number", "null"]},')
    call add_line(text, '        "ci95_upper": {"type": ["number", "null"]},')
    call add_line(text, '        "outliers": {"type": "integer"},')
    call add_line(text, '        "percentiles": {')
    call add_line(text, '          "type": "object",')
    call add_line(text, '          "required": ["p05", "p25", "p75", "p95", "iqr"],')
    call add_line(text, '          "additionalProperties": false,')
    call add_line(text, '          "properties": {')
    call add_line(text, '            "p05": {"type": "number"},')
    call add_line(text, '            "p25": {"type": "number"},')
    call add_line(text, '            "p75": {"type": "number"},')
    call add_line(text, '            "p95": {"type": "number"},')
    call add_line(text, '            "iqr": {"type": "number"}')
    call add_line(text, '          }')
    call add_line(text, '        },')
    call add_line(text, '        "welch": {"oneOf": [{"type": "null"}, {"type": "object",')
    call add_line(text, '          "required": ["t", "df", "p"], "additionalProperties": false,')
    call add_line(text, '          "properties": {"t": {"type": "number"}, "df": {"type": "number"},')
    call add_line(text, '          "p": {"type": "number"}}}]},')
    call add_line(text, '        "cohens_d": {"type": ["number", "null"]}')
    call add_line(text, '      }')
    call add_line(text, '    }')
    call add_line(text, '  }')
    call add_line(text, '}')
    text = text(1:len(text) - 1)
  end function plot_summary_schema_text

end program hyperfart_mcp
