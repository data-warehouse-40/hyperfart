# bash completion for hyperfart-plot

_hyperfart_plot() {
    local cur prev
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"

    local all_options="--metric --reference-metrics --time-unit --histogram --log-count --bins --min --t-min --max --t-max --progression -w --moving-average-width --no-moving-average --whisker --sort-by --comparison --parametrized --log-x --log-y --log-time --labels --benchmark-names --titles --percentiles --svg --html --title --summary-json --help --version"

    case "$prev" in
        --time-unit)
            COMPREPLY=( $(compgen -W "second millisecond" -- "$cur") )
            return 0
            ;;
        --sort-by)
            COMPREPLY=( $(compgen -W "median" -- "$cur") )
            return 0
            ;;
        --svg|--html|--summary-json)
            COMPREPLY=( $(compgen -f -- "$cur") )
            return 0
            ;;
        --metric|--bins|--min|--t-min|--max|--t-max|-w|--moving-average-width|--labels|--benchmark-names|--titles|--title)
            return 0
            ;;
    esac

    if [[ "$cur" == -* ]]; then
        COMPREPLY=( $(compgen -W "$all_options" -- "$cur") )
    else
        COMPREPLY=( $(compgen -f -- "$cur") )
    fi
}

complete -F _hyperfart_plot hyperfart-plot
