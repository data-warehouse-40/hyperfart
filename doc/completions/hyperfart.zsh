#compdef hyperfart

_hyperfart() {
    _arguments -s \
        '--metrics[Select performance metrics]:metrics:(default time all time_wall_clock time_cpu time_user time_system memory_peak_resident cpu_cycles instructions cache_references cache_misses branch_misses)' \
        '(-w --warmup)'{-w,--warmup}'[Perform NUM warmup runs (default: 0)]:runs:' \
        '(-m --min-runs)'{-m,--min-runs}'[Perform at least NUM runs for each command (default: 10)]:runs:' \
        '(-M --max-runs)'{-M,--max-runs}'[Perform at most NUM runs for each command (default: no limit)]:runs:' \
        '(-r --runs)'{-r,--runs}'[Perform exactly NUM runs for each command]:runs:' \
        '--env[Set environment overrides]:assignments:' \
        '(-s --setup)'{-s,--setup}'[Execute CMD once per expanded benchmark before warmup and prepare]:command:' \
        '(-p --prepare)'{-p,--prepare}'[Run CMD before each run]:command:' \
        '(-C --conclude)'{-C,--conclude}'[Run CMD after each run]:command:' \
        '(-c --cleanup)'{-c,--cleanup}'[Execute CMD once per expanded benchmark after the recorded runs]:command:' \
        '(-P --parameter-scan)'{-P,--parameter-scan}'[Scan a parameter range]:arguments:' \
        '(-D --parameter-step-size)'{-D,--parameter-step-size}'[Set the parameter scan step]:step:' \
        '(-L --parameter-list)'{-L,--parameter-list}'[Scan a parameter value list]:arguments:' \
        '--shell[Set the shell for benchmarked commands (default: none)]:shell:(default none)' \
        '(-S)'{-S}'[An alias for --shell=default]' \
        '(-N)'{-N}'[An alias for --shell=none]' \
        '(-i --ignore-failure)'{-i,--ignore-failure}'[Ignore benchmark failures]:mode:(all-non-zero)' \
        '--style[Set the console output style (default: auto)]:style:(auto basic full nocolor color none)' \
        '--export-asciidoc[Export an AsciiDoc table]:file:_files' \
        '--export-csv[Export a CSV table]:file:_files' \
        '--export-json[Export JSON results]:file:_files' \
        '--export-markdown[Export a Markdown table]:file:_files' \
        '--export-orgmode[Export an org-mode table]:file:_files' \
        '--show-output[Print benchmark output]' \
        '--output[Control benchmark output redirection]:where:_files' \
        '--input[Control benchmark input]:where:_files' \
        '(-n --command-name)'{-n,--command-name}'[Name a benchmark command]:name:' \
        '(-h --help)'{-h,--help}'[Print help]' \
        '(-V --version)'{-V,--version}'[Print version]' \
        '*:command:'
}

_hyperfart "$@"
