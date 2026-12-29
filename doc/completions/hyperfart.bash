# bash completion for hyperfart

_hyperfart() {
    local cur prev
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"

    local all_options="--metrics --warmup --min-runs --max-runs --runs --env --setup --prepare --conclude --cleanup --parameter-scan --parameter-step-size --parameter-list --shell --ignore-failure --style --export-asciidoc --export-csv --export-json --export-markdown --export-orgmode --show-output --output --input --command-name --help --version -w -m -M -r -s -p -C -c -P -D -L -S -N -i -n -h -V"

    case "$prev" in
        --style)
            COMPREPLY=( $(compgen -W "auto basic full nocolor color none" -- "$cur") )
            return 0
            ;;
        --ignore-failure|-i)
            COMPREPLY=( $(compgen -W "all-non-zero" -- "$cur") )
            return 0
            ;;
        --metrics)
            COMPREPLY=( $(compgen -W "default time all time_wall_clock time_cpu time_user time_system memory_peak_resident cpu_cycles instructions cache_references cache_misses branch_misses" -- "$cur") )
            return 0
            ;;
        --export-asciidoc|--export-csv|--export-json|--export-markdown|--export-orgmode|--input)
            COMPREPLY=( $(compgen -f -- "$cur") )
            return 0
            ;;
        --output)
            COMPREPLY=( $(compgen -W "null pipe inherit" -- "$cur") )
            COMPREPLY+=( $(compgen -f -- "$cur") )
            return 0
            ;;
        -w|--warmup|-m|--min-runs|-M|--max-runs|-r|--runs|-s|--setup|-p|--prepare|-C|--conclude|-c|--cleanup|-P|--parameter-scan|-D|--parameter-step-size|-L|--parameter-list|--shell|-n|--command-name|--env)
            return 0
            ;;
    esac

    if [[ "$cur" == -* ]]; then
        COMPREPLY=( $(compgen -W "$all_options" -- "$cur") )
    fi
}

complete -F _hyperfart hyperfart
