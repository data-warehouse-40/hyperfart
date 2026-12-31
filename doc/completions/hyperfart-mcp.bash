# bash completion for hyperfart-mcp

_hyperfart_mcp() {
    local cur prev
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"

    local all_options="--help --version"

    if [[ "$cur" == -* ]]; then
        COMPREPLY=( $(compgen -W "$all_options" -- "$cur") )
    fi
}

complete -F _hyperfart_mcp hyperfart-mcp
