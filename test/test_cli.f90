program test_cli
  use, intrinsic :: iso_fortran_env, only: int64, real64, output_unit, error_unit
  use tokenizer_mod, only: string_t
  use cli_mod, only: cli_options_t, parse_cli, parse_integer, usage_text, &
                     clamp_adjusted_time, failure_mode_raise, &
                     failure_mode_all_nonzero, failure_mode_codes
  use environment_mod, only: env_assignment_t
  use metrics_mod, only: metric_wall_clock, metric_cpu, metric_user, metric_system, &
                         metric_memory_peak_resident
  implicit none

  type(cli_options_t) :: opts
  type(string_t) :: empty_args(0)
  type(string_t), allocatable :: overflow_args(:)
  character(len=:), allocatable :: message
  character(len=16) :: index_text
  real(real64) :: adjusted
  integer :: status, value, ios
  integer :: failures, i

  failures = 0

  call parse_cli([arg('true')], opts, status, message)
  call check_int(status, 0, 'defaults: parse status 0')
  call check_int(opts%runs, 10, 'defaults: runs = 10')
  call check_int(opts%warmup, 0, 'defaults: warmup = 0')
  call check_false(opts%show_help, 'defaults: show_help false')
  call check_false(opts%show_version, 'defaults: show_version false')
  call check_false(allocated(opts%export_json), 'defaults: export_json absent')
  call check_false(allocated(opts%export_csv), 'defaults: export_csv absent')
  call check_false(allocated(opts%export_markdown), 'defaults: export_markdown absent')
  call check_false(opts%shell_mode, 'defaults: shell_mode false')
  call check_false(opts%shell_explicit, 'defaults: shell_explicit false')
  call check_false(allocated(opts%shell_argv), 'defaults: shell_argv absent')
  call check_int(size(opts%commands), 1, 'defaults: one command')
  call check_int(size(opts%prepares), 0, 'defaults: no prepare values')
  call check_false(allocated(opts%setup_value), 'defaults: setup_value absent')
  call check_false(allocated(opts%cleanup_value), 'defaults: cleanup_value absent')
  call check_int(size(opts%concludes), 0, 'defaults: no conclude values')
  call check_int(size(opts%env_values), 0, 'defaults: no env values')
  call check_int(opts%failure_mode, failure_mode_raise, 'defaults: failure mode raise')
  call check_false(allocated(opts%failure_codes), 'defaults: failure codes absent')
  call check_true(allocated(opts%metric_selection), 'defaults: metric selection allocated')
  call check_int(size(opts%metric_selection), 2, 'defaults: metric selection count 2')
  call check_int(opts%metric_selection(1)%metric, metric_wall_clock, 'defaults: first metric wall')
  call check_int(opts%metric_selection(2)%metric, metric_memory_peak_resident, &
                 'defaults: second metric memory')
  call check_false(opts%show_output, 'defaults: show_output false')
  call check_true(allocated(opts%command_names), 'defaults: command_names allocated')
  call check_int(size(opts%command_names), 0, 'defaults: no command names')
  call check_int(size(opts%commands(1)%parameters), 0, 'defaults: no parameters')
  call check_int(size(opts%commands(1)%env), 0, 'defaults: command env empty')
  call check_false(opts%commands(1)%has_setup, 'defaults: has_setup false')
  call check_false(opts%commands(1)%has_conclude, 'defaults: has_conclude false')
  call check_false(opts%commands(1)%has_cleanup, 'defaults: has_cleanup false')
  call check_char(opts%commands(1)%display_text, 'true', 'defaults: display text')
  call check_false(allocated(opts%commands(1)%name), 'defaults: command name absent')
  call check_char(opts%commands(1)%text, 'true', 'defaults: command text preserved')
  call check_int(size(opts%commands(1)%argv), 1, 'defaults: argv has one word')
  call check_char(opts%commands(1)%argv(1)%s, 'true', 'defaults: argv(1) = true')

  call parse_cli([arg('-r'), arg('5'), arg('true')], opts, status, message)
  call check_int(status, 0, '-r 5: parse status 0')
  call check_int(opts%runs, 5, '-r 5: runs = 5')

  call parse_cli([arg('--runs'), arg('3'), arg('true')], opts, status, message)
  call check_int(status, 0, '--runs 3: parse status 0')
  call check_int(opts%runs, 3, '--runs 3: runs = 3')

  call parse_cli([arg('-w'), arg('2'), arg('true')], opts, status, message)
  call check_int(status, 0, '-w 2: parse status 0')
  call check_int(opts%warmup, 2, '-w 2: warmup = 2')

  call parse_cli([arg('--warmup'), arg('4'), arg('true')], opts, status, message)
  call check_int(status, 0, '--warmup 4: parse status 0')
  call check_int(opts%warmup, 4, '--warmup 4: warmup = 4')

  call parse_cli([arg('-r'), arg('5'), arg('-w'), arg('1'), arg('sleep 0.05')], &
                 opts, status, message)
  call check_int(status, 0, 'combined flags: parse status 0')
  call check_int(opts%runs, 5, 'combined flags: runs = 5')
  call check_int(opts%warmup, 1, 'combined flags: warmup = 1')
  call check_char(opts%commands(1)%text, 'sleep 0.05', 'combined flags: original command text')
  call check_int(size(opts%commands(1)%argv), 2, 'combined flags: argv count = 2')
  call check_char(opts%commands(1)%argv(1)%s, 'sleep', 'combined flags: argv(1) = sleep')
  call check_char(opts%commands(1)%argv(2)%s, '0.05', 'combined flags: argv(2) = 0.05')

  call parse_cli([arg('sleep 0.05'), arg('echo "hi there"')], opts, status, message)
  call check_int(status, 0, 'two commands: parse status 0')
  call check_int(size(opts%commands), 2, 'two commands: count = 2')
  call check_char(opts%commands(1)%text, 'sleep 0.05', 'two commands: first text')
  call check_char(opts%commands(2)%text, 'echo "hi there"', 'two commands: second text')
  call check_int(size(opts%commands(2)%argv), 2, 'two commands: second argv count = 2')
  call check_char(opts%commands(2)%argv(2)%s, 'hi there', 'two commands: quoted argv word')

  call parse_cli([arg('--bogus'), arg('true')], opts, status, message)
  call check_int(status, 2, 'unknown long option exits 2')
  call check_true(len(message) > 0, 'unknown long option has message')

  call parse_cli([arg('-S'), arg('true')], opts, status, message)
  call check_int(status, 0, '-S: parse status 0')
  call check_true(opts%shell_mode, '-S: shell_mode true')
  call check_true(opts%shell_explicit, '-S: shell_explicit true')
  call check_true(allocated(opts%shell_argv), '-S: shell_argv allocated')
  call check_int(size(opts%shell_argv), 1, '-S: shell argv count 1')
  call check_char(opts%shell_argv(1)%s, 'sh', '-S: shell argv(1) = sh')
  call check_false(allocated(opts%commands(1)%argv), '-S: command argv deferred')

  call parse_cli([arg('-N'), arg('true')], opts, status, message)
  call check_int(status, 0, '-N: parse status 0')
  call check_false(opts%shell_mode, '-N: shell_mode false')
  call check_true(opts%shell_explicit, '-N: shell_explicit true')
  call check_false(allocated(opts%shell_argv), '-N: shell_argv absent')
  call check_int(size(opts%commands(1)%argv), 1, '-N: command argv tokenized')

  call parse_cli([arg('--shell'), arg('bash'), arg('true')], opts, status, message)
  call check_int(status, 0, '--shell bash: parse status 0')
  call check_true(opts%shell_mode, '--shell bash: shell_mode true')
  call check_true(opts%shell_explicit, '--shell bash: shell_explicit true')
  call check_int(size(opts%shell_argv), 1, '--shell bash: shell argv count 1')
  call check_char(opts%shell_argv(1)%s, 'bash', '--shell bash: shell argv(1) = bash')

  call parse_cli([arg('--shell'), arg('bash --norc'), arg('true')], opts, status, message)
  call check_int(status, 0, '--shell "bash --norc": parse status 0')
  call check_int(size(opts%shell_argv), 2, '--shell "bash --norc": shell argv count 2')
  call check_char(opts%shell_argv(1)%s, 'bash', '--shell "bash --norc": argv(1) = bash')
  call check_char(opts%shell_argv(2)%s, '--norc', '--shell "bash --norc": argv(2) = --norc')

  call parse_cli([arg('--shell=default'), arg('true')], opts, status, message)
  call check_int(status, 0, '--shell=default: parse status 0')
  call check_true(opts%shell_mode, '--shell=default: shell_mode true')
  call check_true(opts%shell_explicit, '--shell=default: shell_explicit true')
  call check_char(opts%shell_argv(1)%s, 'sh', '--shell=default: shell argv(1) = sh')

  call parse_cli([arg('--shell=none'), arg('true')], opts, status, message)
  call check_int(status, 0, '--shell=none: parse status 0')
  call check_false(opts%shell_mode, '--shell=none: shell_mode false')
  call check_true(opts%shell_explicit, '--shell=none: shell_explicit true')
  call check_false(allocated(opts%shell_argv), '--shell=none: shell_argv absent')

  call parse_cli([arg('--shell=bash'), arg('true')], opts, status, message)
  call check_int(status, 0, '--shell=bash: parse status 0')
  call check_true(opts%shell_mode, '--shell=bash: shell_mode true')
  call check_true(opts%shell_explicit, '--shell=bash: shell_explicit true')
  call check_char(opts%shell_argv(1)%s, 'bash', '--shell=bash: shell argv(1) = bash')

  call parse_cli([arg('--shell')], opts, status, message)
  call check_int(status, 2, 'missing value for --shell exits 2')
  call parse_cli([arg('--shell'), arg(''), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty value for --shell exits 2')
  call parse_cli([arg('--shell'), arg('   '), arg('true')], opts, status, message)
  call check_int(status, 2, 'whitespace value for --shell exits 2')
  call parse_cli([arg('--shell'), arg('""'), arg('true')], opts, status, message)
  call check_int(status, 2, 'first-token-empty value for --shell exits 2')
  call parse_cli([arg('--shell='), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty --shell= value exits 2')

  call parse_cli([arg('-S'), arg('-N'), arg('true')], opts, status, message)
  call check_int(status, 2, '-S with -N exits 2')
  call parse_cli([arg('-S'), arg('--shell=bash'), arg('true')], opts, status, message)
  call check_int(status, 2, '-S with --shell exits 2')
  call parse_cli([arg('-N'), arg('--shell'), arg('bash'), arg('true')], opts, status, message)
  call check_int(status, 2, '-N with --shell exits 2')
  call parse_cli([arg('--shell'), arg('bash'), arg('--shell'), arg('sh'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'repeated --shell exits 2')
  call parse_cli([arg('--shell=bash'), arg('--shell=sh'), arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated --shell= exits 2')
  call parse_cli([arg('-S'), arg('-S'), arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated -S exits 2')
  call parse_cli([arg('-N'), arg('-N'), arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated -N exits 2')

  call parse_cli([arg('-x'), arg('true')], opts, status, message)
  call check_int(status, 2, 'unknown short option exits 2')

  call parse_cli([arg('-r5'), arg('true')], opts, status, message)
  call check_int(status, 2, 'combined short option -r5 is rejected with exit 2')

  call parse_cli([arg('-r')], opts, status, message)
  call check_int(status, 2, 'missing value for -r exits 2')
  call parse_cli([arg('--runs')], opts, status, message)
  call check_int(status, 2, 'missing value for --runs exits 2')
  call parse_cli([arg('-w')], opts, status, message)
  call check_int(status, 2, 'missing value for -w exits 2')
  call parse_cli([arg('--warmup')], opts, status, message)
  call check_int(status, 2, 'missing value for --warmup exits 2')

  call parse_cli([arg('-r'), arg('abc'), arg('true')], opts, status, message)
  call check_int(status, 2, 'non-integer value for -r exits 2')
  call parse_cli([arg('-r'), arg('0'), arg('true')], opts, status, message)
  call check_int(status, 2, 'runs = 0 exits 2')
  call parse_cli([arg('-r'), arg('-1'), arg('true')], opts, status, message)
  call check_int(status, 2, 'negative runs exits 2')
  call parse_cli([arg('-w'), arg('-1'), arg('true')], opts, status, message)
  call check_int(status, 2, 'negative warmup exits 2')

  call parse_cli(empty_args, opts, status, message)
  call check_int(status, 2, 'no command exits 2')

  call parse_cli([arg('--help')], opts, status, message)
  call check_int(status, 0, '--help: parse status 0')
  call check_true(opts%show_help, '--help: show_help true')

  call parse_cli([arg('--version')], opts, status, message)
  call check_int(status, 0, '--version: parse status 0')
  call check_true(opts%show_version, '--version: show_version true')

  call parse_cli([arg('--export-json'), arg('out.json'), arg('true')], opts, status, message)
  call check_int(status, 0, '--export-json: parse status 0')
  call check_true(allocated(opts%export_json), '--export-json: field allocated')
  call check_char(opts%export_json, 'out.json', '--export-json: path value')
  call check_false(allocated(opts%export_csv), '--export-json: csv absent')
  call check_false(allocated(opts%export_markdown), '--export-json: markdown absent')

  call parse_cli([arg('--export-csv'), arg('out.csv'), arg('true')], opts, status, message)
  call check_int(status, 0, '--export-csv: parse status 0')
  call check_true(allocated(opts%export_csv), '--export-csv: field allocated')
  call check_char(opts%export_csv, 'out.csv', '--export-csv: path value')

  call parse_cli([arg('--export-markdown'), arg('out.md'), arg('true')], opts, status, message)
  call check_int(status, 0, '--export-markdown: parse status 0')
  call check_true(allocated(opts%export_markdown), '--export-markdown: field allocated')
  call check_char(opts%export_markdown, 'out.md', '--export-markdown: path value')

  call parse_cli([arg('--export-json'), arg('j.json'), arg('--export-csv'), arg('c.csv'), &
                  arg('--export-markdown'), arg('m.md'), arg('true')], opts, status, message)
  call check_int(status, 0, 'multiple export options: parse status 0')
  call check_char(opts%export_json, 'j.json', 'multiple export options: json path')
  call check_char(opts%export_csv, 'c.csv', 'multiple export options: csv path')
  call check_char(opts%export_markdown, 'm.md', 'multiple export options: markdown path')

  call parse_cli([arg('--export-json')], opts, status, message)
  call check_int(status, 2, 'missing value for --export-json exits 2')
  call parse_cli([arg('--export-csv')], opts, status, message)
  call check_int(status, 2, 'missing value for --export-csv exits 2')
  call parse_cli([arg('--export-markdown')], opts, status, message)
  call check_int(status, 2, 'missing value for --export-markdown exits 2')
  call parse_cli([arg('--export-json'), arg(''), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty value for --export-json exits 2')
  call parse_cli([arg('--export-csv'), arg(''), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty value for --export-csv exits 2')
  call parse_cli([arg('--export-markdown'), arg(''), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty value for --export-markdown exits 2')
  call parse_cli([arg('--export-json'), arg('-'), arg('true')], opts, status, message)
  call check_int(status, 2, 'dash value for --export-json exits 2')
  call parse_cli([arg('--export-csv'), arg('-'), arg('true')], opts, status, message)
  call check_int(status, 2, 'dash value for --export-csv exits 2')
  call parse_cli([arg('--export-markdown'), arg('-'), arg('true')], opts, status, message)
  call check_int(status, 2, 'dash value for --export-markdown exits 2')
  call parse_cli([arg('--export-json'), arg('a.json'), arg('--export-json'), arg('b.json'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, 'duplicate --export-json exits 2')
  call parse_cli([arg('--export-csv'), arg('a.csv'), arg('--export-csv'), arg('b.csv'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, 'duplicate --export-csv exits 2')
  call parse_cli([arg('--export-markdown'), arg('a.md'), arg('--export-markdown'), &
                  arg('b.md'), arg('true')], opts, status, message)
  call check_int(status, 2, 'duplicate --export-markdown exits 2')
  call check_true(index(usage_text(), '--export-json') > 0, 'usage lists --export-json')
  call check_true(index(usage_text(), '--export-csv') > 0, 'usage lists --export-csv')
  call check_true(index(usage_text(), '--export-markdown') > 0, 'usage lists --export-markdown')
  call check_true(index(usage_text(), '-S') > 0, 'usage lists -S')
  call check_true(index(usage_text(), '-N') > 0, 'usage lists -N')
  call check_true(index(usage_text(), '--shell') > 0, 'usage lists --shell')
  call check_true(index(usage_text(), '--metrics') > 0, 'usage lists --metrics')
  call check_true(index(usage_text(), 'memory_peak_resident') > 0, &
                  'usage lists default memory metric')

  call parse_cli([arg('--metrics'), arg('time'), arg('true')], opts, status, message)
  call check_int(status, 0, '--metrics time parse status 0')
  call check_int(size(opts%metric_selection), 4, '--metrics time count 4')
  call check_int(opts%metric_selection(1)%metric, metric_wall_clock, '--metrics time first wall')
  call check_int(opts%metric_selection(2)%metric, metric_cpu, '--metrics time second cpu')
  call check_int(opts%metric_selection(3)%metric, metric_user, '--metrics time third user')
  call check_int(opts%metric_selection(4)%metric, metric_system, '--metrics time fourth system')

  call parse_cli([arg('--metrics=all'), arg('true')], opts, status, message)
  call check_int(status, 0, '--metrics=all parse status 0')
  call check_int(size(opts%metric_selection), 5, '--metrics=all count 5')
  call check_int(opts%metric_selection(5)%metric, metric_memory_peak_resident, &
                 '--metrics=all last memory')

  call parse_cli([arg('--metrics'), arg('memory_peak_resident,time_wall_clock'), &
                  arg('true')], opts, status, message)
  call check_int(status, 0, '--metrics name list parse status 0')
  call check_int(size(opts%metric_selection), 2, '--metrics name list count 2')
  call check_int(opts%metric_selection(1)%metric, metric_memory_peak_resident, &
                 '--metrics name list first memory')
  call check_int(opts%metric_selection(2)%metric, metric_wall_clock, &
                 '--metrics name list second wall')

  call parse_cli([arg('--metrics=time_cpu,time_user'), arg('true')], opts, status, message)
  call check_int(status, 0, '--metrics=names parse status 0')
  call check_int(size(opts%metric_selection), 2, '--metrics=names count 2')
  call check_int(opts%metric_selection(1)%metric, metric_cpu, '--metrics=names first cpu')
  call check_int(opts%metric_selection(2)%metric, metric_user, '--metrics=names second user')

  call parse_cli([arg('--metrics'), arg('default'), arg('true')], opts, status, message)
  call check_int(status, 0, '--metrics default parse status 0')
  call check_int(size(opts%metric_selection), 2, '--metrics default count 2')
  call check_int(opts%metric_selection(2)%metric, metric_memory_peak_resident, &
                 '--metrics default second memory')

  call parse_cli([arg('--metrics')], opts, status, message)
  call check_int(status, 2, 'missing value for --metrics exits 2')
  call parse_cli([arg('--metrics='), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty --metrics= value exits 2')
  call parse_cli([arg('--metrics'), arg(''), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty --metrics value exits 2')
  call parse_cli([arg('--metrics'), arg('cpu_cycles'), arg('true')], opts, status, message)
  call check_int(status, 2, 'unknown --metrics value exits 2')
  call check_true(index(message, 'allowed metrics') > 0, &
                  '--metrics error message names allowed metrics')
  call parse_cli([arg('--metrics'), arg('time,time_cpu'), arg('true')], opts, status, message)
  call check_int(status, 2, 'preset combined with name exits 2')
  call parse_cli([arg('--metrics'), arg('time_wall_clock,time_wall_clock'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'duplicate --metrics name exits 2')
  call parse_cli([arg('--metrics'), arg('time_wall_clock:ms'), arg('true')], opts, status, message)
  call check_int(status, 0, 'metric unit suffix status 0')
  call check_int(size(opts%metric_selection), 1, 'metric unit suffix count 1')
  call check_true(allocated(opts%metric_selection(1)%unit_symbol), &
                  'metric unit suffix unit allocated')
  call check_char(opts%metric_selection(1)%unit_symbol, 'ms', &
                  'metric unit suffix symbol ms')
  call check_true(abs(opts%metric_selection(1)%scale - 1.0e-3_real64) < 1.0e-15_real64, &
                  'metric unit suffix scale ms')
  call parse_cli([arg('--metrics=time_wall_clock:us,memory_peak_resident:MiB'), &
                  arg('true')], opts, status, message)
  call check_int(status, 0, 'metric unit equals form status 0')
  call check_int(size(opts%metric_selection), 2, 'metric unit equals form count 2')
  call check_char(opts%metric_selection(1)%unit_symbol, char(194) // char(181) // 's', &
                  'metric unit ascii us canonical symbol')
  call check_char(opts%metric_selection(2)%unit_symbol, 'MiB', &
                  'metric unit memory symbol MiB')
  call parse_cli([arg('--metrics'), arg('time_wall_clock:'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'empty metric unit exits 2')
  call parse_cli([arg('--metrics'), arg('time_wall_clock:MiB'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'mismatched metric unit exits 2')
  call parse_cli([arg('--metrics'), arg('time_wall_clock:ms,time_wall_clock:s'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, 'duplicate metric with different units exits 2')
  call parse_cli([arg('--metrics'), arg('time:ms'), arg('true')], opts, status, message)
  call check_int(status, 2, 'preset metric unit exits 2')
  call parse_cli([arg('--metrics'), arg('time'), arg('--metrics'), arg('all'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'repeated --metrics option exits 2')
  call parse_cli([arg('--metrics'), arg('time'), arg('--metrics=all'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'repeated --metrics mixed forms exits 2')

  call parse_cli([arg("echo 'abc")], opts, status, message)
  call check_int(status, 2, 'unterminated quote in command exits 2')
  call parse_cli([arg('   ')], opts, status, message)
  call check_int(status, 2, 'whitespace-only command exits 2')

  call parse_cli([arg('-S'), arg("echo 'abc")], opts, status, message)
  call check_int(status, 0, 'shell mode accepts unbalanced quote')
  call check_char(opts%commands(1)%text, "echo 'abc", 'shell mode preserves unbalanced quote text')
  call check_false(allocated(opts%commands(1)%argv), 'shell mode leaves unbalanced quote untokenized')
  call parse_cli([arg('-S'), arg('echo a && echo b | wc -l')], opts, status, message)
  call check_int(status, 0, 'shell mode accepts shell operators')
  call check_char(opts%commands(1)%text, 'echo a && echo b | wc -l', &
                  'shell mode preserves shell operator text')
  call parse_cli([arg('-S'), arg('   ')], opts, status, message)
  call check_int(status, 2, 'shell mode rejects whitespace-only command')
  call parse_cli([arg('-S'), arg('')], opts, status, message)
  call check_int(status, 2, 'shell mode rejects empty command')

  adjusted = clamp_adjusted_time(0.5_real64, 0.125_real64)
  call check_true(abs(adjusted - 0.375_real64) < 1.0e-12_real64, &
                  'clamp adjusted time positive residual')
  adjusted = clamp_adjusted_time(0.25_real64, 0.25_real64)
  call check_true(transfer(adjusted, 0_int64) == 0_int64, &
                  'clamp adjusted time exact zero')
  adjusted = clamp_adjusted_time(0.125_real64, 0.5_real64)
  call check_true(transfer(adjusted, 0_int64) == 0_int64, &
                  'clamp adjusted time negative residual')

  call parse_cli([arg('-p'), arg('echo prep'), arg('true')], opts, status, message)
  call check_int(status, 0, '-p: parse status 0')
  call check_int(size(opts%prepares), 1, '-p: one prepare value')
  call check_char(opts%prepares(1)%s, 'echo prep', '-p: prepare text')
  call check_true(opts%commands(1)%has_prepare, '-p: command has prepare')
  call check_char(opts%commands(1)%prepare_text, 'echo prep', '-p: resolved prepare text')

  call parse_cli([arg('-p'), arg('echo one'), arg('--prepare'), arg('echo two'), &
                  arg('true'), arg('true')], opts, status, message)
  call check_int(status, 0, 'repeated prepare: parse status 0')
  call check_int(size(opts%prepares), 2, 'repeated prepare: count 2')
  call check_char(opts%prepares(1)%s, 'echo one', 'repeated prepare: first')
  call check_char(opts%prepares(2)%s, 'echo two', 'repeated prepare: second')
  call check_char(opts%commands(1)%prepare_text, 'echo one', 'repeated prepare: command 1')
  call check_char(opts%commands(2)%prepare_text, 'echo two', 'repeated prepare: command 2')

  call parse_cli([arg('-P'), arg('n'), arg('1'), arg('3'), arg('echo {n}')], &
                 opts, status, message)
  call check_int(status, 0, '-P integer: parse status 0')
  call check_int(size(opts%commands), 3, '-P integer: three commands')
  call check_char(opts%commands(1)%text, 'echo 1', '-P integer: first text')
  call check_char(opts%commands(2)%text, 'echo 2', '-P integer: second text')
  call check_char(opts%commands(3)%text, 'echo 3', '-P integer: third text')
  call check_char(opts%commands(1)%template, 'echo {n}', '-P integer: template preserved')
  call check_int(size(opts%commands(1)%parameters), 1, '-P integer: one parameter')
  call check_char(opts%commands(1)%parameters(1)%name, 'n', '-P integer: name n')
  call check_char(opts%commands(1)%parameters(1)%value, '1', '-P integer: value 1')
  call check_char(opts%commands(2)%parameters(1)%value, '2', '-P integer: value 2')
  call check_char(opts%commands(3)%parameters(1)%value, '3', '-P integer: value 3')
  call check_int(size(opts%commands(1)%argv), 2, '-P integer: direct argv count 2')

  call parse_integer('-2147483648', value, ios)
  call check_int(ios, 0, 'integer parser accepts int32 minimum')
  if (ios == 0) call check_int(value, -huge(value) - 1, 'integer parser int32 minimum value')
  call parse_integer('-2147483649', value, ios)
  call check_true(ios /= 0, 'integer parser rejects below int32 minimum')
  call parse_integer('-2147483647', value, ios)
  call check_int(ios, 0, 'integer parser accepts above int32 minimum')
  if (ios == 0) call check_int(value, -2147483647, 'integer parser above int32 minimum value')
  call parse_integer('2147483647', value, ios)
  call check_int(ios, 0, 'integer parser accepts int32 maximum')
  if (ios == 0) call check_int(value, huge(value), 'integer parser int32 maximum value')
  call parse_integer('2147483648', value, ios)
  call check_true(ios /= 0, 'integer parser rejects above int32 maximum')
  call parse_integer('99999999999999999999999999999999999999', value, ios)
  call check_true(ios /= 0, 'integer parser rejects long overflow')

  call parse_cli([arg('-P'), arg('n'), arg('-2147483648'), arg('-2147483647'), &
                  arg('echo {n}')], opts, status, message)
  call check_int(status, 0, '-P int32 minimum accepted without explicit step')
  if (status == 0) then
     call check_int(size(opts%commands), 2, '-P int32 minimum count')
     if (size(opts%commands) == 2) then
        call check_char(opts%commands(1)%text, 'echo -2147483648', '-P int32 minimum first')
        call check_char(opts%commands(2)%text, 'echo -2147483647', '-P int32 minimum last')
     end if
  end if

  ! 32 two-value lists overflow a 32-bit product to zero on the baseline,
  ! avoiding a large allocation while exercising the product guard.
  allocate(overflow_args(97))
  do i = 1, 32
     write(index_text, '(I0)') i
     overflow_args(3*i - 2) = arg('-L')
     overflow_args(3*i - 1) = arg('p' // trim(index_text))
     overflow_args(3*i) = arg('a,b')
  end do
  overflow_args(97) = arg('true')
  call parse_cli(overflow_args, opts, status, message)
  call check_int(status, 2, 'overflowing Cartesian product rejected before allocation')
  if (status == 2) then
     call check_true(index(message, 'too large') > 0, 'overflowing Cartesian product has diagnostic')
     call check_false(allocated(opts%commands), 'overflowing Cartesian product has no expanded commands')
  end if

  call parse_cli([arg('-P'), arg('d'), arg('0.2'), arg('0.4'), arg('-D'), arg('0.1'), &
                  arg('echo {d}')], opts, status, message)
  call check_int(status, 0, '-P decimal: parse status 0')
  call check_int(size(opts%commands), 3, '-P decimal: three commands')
  call check_char(opts%commands(1)%parameters(1)%value, '0.2', '-P decimal: 0.2')
  call check_char(opts%commands(2)%parameters(1)%value, '0.3', '-P decimal: 0.3')
  call check_char(opts%commands(3)%parameters(1)%value, '0.4', '-P decimal: 0.4')

  call parse_cli([arg('-P'), arg('d'), arg('1.234567890123'), arg('1.234567890124'), &
                  arg('-D'), arg('0.000000000001'), arg('echo {d}')], opts, status, message)
  call check_int(status, 0, '-P decimal 12 places accepted')
  if (status == 0) then
     call check_int(size(opts%commands), 2, '-P decimal 12 places count')
     if (size(opts%commands) == 2) then
        call check_char(opts%commands(1)%text, 'echo 1.234567890123', '-P decimal 12 places first')
        call check_char(opts%commands(2)%text, 'echo 1.234567890124', '-P decimal 12 places last')
     end if
  end if

  call parse_cli([arg('-P'), arg('d'), arg('-922337203685477580.8'), &
                  arg('-922337203685477580.7'), arg('-D'), arg('0.1'), &
                  arg('echo {d}')], opts, status, message)
  call check_int(status, 0, '-P decimal scaled int64 minimum accepted')
  if (status == 0) then
     call check_int(size(opts%commands), 2, '-P decimal scaled int64 minimum count')
     if (size(opts%commands) == 2) then
        call check_char(opts%commands(1)%text, 'echo -922337203685477580.8', &
                        '-P decimal scaled int64 minimum first')
        call check_char(opts%commands(2)%text, 'echo -922337203685477580.7', &
                        '-P decimal scaled int64 minimum last')
     end if
  end if

  call parse_cli([arg('-P'), arg('d'), arg('0.30'), arg('0.90'), arg('-D'), arg('0.30'), &
                  arg('true')], opts, status, message)
  call check_int(status, 0, '-P decimal scale: parse status 0')
  call check_int(size(opts%commands), 3, '-P decimal scale: three commands')
  call check_char(opts%commands(1)%parameters(1)%value, '0.30', '-P decimal scale: 0.30')
  call check_char(opts%commands(2)%parameters(1)%value, '0.60', '-P decimal scale: 0.60')
  call check_char(opts%commands(3)%parameters(1)%value, '0.90', '-P decimal scale: 0.90')
  call check_char(opts%commands(1)%display_text, 'true (d = 0.30)', &
                  '-P decimal scale: unused display suffix')

  call parse_cli([arg('-L'), arg('x'), arg('a,b'), arg('echo {x}')], opts, status, message)
  call check_int(status, 0, '-L single: parse status 0')
  call check_int(size(opts%commands), 2, '-L single: two commands')
  call check_char(opts%commands(1)%text, 'echo a', '-L single: first text')
  call check_char(opts%commands(2)%text, 'echo b', '-L single: second text')
  call check_char(opts%commands(1)%parameters(1)%name, 'x', '-L single: name x')
  call check_char(opts%commands(1)%parameters(1)%value, 'a', '-L single: value a')
  call check_int(size(opts%commands(1)%argv), 2, '-L single: argv count 2')

  call parse_cli([arg('-L'), arg('par1'), arg('a,b'), arg('-L'), arg('par2'), arg('z,y'), &
                  arg('echo {par1} {par2}'), arg("printf '%s\n' {par1} {par2}")], &
                 opts, status, message)
  call check_int(status, 0, '-L reference order: parse status 0')
  call check_int(size(opts%commands), 8, '-L reference order: eight commands')
  call check_char(opts%commands(1)%text, 'echo a z', '-L order 1')
  call check_char(opts%commands(2)%text, "printf '%s\n' a z", '-L order 2')
  call check_char(opts%commands(3)%text, 'echo b z', '-L order 3')
  call check_char(opts%commands(4)%text, "printf '%s\n' b z", '-L order 4')
  call check_char(opts%commands(5)%text, 'echo a y', '-L order 5')
  call check_char(opts%commands(6)%text, "printf '%s\n' a y", '-L order 6')
  call check_char(opts%commands(7)%text, 'echo b y', '-L order 7')
  call check_char(opts%commands(8)%text, "printf '%s\n' b y", '-L order 8')
  call check_char(opts%commands(1)%parameters(1)%name, 'par1', '-L order param 1 name')
  call check_char(opts%commands(1)%parameters(1)%value, 'a', '-L order param 1 value')
  call check_char(opts%commands(1)%parameters(2)%name, 'par2', '-L order param 2 name')
  call check_char(opts%commands(1)%parameters(2)%value, 'z', '-L order param 2 value')
  call check_char(opts%commands(5)%parameters(2)%value, 'y', '-L order trial 3 par2 y')

  call parse_cli([arg('-L'), arg('y'), arg('1,2'), arg('true')], opts, status, message)
  call check_int(status, 0, '-L unused: parse status 0')
  call check_int(size(opts%commands), 2, '-L unused: two commands')
  call check_char(opts%commands(1)%text, 'true', '-L unused: text unchanged')
  call check_char(opts%commands(1)%display_text, 'true (y = 1)', '-L unused: display 1')
  call check_char(opts%commands(2)%display_text, 'true (y = 2)', '-L unused: display 2')

  call parse_cli([arg('-L'), arg('x'), arg('a b'), arg('echo {x}')], opts, status, message)
  call check_int(status, 0, '-L tokenized substituted: parse status 0')
  call check_char(opts%commands(1)%text, 'echo a b', '-L tokenized substituted: text')
  call check_int(size(opts%commands(1)%argv), 3, '-L tokenized substituted: argv count 3')
  call check_char(opts%commands(1)%argv(2)%s, 'a', '-L tokenized substituted: argv 2 a')
  call check_char(opts%commands(1)%argv(3)%s, 'b', '-L tokenized substituted: argv 3 b')

  call parse_cli([arg('-S'), arg('-L'), arg('x'), arg('1,2'), &
                  arg('echo $(({x}+1))')], opts, status, message)
  call check_int(status, 0, '-S -L: parse status 0')
  call check_int(size(opts%commands), 2, '-S -L: two commands')
  call check_char(opts%commands(1)%text, 'echo $((1+1))', '-S -L: raw substitution 1')
  call check_char(opts%commands(2)%text, 'echo $((2+1))', '-S -L: raw substitution 2')
  call check_false(allocated(opts%commands(1)%argv), '-S -L: no direct argv')

  call parse_cli([arg('-p'), arg('echo {x}'), arg('-L'), arg('x'), arg('1,2'), &
                  arg('true')], opts, status, message)
  call check_int(status, 0, '-p -L: parse status 0')
  call check_int(size(opts%commands), 2, '-p -L: two commands')
  call check_char(opts%commands(1)%prepare_text, 'echo 1', '-p -L: prepare 1')
  call check_char(opts%commands(2)%prepare_text, 'echo 2', '-p -L: prepare 2')

  call parse_cli([arg('-p'), arg('a'), arg('-p'), arg('b'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'two prepares one command exits 2')
  call parse_cli([arg('-p'), arg('a'), arg('-p'), arg('b'), arg('-L'), arg('x'), &
                  arg('1,2'), arg('true'), arg('true')], opts, status, message)
  call check_int(status, 2, 'two prepares four commands exits 2')

  call parse_cli([arg('--prepare=echo'), arg('true')], opts, status, message)
  call check_int(status, 0, '--prepare= equals form status 0')
  call check_int(size(opts%prepares), 1, '--prepare= equals form one prepare')
  call check_char(opts%prepares(1)%s, 'echo', '--prepare= equals form value')
  call check_char(opts%commands(1)%prepare_text, 'echo', &
                  '--prepare= equals form resolved prepare')
  call parse_cli([arg('--prepare='), arg('true')], opts, status, message)
  call check_int(status, 2, '--prepare= empty equals form exits 2')
  call parse_cli([arg('-p=echo'), arg('true')], opts, status, message)
  call check_int(status, 2, '-p= equals form exits 2')
  call parse_cli([arg('--parameter-scan=n'), arg('1'), arg('2'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, '--parameter-scan= equals form exits 2')
  call parse_cli([arg('--parameter-step-size=0.1'), arg('-P'), arg('n'), arg('1'), &
                  arg('2'), arg('true')], opts, status, message)
  call check_int(status, 2, '--parameter-step-size= equals form exits 2')
  call parse_cli([arg('--parameter-list=x'), arg('1,2'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, '--parameter-list= equals form exits 2')

  call parse_cli([arg('--prepare')], opts, status, message)
  call check_int(status, 2, 'missing value for --prepare exits 2')
  call parse_cli([arg('--prepare'), arg(''), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty value for --prepare exits 2')
  call parse_cli([arg('-P'), arg('n'), arg('1')], opts, status, message)
  call check_int(status, 2, 'missing values for -P exits 2')
  call parse_cli([arg('-D')], opts, status, message)
  call check_int(status, 2, 'missing value for -D exits 2')
  call parse_cli([arg('-L'), arg('x')], opts, status, message)
  call check_int(status, 2, 'missing values for -L exits 2')

  call parse_cli([arg('-D'), arg('0.1'), arg('true')], opts, status, message)
  call check_int(status, 2, '-D without -P exits 2')
  call parse_cli([arg('-P'), arg('n'), arg('1'), arg('2'), arg('-L'), arg('x'), &
                  arg('a'), arg('true')], opts, status, message)
  call check_int(status, 2, '-P with -L exits 2')
  call parse_cli([arg('-L'), arg('x'), arg('a'), arg('-P'), arg('n'), arg('1'), &
                  arg('2'), arg('true')], opts, status, message)
  call check_int(status, 2, '-L with -P exits 2')
  call parse_cli([arg('-D'), arg('0.1'), arg('-L'), arg('x'), arg('a'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, '-D with -L exits 2')
  call parse_cli([arg('-P'), arg('n'), arg('1'), arg('2'), arg('-P'), arg('m'), &
                  arg('1'), arg('2'), arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated -P exits 2')
  call parse_cli([arg('-P'), arg('n'), arg('1'), arg('2'), arg('-D'), arg('0.1'), &
                  arg('-D'), arg('0.2'), arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated -D exits 2')
  call parse_cli([arg('-L'), arg('x'), arg('1'), arg('-L'), arg('y'), arg('2'), &
                  arg('-L'), arg('x'), arg('3'), arg('true')], opts, status, message)
  call check_int(status, 2, 'duplicate -L names exits 2')
  call check_true(index(message, 'Duplicate parameter names: x') > 0, &
                  'duplicate -L names message lists x')
  call parse_cli([arg('-L'), arg(''), arg('1,2'), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty -L name exits 2')
  call parse_cli([arg('-P'), arg(''), arg('1'), arg('2'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'empty -P name exits 2')

  call parse_cli([arg('-P'), arg('n'), arg('a'), arg('3'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, '-P non-numeric min exits 2')
  call parse_cli([arg('-P'), arg('n'), arg('3'), arg('1'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, '-P empty range exits 2')
  call parse_cli([arg('-P'), arg('n'), arg('1'), arg('3'), arg('-D'), arg('0'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, '-P zero step exits 2')
  call parse_cli([arg('-P'), arg('n'), arg('1'), arg('3'), arg('-D'), arg('-1'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, '-P negative step exits 2')
  call parse_cli([arg('-P'), arg('n'), arg('0'), arg('100000'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, '-P too large exits 2')
  call parse_cli([arg('-P'), arg('n'), arg('0.2'), arg('0.4'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, '-P decimal without -D exits 2')
  call parse_cli([arg('-P'), arg('n'), arg('0.2'), arg('xx'), arg('-D'), arg('0.1'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, '-P malformed decimal exits 2')

  call parse_cli([arg('-r'), arg('2'), arg('-w'), arg('1'), arg('-S'), arg('-L'), &
                  arg('x'), arg('1,2'), arg('sleep {x}')], opts, status, message)
  call check_int(status, 0, 'new options coexist with existing options')
  call check_int(opts%runs, 2, 'new options coexist: runs = 2')
  call check_int(opts%warmup, 1, 'new options coexist: warmup = 1')
  call check_true(opts%shell_mode, 'new options coexist: shell_mode true')
  call check_int(size(opts%commands), 2, 'new options coexist: two commands')

  call check_true(index(usage_text(), '--prepare') > 0, 'usage lists --prepare')
  call check_true(index(usage_text(), '--parameter-scan') > 0, 'usage lists --parameter-scan')
  call check_true(index(usage_text(), '--parameter-step-size') > 0, &
                  'usage lists --parameter-step-size')
  call check_true(index(usage_text(), '--parameter-list') > 0, 'usage lists --parameter-list')
  call check_true(index(usage_text(), '--env') > 0, 'usage lists --env')
  call check_true(index(usage_text(), '--ignore-failure') > 0, 'usage lists --ignore-failure')
  call check_true(index(usage_text(), '--show-output') > 0, 'usage lists --show-output')

  call parse_cli([arg('--env'), arg('A=1 B="two words"'), arg('true')], opts, status, message)
  call check_int(status, 0, '--env single: parse status 0')
  call check_int(size(opts%env_values), 1, '--env single: one raw value')
  call check_char(opts%env_values(1)%s, 'A=1 B="two words"', '--env single: raw value preserved')
  call check_int(size(opts%commands(1)%env), 2, '--env single: two assignments')
  call check_env(opts%commands(1)%env, 'A', '1', '--env single: A=1')
  call check_env(opts%commands(1)%env, 'B', 'two words', '--env single: B=two words')

  call parse_cli([arg('--env'), arg(''), arg('true')], opts, status, message)
  call check_int(status, 0, '--env empty text: parse status 0')
  call check_int(size(opts%env_values), 1, '--env empty text: one raw value')
  call check_char(opts%env_values(1)%s, '', '--env empty text: raw value empty')
  call check_int(size(opts%commands(1)%env), 0, '--env empty text: no assignments')

  call parse_cli([arg('--env'), arg('A='), arg('true')], opts, status, message)
  call check_int(status, 0, '--env empty value: parse status 0')
  call check_int(size(opts%commands(1)%env), 1, '--env empty value: one assignment')
  call check_env(opts%commands(1)%env, 'A', '', '--env empty value: A empty')

  call parse_cli([arg('--env'), arg('P={x}'), arg('-L'), arg('x'), arg('1,2'), &
                  arg('true')], opts, status, message)
  call check_int(status, 0, '--env placeholder once: parse status 0')
  call check_int(size(opts%commands), 2, '--env placeholder once: two commands')
  call check_env(opts%commands(1)%env, 'P', '1', '--env placeholder once: command 1 P=1')
  call check_env(opts%commands(2)%env, 'P', '2', '--env placeholder once: command 2 P=2')

  call parse_cli([arg('--env'), arg('P={x}'), arg('--env'), arg('P=two'), &
                  arg('-L'), arg('x'), arg('1,2'), arg('true')], opts, status, message)
  call check_int(status, 0, '--env per command: parse status 0')
  call check_int(size(opts%env_values), 2, '--env per command: two raw values')
  call check_int(size(opts%commands), 2, '--env per command: two commands')
  call check_env(opts%commands(1)%env, 'P', '1', '--env per command: first P=1')
  call check_env(opts%commands(2)%env, 'P', 'two', '--env per command: second P=two')

  call parse_cli([arg('--env'), arg('A=1'), arg('--env'), arg('A=2'), &
                  arg('true'), arg('true')], opts, status, message)
  call check_int(status, 0, '--env two commands: parse status 0')
  call check_env(opts%commands(1)%env, 'A', '1', '--env two commands: first A=1')
  call check_env(opts%commands(2)%env, 'A', '2', '--env two commands: second A=2')

  call parse_cli([arg('--env'), arg('A=1'), arg('--env'), arg('A=2'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, '--env count mismatch one command exits 2')
  call parse_cli([arg('--env'), arg('A=1'), arg('--env'), arg('A=2'), &
                  arg('-L'), arg('x'), arg('1,2,3'), arg('true')], opts, status, message)
  call check_int(status, 2, '--env count mismatch three commands exits 2')

  call parse_cli([arg('--env'), arg('bad'), arg('true')], opts, status, message)
  call check_int(status, 2, '--env token without equals exits 2')
  call parse_cli([arg('--env'), arg('1A=1'), arg('true')], opts, status, message)
  call check_int(status, 2, '--env invalid name 1A exits 2')
  call parse_cli([arg('--env'), arg('A-B=1'), arg('true')], opts, status, message)
  call check_int(status, 2, '--env invalid name A-B exits 2')
  call parse_cli([arg('--env'), arg('=1'), arg('true')], opts, status, message)
  call check_int(status, 2, '--env empty name exits 2')
  call parse_cli([arg('--env'), arg('A="unterminated'), arg('true')], opts, status, message)
  call check_int(status, 2, '--env unterminated quote exits 2')
  call parse_cli([arg('--env=A=1'), arg('true')], opts, status, message)
  call check_int(status, 0, '--env equals form status 0')
  call check_int(size(opts%env_values), 1, '--env equals form one raw value')
  call check_char(opts%env_values(1)%s, 'A=1', '--env equals form value')
  call check_env(opts%commands(1)%env, 'A', '1', '--env equals form A=1')
  call parse_cli([arg('--env='), arg('true')], opts, status, message)
  call check_int(status, 0, '--env= empty equals form status 0')
  call check_int(size(opts%commands(1)%env), 0, '--env= empty no assignments')
  call parse_cli([arg('--env=bad'), arg('true')], opts, status, message)
  call check_int(status, 2, '--env= invalid assignment exits 2')
  call parse_cli([arg('--env')], opts, status, message)
  call check_int(status, 2, '--env missing value exits 2')

  call parse_cli([arg('--env'), arg('A=1 A=2'), arg('true')], opts, status, message)
  call check_int(status, 0, '--env duplicate last wins: parse status 0')
  call check_int(size(opts%commands(1)%env), 1, '--env duplicate last wins: one assignment')
  call check_env(opts%commands(1)%env, 'A', '2', '--env duplicate last wins: A=2')

  call parse_cli([arg('-i'), arg('true')], opts, status, message)
  call check_int(status, 0, '-i: parse status 0')
  call check_int(opts%failure_mode, failure_mode_all_nonzero, '-i: all-non-zero mode')
  call parse_cli([arg('--ignore-failure'), arg('true')], opts, status, message)
  call check_int(status, 0, '--ignore-failure: parse status 0')
  call check_int(opts%failure_mode, failure_mode_all_nonzero, '--ignore-failure: all-non-zero')
  call parse_cli([arg('--ignore-failure=all-non-zero'), arg('true')], opts, status, message)
  call check_int(status, 0, '--ignore-failure=all-non-zero: parse status 0')
  call check_int(opts%failure_mode, failure_mode_all_nonzero, &
                 '--ignore-failure=all-non-zero: all-non-zero')
  call parse_cli([arg('-i=all-non-zero'), arg('true')], opts, status, message)
  call check_int(status, 0, '-i=all-non-zero: parse status 0')
  call check_int(opts%failure_mode, failure_mode_all_nonzero, '-i=all-non-zero: all-non-zero')

  call parse_cli([arg('--ignore-failure=1,2'), arg('true')], opts, status, message)
  call check_int(status, 0, '--ignore-failure=1,2: parse status 0')
  call check_int(opts%failure_mode, failure_mode_codes, '--ignore-failure=1,2: codes mode')
  call check_int(size(opts%failure_codes), 2, '--ignore-failure=1,2: two codes')
  call check_int(opts%failure_codes(1), 1, '--ignore-failure=1,2: first code 1')
  call check_int(opts%failure_codes(2), 2, '--ignore-failure=1,2: second code 2')
  call parse_cli([arg('-i=1'), arg('true')], opts, status, message)
  call check_int(status, 0, '-i=1: parse status 0')
  call check_int(opts%failure_mode, failure_mode_codes, '-i=1: codes mode')
  call check_int(size(opts%failure_codes), 1, '-i=1: one code')
  call check_int(opts%failure_codes(1), 1, '-i=1: code 1')
  call parse_cli([arg('--ignore-failure=0'), arg('true')], opts, status, message)
  call check_int(status, 0, '--ignore-failure=0: parse status 0')
  call check_int(opts%failure_mode, failure_mode_codes, '--ignore-failure=0: codes mode')
  call check_int(size(opts%failure_codes), 1, '--ignore-failure=0: one code')
  call check_int(opts%failure_codes(1), 0, '--ignore-failure=0: code 0')
  call parse_cli([arg('-i=0,255'), arg('true')], opts, status, message)
  call check_int(status, 0, '-i=0,255: parse status 0')
  call check_int(size(opts%failure_codes), 2, '-i=0,255: two codes')
  call check_int(opts%failure_codes(1), 0, '-i=0,255: first code 0')
  call check_int(opts%failure_codes(2), 255, '-i=0,255: second code 255')

  call parse_cli([arg('--ignore-failure=abc'), arg('true')], opts, status, message)
  call check_int(status, 2, '--ignore-failure=abc exits 2')
  call parse_cli([arg('--ignore-failure=256'), arg('true')], opts, status, message)
  call check_int(status, 2, '--ignore-failure=256 exits 2')
  call parse_cli([arg('--ignore-failure=1,'), arg('true')], opts, status, message)
  call check_int(status, 2, '--ignore-failure trailing comma exits 2')
  call parse_cli([arg('--ignore-failure=,1'), arg('true')], opts, status, message)
  call check_int(status, 2, '--ignore-failure leading comma exits 2')
  call parse_cli([arg('--ignore-failure=1,,2'), arg('true')], opts, status, message)
  call check_int(status, 2, '--ignore-failure empty middle exits 2')
  call parse_cli([arg('--ignore-failure=1, 2'), arg('true')], opts, status, message)
  call check_int(status, 2, '--ignore-failure spaces exits 2')
  call parse_cli([arg('--ignore-failure='), arg('true')], opts, status, message)
  call check_int(status, 2, '--ignore-failure empty value exits 2')
  call parse_cli([arg('-i='), arg('true')], opts, status, message)
  call check_int(status, 2, '-i empty value exits 2')
  call parse_cli([arg('--ignore-failure=-1'), arg('true')], opts, status, message)
  call check_int(status, 2, '--ignore-failure negative exits 2')
  call parse_cli([arg('--ignore-failure=1.5'), arg('true')], opts, status, message)
  call check_int(status, 2, '--ignore-failure decimal exits 2')

  call parse_cli([arg('-i'), arg('--ignore-failure'), arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated -i and --ignore-failure exits 2')
  call parse_cli([arg('--ignore-failure=1'), arg('--ignore-failure=2'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'repeated --ignore-failure= exits 2')
  call parse_cli([arg('-i'), arg('-i'), arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated -i exits 2')

  call parse_cli([arg('--show-output'), arg('true')], opts, status, message)
  call check_int(status, 0, '--show-output: parse status 0')
  call check_true(opts%show_output, '--show-output: flag true')
  call parse_cli([arg('--show-output'), arg('--show-output'), arg('true')], opts, status, message)
  call check_int(status, 0, 'repeated --show-output: parse status 0')
  call check_true(opts%show_output, 'repeated --show-output: flag true')
  call parse_cli([arg('--show-output=true'), arg('true')], opts, status, message)
  call check_int(status, 2, '--show-output equals form exits 2')

  call parse_cli([arg('--env'), arg('P={x}'), arg('-L'), arg('x'), arg('1,2'), &
                  arg('-i'), arg('--show-output'), arg('-p'), arg('true'), &
                  arg('--runs'), arg('2'), arg('true')], opts, status, message)
  call check_int(status, 0, 'new options coexist with -L -p --runs')
  call check_int(opts%runs, 2, 'new options coexist: runs 2')
  call check_int(opts%failure_mode, failure_mode_all_nonzero, &
                 'new options coexist: failure mode all-non-zero')
  call check_true(opts%show_output, 'new options coexist: show_output true')
  call check_int(size(opts%commands), 2, 'new options coexist: two commands')
  call check_env(opts%commands(1)%env, 'P', '1', 'new options coexist: command 1 env')
  call check_env(opts%commands(2)%env, 'P', '2', 'new options coexist: command 2 env')
  call check_true(opts%commands(1)%has_prepare, 'new options coexist: prepare present')

  call parse_cli([arg('-s'), arg('echo setup'), arg('true')], opts, status, message)
  call check_int(status, 0, '-s: parse status 0')
  call check_true(allocated(opts%setup_value), '-s: setup_value allocated')
  call check_char(opts%setup_value, 'echo setup', '-s: setup_value raw')
  call check_true(opts%commands(1)%has_setup, '-s: command has_setup')
  call check_char(opts%commands(1)%setup_text, 'echo setup', '-s: command setup_text')

  call parse_cli([arg('--setup'), arg('echo setup long'), arg('true')], opts, status, message)
  call check_int(status, 0, '--setup: parse status 0')
  call check_char(opts%commands(1)%setup_text, 'echo setup long', '--setup: command setup_text')

  call parse_cli([arg('-s'), arg('a'), arg('--setup'), arg('b'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'repeated -s with --setup exits 2')
  call parse_cli([arg('--setup'), arg('a'), arg('-s'), arg('b'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'repeated --setup with -s exits 2')
  call parse_cli([arg('-s')], opts, status, message)
  call check_int(status, 2, 'missing value for -s exits 2')
  call parse_cli([arg('--setup')], opts, status, message)
  call check_int(status, 2, 'missing value for --setup exits 2')
  call parse_cli([arg('-s'), arg(''), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty value for -s exits 2')
  call parse_cli([arg('--setup='), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty --setup= exits 2')
  call parse_cli([arg('--setup=echo'), arg('true')], opts, status, message)
  call check_int(status, 0, '--setup equals form status 0')
  call check_char(opts%setup_value, 'echo', '--setup equals form raw value')
  call check_char(opts%commands(1)%setup_text, 'echo', '--setup equals form command text')
  call parse_cli([arg('--setup=a'), arg('--setup=b'), arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated --setup= exits 2')
  call parse_cli([arg('-s=echo'), arg('true')], opts, status, message)
  call check_int(status, 2, '-s equals form exits 2')

  call parse_cli([arg('-c'), arg('echo cleanup'), arg('true')], opts, status, message)
  call check_int(status, 0, '-c: parse status 0')
  call check_true(allocated(opts%cleanup_value), '-c: cleanup_value allocated')
  call check_char(opts%cleanup_value, 'echo cleanup', '-c: cleanup_value raw')
  call check_true(opts%commands(1)%has_cleanup, '-c: command has_cleanup')
  call check_char(opts%commands(1)%cleanup_text, 'echo cleanup', '-c: command cleanup_text')

  call parse_cli([arg('--cleanup'), arg('echo cleanup long'), arg('true')], &
                 opts, status, message)
  call check_int(status, 0, '--cleanup: parse status 0')
  call check_char(opts%commands(1)%cleanup_text, 'echo cleanup long', &
                  '--cleanup: command cleanup_text')

  call parse_cli([arg('-c'), arg('a'), arg('--cleanup'), arg('b'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'repeated -c with --cleanup exits 2')
  call parse_cli([arg('--cleanup'), arg('a'), arg('-c'), arg('b'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'repeated --cleanup with -c exits 2')
  call parse_cli([arg('-c')], opts, status, message)
  call check_int(status, 2, 'missing value for -c exits 2')
  call parse_cli([arg('--cleanup')], opts, status, message)
  call check_int(status, 2, 'missing value for --cleanup exits 2')
  call parse_cli([arg('-c'), arg(''), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty value for -c exits 2')
  call parse_cli([arg('--cleanup='), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty --cleanup= exits 2')
  call parse_cli([arg('--cleanup=echo'), arg('true')], opts, status, message)
  call check_int(status, 0, '--cleanup equals form status 0')
  call check_char(opts%cleanup_value, 'echo', '--cleanup equals form raw value')
  call check_char(opts%commands(1)%cleanup_text, 'echo', '--cleanup equals form command text')
  call parse_cli([arg('--cleanup=a'), arg('--cleanup=b'), arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated --cleanup= exits 2')
  call parse_cli([arg('-c=echo'), arg('true')], opts, status, message)
  call check_int(status, 2, '-c equals form exits 2')

  call parse_cli([arg('-C'), arg('echo conclude'), arg('true')], opts, status, message)
  call check_int(status, 0, '-C: parse status 0')
  call check_int(size(opts%concludes), 1, '-C: one raw conclude value')
  call check_char(opts%concludes(1)%s, 'echo conclude', '-C: raw conclude value')
  call check_true(opts%commands(1)%has_conclude, '-C: command has_conclude')
  call check_char(opts%commands(1)%conclude_text, 'echo conclude', '-C: command conclude_text')

  call parse_cli([arg('--conclude'), arg('echo conclude long'), arg('true')], &
                 opts, status, message)
  call check_int(status, 0, '--conclude: parse status 0')
  call check_char(opts%commands(1)%conclude_text, 'echo conclude long', &
                  '--conclude: command conclude_text')

  call parse_cli([arg('-C'), arg('echo one'), arg('--conclude'), arg('echo two'), &
                  arg('true'), arg('true')], opts, status, message)
  call check_int(status, 0, 'repeated -C for two commands: parse status 0')
  call check_int(size(opts%concludes), 2, 'repeated -C: two raw values')
  call check_char(opts%commands(1)%conclude_text, 'echo one', 'repeated -C: command 1')
  call check_char(opts%commands(2)%conclude_text, 'echo two', 'repeated -C: command 2')

  call parse_cli([arg('-L'), arg('x'), arg('1,2'), arg('-C'), arg('echo {x}'), &
                  arg('true')], opts, status, message)
  call check_int(status, 0, '-C once with -L: parse status 0')
  call check_int(size(opts%commands), 2, '-C once with -L: two commands')
  call check_char(opts%commands(1)%conclude_text, 'echo 1', '-C once with -L: command 1')
  call check_char(opts%commands(2)%conclude_text, 'echo 2', '-C once with -L: command 2')

  call parse_cli([arg('-C'), arg('a'), arg('--conclude'), arg('b'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, '--conclude count mismatch one command exits 2')
  call parse_cli([arg('-C'), arg('a'), arg('--conclude'), arg('b'), arg('-L'), &
                  arg('x'), arg('1,2,3'), arg('true')], opts, status, message)
  call check_int(status, 2, '--conclude count mismatch three commands exits 2')
  call parse_cli([arg('-C')], opts, status, message)
  call check_int(status, 2, 'missing value for -C exits 2')
  call parse_cli([arg('--conclude')], opts, status, message)
  call check_int(status, 2, 'missing value for --conclude exits 2')
  call parse_cli([arg('-C'), arg(''), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty value for -C exits 2')
  call parse_cli([arg('--conclude='), arg('true')], opts, status, message)
  call check_int(status, 2, 'empty --conclude= exits 2')
  call parse_cli([arg('--conclude=echo'), arg('true')], opts, status, message)
  call check_int(status, 0, '--conclude equals form status 0')
  call check_int(size(opts%concludes), 1, '--conclude equals form one raw value')
  call check_char(opts%concludes(1)%s, 'echo', '--conclude equals form raw value')
  call check_char(opts%commands(1)%conclude_text, 'echo', &
                  '--conclude equals form command text')
  call parse_cli([arg('--conclude=a'), arg('--conclude=b'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, '--conclude= count mismatch exits 2')
  call parse_cli([arg('-C=echo'), arg('true')], opts, status, message)
  call check_int(status, 2, '-C equals form exits 2')

  call parse_cli([arg('-L'), arg('x'), arg('1,2'), arg('-s'), arg('echo setup {x}'), &
                  arg('-c'), arg('echo cleanup {x}'), arg('-C'), arg('echo con {x}'), &
                  arg('true')], opts, status, message)
  call check_int(status, 0, 'lifecycle substitution with -L: parse status 0')
  call check_int(size(opts%commands), 2, 'lifecycle substitution with -L: two commands')
  call check_char(opts%setup_value, 'echo setup {x}', 'lifecycle substitution: raw setup kept')
  call check_char(opts%commands(1)%setup_text, 'echo setup 1', 'lifecycle setup command 1')
  call check_char(opts%commands(2)%setup_text, 'echo setup 2', 'lifecycle setup command 2')
  call check_char(opts%commands(1)%cleanup_text, 'echo cleanup 1', 'lifecycle cleanup command 1')
  call check_char(opts%commands(2)%cleanup_text, 'echo cleanup 2', 'lifecycle cleanup command 2')
  call check_char(opts%commands(1)%conclude_text, 'echo con 1', 'lifecycle conclude command 1')
  call check_char(opts%commands(2)%conclude_text, 'echo con 2', 'lifecycle conclude command 2')

  call parse_cli([arg('-s'), arg('echo setup'), arg('-p'), arg('echo prep'), &
                  arg('-C'), arg('echo con'), arg('-c'), arg('echo cleanup'), &
                  arg('--env'), arg('LIFE={x}'), arg('-L'), arg('x'), arg('1,2'), &
                  arg('-i'), arg('--show-output'), arg('--runs'), arg('2'), arg('true')], &
                 opts, status, message)
  call check_int(status, 0, 'lifecycle options coexist: parse status 0')
  call check_int(opts%runs, 2, 'lifecycle options coexist: runs 2')
  call check_true(opts%commands(1)%has_setup, 'lifecycle options coexist: setup command 1')
  call check_true(opts%commands(1)%has_prepare, 'lifecycle options coexist: prepare command 1')
  call check_true(opts%commands(1)%has_conclude, 'lifecycle options coexist: conclude command 1')
  call check_true(opts%commands(1)%has_cleanup, 'lifecycle options coexist: cleanup command 1')
  call check_int(size(opts%commands), 2, 'lifecycle options coexist: two commands')
  call check_env(opts%commands(1)%env, 'LIFE', '1', 'lifecycle options coexist: env 1')
  call check_env(opts%commands(2)%env, 'LIFE', '2', 'lifecycle options coexist: env 2')
  call check_char(opts%commands(2)%setup_text, 'echo setup', &
                  'lifecycle options coexist: setup same for all')

  call check_true(index(usage_text(), '--setup') > 0, 'usage lists --setup')
  call check_true(index(usage_text(), '--conclude') > 0, 'usage lists --conclude')
  call check_true(index(usage_text(), '--cleanup') > 0, 'usage lists --cleanup')
  call check_true(index(usage_text(), '-s, --setup') > 0, 'usage lists -s')
  call check_true(index(usage_text(), '-C, --conclude') > 0, 'usage lists -C')
  call check_true(index(usage_text(), '-c, --cleanup') > 0, 'usage lists -c')

  call parse_cli([arg('--runs=5'), arg('true')], opts, status, message)
  call check_int(status, 0, '--runs=5 status 0')
  call check_int(opts%runs, 5, '--runs=5 runs 5')
  call parse_cli([arg('--warmup=2'), arg('true')], opts, status, message)
  call check_int(status, 0, '--warmup=2 status 0')
  call check_int(opts%warmup, 2, '--warmup=2 warmup 2')
  call parse_cli([arg('--runs=0'), arg('true')], opts, status, message)
  call check_int(status, 2, '--runs=0 exits 2')
  call parse_cli([arg('--runs=abc'), arg('true')], opts, status, message)
  call check_int(status, 2, '--runs=abc exits 2')
  call parse_cli([arg('--runs='), arg('true')], opts, status, message)
  call check_int(status, 2, '--runs= empty exits 2')
  call parse_cli([arg('--warmup=-1'), arg('true')], opts, status, message)
  call check_int(status, 2, '--warmup=-1 exits 2')
  call parse_cli([arg('--warmup='), arg('true')], opts, status, message)
  call check_int(status, 2, '--warmup= empty exits 2')

  call parse_cli([arg('--export-json=out.json'), arg('--export-csv=out.csv'), &
                  arg('--export-markdown=out.md'), arg('true')], opts, status, message)
  call check_int(status, 0, 'export equals forms status 0')
  call check_char(opts%export_json, 'out.json', '--export-json= value')
  call check_char(opts%export_csv, 'out.csv', '--export-csv= value')
  call check_char(opts%export_markdown, 'out.md', '--export-markdown= value')
  call parse_cli([arg('--export-json='), arg('true')], opts, status, message)
  call check_int(status, 2, '--export-json= empty exits 2')
  call parse_cli([arg('--export-csv='), arg('true')], opts, status, message)
  call check_int(status, 2, '--export-csv= empty exits 2')
  call parse_cli([arg('--export-markdown='), arg('true')], opts, status, message)
  call check_int(status, 2, '--export-markdown= empty exits 2')
  call parse_cli([arg('--export-json=-'), arg('true')], opts, status, message)
  call check_int(status, 2, '--export-json= dash exits 2')
  call parse_cli([arg('--export-csv=-'), arg('true')], opts, status, message)
  call check_int(status, 2, '--export-csv= dash exits 2')
  call parse_cli([arg('--export-markdown=-'), arg('true')], opts, status, message)
  call check_int(status, 2, '--export-markdown= dash exits 2')
  call parse_cli([arg('--export-json=a.json'), arg('--export-json=b.json'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated --export-json= exits 2')
  call parse_cli([arg('--export-csv=a.csv'), arg('--export-csv=b.csv'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated --export-csv= exits 2')
  call parse_cli([arg('--export-markdown=a.md'), arg('--export-markdown=b.md'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, 'repeated --export-markdown= exits 2')
  call parse_cli([arg('--export-json=a.json'), arg('--export-json'), arg('b.json'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, 'mixed --export-json and --export-json= exits 2')
  call parse_cli([arg('-r=5'), arg('true')], opts, status, message)
  call check_int(status, 2, '-r= equals form exits 2')
  call parse_cli([arg('-w=2'), arg('true')], opts, status, message)
  call check_int(status, 2, '-w= equals form exits 2')

  call parse_cli([arg('-n'), arg('label'), arg('true')], opts, status, message)
  call check_int(status, 0, '-n name status 0')
  call check_int(size(opts%command_names), 1, '-n name raw count 1')
  call check_char(opts%command_names(1)%s, 'label', '-n name raw value')
  call check_true(allocated(opts%commands(1)%name), '-n name substituted allocated')
  call check_char(opts%commands(1)%name, 'label', '-n name substituted value')
  call check_char(opts%commands(1)%display_text, 'label', '-n name display text')
  call check_char(opts%commands(1)%text, 'true', '-n name command text unchanged')
  call parse_cli([arg('--command-name'), arg('long label'), arg('true')], &
                 opts, status, message)
  call check_int(status, 0, '--command-name status 0')
  call check_char(opts%commands(1)%name, 'long label', '--command-name value')
  call parse_cli([arg('--command-name=equals label'), arg('true')], opts, status, message)
  call check_int(status, 0, '--command-name= status 0')
  call check_char(opts%commands(1)%name, 'equals label', '--command-name= value')
  call parse_cli([arg('--command-name='), arg('true')], opts, status, message)
  call check_int(status, 0, '--command-name= empty status 0')
  call check_true(allocated(opts%commands(1)%name), &
                  '--command-name= empty name allocated')
  call check_char(opts%commands(1)%name, '', '--command-name= empty name value')
  call check_char(opts%commands(1)%display_text, '', '--command-name= empty display')
  call parse_cli([arg('-n'), arg(''), arg('true')], opts, status, message)
  call check_int(status, 0, '-n empty value status 0')
  call check_char(opts%commands(1)%name, '', '-n empty value name')
  call parse_cli([arg('-n')], opts, status, message)
  call check_int(status, 2, 'missing -n value exits 2')
  call parse_cli([arg('--command-name')], opts, status, message)
  call check_int(status, 2, 'missing --command-name value exits 2')
  call parse_cli([arg('-n=label'), arg('true')], opts, status, message)
  call check_int(status, 2, '-n= equals form exits 2')

  call parse_cli([arg('-n'), arg('first'), arg('-n'), arg('second'), &
                  arg('true'), arg('true')], opts, status, message)
  call check_int(status, 0, 'two names two commands status 0')
  call check_char(opts%commands(1)%name, 'first', 'two names first')
  call check_char(opts%commands(2)%name, 'second', 'two names second')
  call parse_cli([arg('-n'), arg('only'), arg('true'), arg('true')], &
                 opts, status, message)
  call check_int(status, 0, 'one name two commands status 0')
  call check_char(opts%commands(1)%display_text, 'only', &
                  'one name two commands first display')
  call check_false(allocated(opts%commands(2)%name), &
                   'one name two commands second unnamed')
  call check_char(opts%commands(2)%display_text, 'true', &
                  'one name two commands second display')
  call parse_cli([arg('-n'), arg('a'), arg('-n'), arg('b'), arg('-n'), arg('c'), &
                  arg('true'), arg('true')], opts, status, message)
  call check_int(status, 2, 'more names than commands exits 2')

  call parse_cli([arg('-L'), arg('x'), arg('1,2'), arg('-n'), arg('same'), &
                  arg('true')], opts, status, message)
  call check_int(status, 0, 'one name parameter list status 0')
  call check_int(size(opts%commands), 2, 'one name parameter list count 2')
  call check_char(opts%commands(1)%name, 'same', 'one name parameter list first name')
  call check_char(opts%commands(2)%name, 'same', 'one name parameter list second name')
  call check_char(opts%commands(1)%display_text, 'same (x = 1)', &
                  'one name parameter list first display suffix')
  call check_char(opts%commands(2)%display_text, 'same (x = 2)', &
                  'one name parameter list second display suffix')
  call parse_cli([arg('-L'), arg('x'), arg('1,2'), arg('-n'), arg('n{x}'), &
                  arg('echo {x}')], opts, status, message)
  call check_int(status, 0, 'placeholder name parameter list status 0')
  call check_char(opts%commands(1)%name, 'n1', 'placeholder name first')
  call check_char(opts%commands(2)%name, 'n2', 'placeholder name second')
  call check_char(opts%commands(1)%display_text, 'n1', &
                  'placeholder name first display no suffix')
  call check_char(opts%commands(2)%display_text, 'n2', &
                  'placeholder name second display no suffix')
  call parse_cli([arg('-L'), arg('x'), arg('1,2'), arg('-n'), arg('one'), &
                  arg('-n'), arg('two'), arg('true')], opts, status, message)
  call check_int(status, 0, 'two names two expanded commands status 0')
  call check_char(opts%commands(1)%name, 'one', 'two names expanded first')
  call check_char(opts%commands(2)%name, 'two', 'two names expanded second')
  call parse_cli([arg('-L'), arg('x'), arg('1,2'), arg('-n'), arg('one'), &
                  arg('-n'), arg('two'), arg('-n'), arg('three'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, 'three names two expanded commands exits 2')
  call parse_cli([arg('-L'), arg('x'), arg('1,2'), arg('-n'), arg('a'), &
                  arg('-n'), arg('b'), arg('true'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, 'two names four expanded commands exits 2')
  call parse_cli([arg('-P'), arg('n'), arg('1'), arg('2'), arg('-n'), &
                  arg('scan-{n}'), arg('echo {n}')], opts, status, message)
  call check_int(status, 0, 'scan placeholder name status 0')
  call check_int(size(opts%commands), 2, 'scan placeholder name count 2')
  call check_char(opts%commands(1)%name, 'scan-1', 'scan placeholder name first')
  call check_char(opts%commands(2)%name, 'scan-2', 'scan placeholder name second')
  call parse_cli([arg('-P'), arg('n'), arg('1'), arg('2'), arg('-n'), &
                  arg('a'), arg('-n'), arg('b'), arg('-n'), arg('c'), &
                  arg('true')], opts, status, message)
  call check_int(status, 2, 'three names two scan commands exits 2')

  call parse_cli([arg('--parameter-scan=n'), arg('1'), arg('2'), arg('true')], &
                 opts, status, message)
  call check_int(status, 2, '--parameter-scan= still exits 2')
  call parse_cli([arg('--show-output=true'), arg('true')], opts, status, message)
  call check_int(status, 2, '--show-output= still exits 2')

  call parse_integer('42', value, ios)
  call check_int(ios, 0, 'parse_integer 42 succeeds')
  call check_int(value, 42, 'parse_integer 42 = 42')
  call parse_integer('-7', value, ios)
  call check_int(ios, 0, 'parse_integer -7 succeeds')
  call check_int(value, -7, 'parse_integer -7 = -7')
  call parse_integer('+3', value, ios)
  call check_int(ios, 0, 'parse_integer +3 succeeds')
  call check_int(value, 3, 'parse_integer +3 = 3')
  call parse_integer('', value, ios)
  call check_true(ios /= 0, 'parse_integer empty fails')
  call parse_integer('5x', value, ios)
  call check_true(ios /= 0, 'parse_integer trailing junk fails')
  call parse_integer('2147483648', value, ios)
  call check_true(ios /= 0, 'parse_integer overflow fails')

  if (failures > 0) then
     write(error_unit, '(A,I0,A)') 'FAILED: ', failures, ' CLI assertion(s)'
     stop 1
  end if
  write(output_unit, '(A)') 'passed: CLI flag parsing'

contains

  subroutine check_env(assignments, name, expected, label)
    type(env_assignment_t), intent(in) :: assignments(:)
    character(len=*), intent(in) :: name, expected, label
    character(len=:), allocatable :: found_value
    logical :: found
    integer :: i

    found = .false.
    found_value = ''
    do i = 1, size(assignments)
       if (assignments(i)%name == name) then
          found_value = assignments(i)%value
          found = .true.
          exit
       end if
    end do
    if (.not. found) then
       write(error_unit, '(A,A)') 'FAIL: ', label
       write(error_unit, '(A,A,A)') '  missing name [', name, ']'
       failures = failures + 1
    else if (found_value /= expected) then
       write(error_unit, '(A,A)') 'FAIL: ', label
       write(error_unit, '(A,A,A,A,A,A)') '  actual=[', found_value, &
            '] expected=[', expected // ']'
       failures = failures + 1
    else
       write(output_unit, '(A)') 'ok: ' // label
    end if
  end subroutine check_env

  function arg(text) result(value)
    character(len=*), intent(in) :: text
    type(string_t) :: value
    value%s = text
  end function arg

  subroutine check_int(actual, expected, label)
    integer, intent(in) :: actual, expected
    character(len=*), intent(in) :: label
    if (actual == expected) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,I0,A,I0)') 'FAIL: ', label, &
             ' actual=', actual, ' expected=', expected
       failures = failures + 1
    end if
  end subroutine check_int

  subroutine check_char(actual, expected, label)
    character(len=*), intent(in) :: actual, expected, label
    if (actual == expected) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A,A,A,A,A)') 'FAIL: ', label, &
             ' actual=[', actual, '] expected=[', expected // ']'
       failures = failures + 1
    end if
  end subroutine check_char

  subroutine check_true(condition, label)
    logical, intent(in) :: condition
    character(len=*), intent(in) :: label
    if (condition) then
       write(output_unit, '(A)') 'ok: ' // label
    else
       write(error_unit, '(A,A)') 'FAIL: ', label
       failures = failures + 1
    end if
  end subroutine check_true

  subroutine check_false(condition, label)
    logical, intent(in) :: condition
    character(len=*), intent(in) :: label
    call check_true(.not. condition, label)
  end subroutine check_false

end program test_cli
