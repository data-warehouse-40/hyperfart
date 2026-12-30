# fish completion for hyperfart

complete -c hyperfart -f
complete -c hyperfart -l metrics -d 'Select performance metrics' -r -a 'default time all time_wall_clock time_cpu time_user time_system memory_peak_resident cpu_cycles instructions cache_references cache_misses branch_misses'
complete -c hyperfart -s w -l warmup -d 'Perform NUM warmup runs (default: 0)' -r
complete -c hyperfart -s m -l min-runs -d 'Perform at least NUM runs for each command (default: 10)' -r
complete -c hyperfart -s M -l max-runs -d 'Perform at most NUM runs for each command (default: no limit)' -r
complete -c hyperfart -s r -l runs -d 'Perform exactly NUM runs for each command' -r
complete -c hyperfart -l env -d 'Set environment overrides' -r
complete -c hyperfart -s s -l setup -d 'Execute CMD once per expanded benchmark before warmup and prepare' -r
complete -c hyperfart -s p -l prepare -d 'Run CMD before each run' -r
complete -c hyperfart -s C -l conclude -d 'Run CMD after each run' -r
complete -c hyperfart -s c -l cleanup -d 'Execute CMD once per expanded benchmark after the recorded runs' -r
complete -c hyperfart -s P -l parameter-scan -d 'Scan a parameter range' -r
complete -c hyperfart -s D -l parameter-step-size -d 'Set the parameter scan step' -r
complete -c hyperfart -s L -l parameter-list -d 'Scan a parameter value list' -r
complete -c hyperfart -l shell -d 'Set the shell for benchmarked commands (default: none)' -r -a 'default none'
complete -c hyperfart -s S -d 'An alias for --shell=default'
complete -c hyperfart -s N -d 'An alias for --shell=none'
complete -c hyperfart -s i -l ignore-failure -d 'Ignore benchmark failures' -a 'all-non-zero'
complete -c hyperfart -l style -d 'Set the console output style (default: auto)' -r -a 'auto basic full nocolor color none'
complete -c hyperfart -l export-asciidoc -d 'Export an AsciiDoc table' -r -F
complete -c hyperfart -l export-csv -d 'Export a CSV table' -r -F
complete -c hyperfart -l export-json -d 'Export JSON results' -r -F
complete -c hyperfart -l export-markdown -d 'Export a Markdown table' -r -F
complete -c hyperfart -l export-orgmode -d 'Export an org-mode table' -r -F
complete -c hyperfart -l show-output -d 'Print benchmark output'
complete -c hyperfart -l output -d 'Control benchmark output redirection' -r -F
complete -c hyperfart -l input -d 'Control benchmark input' -r -F
complete -c hyperfart -s n -l command-name -d 'Name a benchmark command' -r
complete -c hyperfart -s h -l help -d 'Print help'
complete -c hyperfart -s V -l version -d 'Print version'
