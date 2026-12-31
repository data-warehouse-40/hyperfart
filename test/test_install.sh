#!/bin/sh
set -u

failures=0

pass() {
    printf 'ok: %s\n' "$1"
}

fail() {
    printf 'FAIL: %s\n' "$1" >&2
    failures=$((failures + 1))
}

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$script_dir/.." && pwd)

work=$(mktemp -d) || exit 1
trap 'rm -rf "$work"' EXIT HUP INT TERM

stage="$work/stage"
prefix=/usr
installed_bin="$stage$prefix/bin/hyperfart"
installed_plot="$stage$prefix/bin/hyperfart-plot"
installed_mcp="$stage$prefix/bin/hyperfart-mcp"
installed_man="$stage$prefix/share/man/man1/hyperfart.1"
installed_plot_man="$stage$prefix/share/man/man1/hyperfart-plot.1"
installed_mcp_man="$stage$prefix/share/man/man1/hyperfart-mcp.1"
installed_bash="$stage$prefix/share/bash-completion/completions/hyperfart"
installed_plot_bash="$stage$prefix/share/bash-completion/completions/hyperfart-plot"
installed_mcp_bash="$stage$prefix/share/bash-completion/completions/hyperfart-mcp"
installed_zsh="$stage$prefix/share/zsh/site-functions/_hyperfart"
installed_plot_zsh="$stage$prefix/share/zsh/site-functions/_hyperfart-plot"
installed_mcp_zsh="$stage$prefix/share/zsh/site-functions/_hyperfart-mcp"
installed_fish="$stage$prefix/share/fish/vendor_completions.d/hyperfart.fish"
installed_plot_fish="$stage$prefix/share/fish/vendor_completions.d/hyperfart-plot.fish"
installed_mcp_fish="$stage$prefix/share/fish/vendor_completions.d/hyperfart-mcp.fish"

run_install() {
    env -u MAKEFLAGS -u MFLAGS make -C "$root" install \
        DESTDIR="$stage" PREFIX="$prefix" \
        >"$work/install.out" 2>"$work/install.err"
}

if run_install; then
    pass "make install exits 0 under DESTDIR/PREFIX"
    install_ok=1
else
    rc=$?
    fail "make install exited $rc"
    sed -n '1,20p' "$work/install.err" >&2
    install_ok=0
fi

if [ "$install_ok" -eq 1 ]; then
    check_file() {
        label=$1
        path=$2
        expected_mode=$3
        if [ ! -f "$path" ]; then
            fail "$label missing at $path"
            return
        fi
        mode=$(stat -c '%a' "$path")
        if [ "$mode" = "$expected_mode" ]; then
            pass "$label installed with mode $expected_mode"
        else
            fail "$label mode is $mode (expected $expected_mode)"
        fi
    }

    check_file "binary" "$installed_bin" 755
    check_file "plot binary" "$installed_plot" 755
    check_file "mcp binary" "$installed_mcp" 755
    check_file "man page" "$installed_man" 644
    check_file "plot man page" "$installed_plot_man" 644
    check_file "mcp man page" "$installed_mcp_man" 644
    check_file "bash completion" "$installed_bash" 644
    check_file "plot bash completion" "$installed_plot_bash" 644
    check_file "mcp bash completion" "$installed_mcp_bash" 644
    check_file "zsh completion" "$installed_zsh" 644
    check_file "plot zsh completion" "$installed_plot_zsh" 644
    check_file "mcp zsh completion" "$installed_mcp_zsh" 644
    check_file "fish completion" "$installed_fish" 644
    check_file "plot fish completion" "$installed_plot_fish" 644
    check_file "mcp fish completion" "$installed_mcp_fish" 644

    compare_file() {
        label=$1
        source_path=$2
        installed_path=$3
        if [ -f "$installed_path" ] && cmp -s "$source_path" "$installed_path"; then
            pass "$label matches source bytes"
        else
            fail "$label differs from $source_path"
        fi
    }

    compare_file "binary" "$root/bin/hyperfart" "$installed_bin"
    compare_file "plot binary" "$root/bin/hyperfart-plot" "$installed_plot"
    compare_file "mcp binary" "$root/bin/hyperfart-mcp" "$installed_mcp"
    compare_file "man page" "$root/doc/hyperfart.1" "$installed_man"
    compare_file "plot man page" "$root/doc/hyperfart-plot.1" "$installed_plot_man"
    compare_file "mcp man page" "$root/doc/hyperfart-mcp.1" "$installed_mcp_man"
    compare_file "bash completion" "$root/doc/completions/hyperfart.bash" "$installed_bash"
    compare_file "plot bash completion" "$root/doc/completions/hyperfart-plot.bash" "$installed_plot_bash"
    compare_file "mcp bash completion" "$root/doc/completions/hyperfart-mcp.bash" "$installed_mcp_bash"
    compare_file "zsh completion" "$root/doc/completions/hyperfart.zsh" "$installed_zsh"
    compare_file "plot zsh completion" "$root/doc/completions/hyperfart-plot.zsh" "$installed_plot_zsh"
    compare_file "mcp zsh completion" "$root/doc/completions/hyperfart-mcp.zsh" "$installed_mcp_zsh"
    compare_file "fish completion" "$root/doc/completions/hyperfart.fish" "$installed_fish"
    compare_file "plot fish completion" "$root/doc/completions/hyperfart-plot.fish" "$installed_plot_fish"
    compare_file "mcp fish completion" "$root/doc/completions/hyperfart-mcp.fish" "$installed_mcp_fish"

    if [ -x "$installed_bin" ]; then
        version_out=$("$installed_bin" --version 2>"$work/version.err")
        version_rc=$?
        if [ "$version_rc" -eq 0 ] && [ "$version_out" = "hyperfart 0.1.0" ]; then
            pass "installed binary --version reports hyperfart 0.1.0"
        else
            fail "installed binary --version exited $version_rc with [$version_out]"
        fi
        "$installed_bin" --help >"$work/help.out" 2>"$work/help.err"
        help_rc=$?
        if [ "$help_rc" -eq 0 ] && grep -Fq 'Usage: hyperfart' "$work/help.out"; then
            pass "installed binary --help exits 0 and prints usage"
        else
            fail "installed binary --help exited $help_rc or omitted usage"
        fi
    else
        fail "installed binary is not executable"
    fi

    if [ -x "$installed_plot" ]; then
        plot_version_out=$("$installed_plot" --version 2>"$work/plot-version.err")
        plot_version_rc=$?
        if [ "$plot_version_rc" -eq 0 ] && [ "$plot_version_out" = "hyperfart-plot 0.1.0" ]; then
            pass "installed plot binary --version reports hyperfart-plot 0.1.0"
        else
            fail "installed plot binary --version exited $plot_version_rc with [$plot_version_out]"
        fi
        "$installed_plot" --help >"$work/plot-help.out" 2>"$work/plot-help.err"
        plot_help_rc=$?
        if [ "$plot_help_rc" -eq 0 ] && grep -Fq 'Usage: hyperfart-plot' "$work/plot-help.out"; then
            pass "installed plot binary --help exits 0 and prints usage"
        else
            fail "installed plot binary --help exited $plot_help_rc or omitted usage"
        fi
    else
        fail "installed plot binary is not executable"
    fi

    if [ -x "$installed_mcp" ]; then
        mcp_version_out=$("$installed_mcp" --version 2>"$work/mcp-version.err")
        mcp_version_rc=$?
        if [ "$mcp_version_rc" -eq 0 ] && [ "$mcp_version_out" = "hyperfart-mcp 0.1.0" ]; then
            pass "installed mcp binary --version reports hyperfart-mcp 0.1.0"
        else
            fail "installed mcp binary --version exited $mcp_version_rc with [$mcp_version_out]"
        fi
        "$installed_mcp" --help >"$work/mcp-help.out" 2>"$work/mcp-help.err"
        mcp_help_rc=$?
        if [ "$mcp_help_rc" -eq 0 ] && grep -Fq 'Usage: hyperfart-mcp' "$work/mcp-help.out"; then
            pass "installed mcp binary --help exits 0 and prints usage"
        else
            fail "installed mcp binary --help exited $mcp_help_rc or omitted usage"
        fi
    else
        fail "installed mcp binary is not executable"
    fi

    if run_install; then
        if cmp -s "$root/bin/hyperfart" "$installed_bin" && \
           cmp -s "$root/bin/hyperfart-plot" "$installed_plot" && \
           cmp -s "$root/bin/hyperfart-mcp" "$installed_mcp"; then
            pass "repeat install is idempotent"
        else
            fail "repeat install changed installed binary"
        fi
        if cmp -s "$root/doc/hyperfart.1" "$installed_man" && \
           cmp -s "$root/doc/hyperfart-plot.1" "$installed_plot_man" && \
           cmp -s "$root/doc/hyperfart-mcp.1" "$installed_mcp_man" && \
           cmp -s "$root/doc/completions/hyperfart.bash" "$installed_bash" && \
           cmp -s "$root/doc/completions/hyperfart-plot.bash" "$installed_plot_bash" && \
           cmp -s "$root/doc/completions/hyperfart-mcp.bash" "$installed_mcp_bash" && \
           cmp -s "$root/doc/completions/hyperfart.zsh" "$installed_zsh" && \
           cmp -s "$root/doc/completions/hyperfart-plot.zsh" "$installed_plot_zsh" && \
           cmp -s "$root/doc/completions/hyperfart-mcp.zsh" "$installed_mcp_zsh" && \
           cmp -s "$root/doc/completions/hyperfart.fish" "$installed_fish" && \
           cmp -s "$root/doc/completions/hyperfart-plot.fish" "$installed_plot_fish" && \
           cmp -s "$root/doc/completions/hyperfart-mcp.fish" "$installed_mcp_fish"; then
            pass "repeat install documentation is idempotent"
        else
            fail "repeat install changed installed documentation"
        fi
    else
        rc=$?
        fail "repeat make install exited $rc"
    fi
fi

if command -v bash >/dev/null 2>&1; then
    if bash -n "$root/doc/completions/hyperfart.bash" >/dev/null 2>"$work/bash-syntax.err"; then
        pass "bash completion syntax (bash -n)"
    else
        fail "bash completion syntax failed"
        sed -n '1,10p' "$work/bash-syntax.err" >&2
    fi
    if bash -n "$root/doc/completions/hyperfart-plot.bash" >/dev/null 2>"$work/plot-bash-syntax.err"; then
        pass "plot bash completion syntax (bash -n)"
    else
        fail "plot bash completion syntax failed"
        sed -n '1,10p' "$work/plot-bash-syntax.err" >&2
    fi
    if bash -n "$root/doc/completions/hyperfart-mcp.bash" >/dev/null 2>"$work/mcp-bash-syntax.err"; then
        pass "mcp bash completion syntax (bash -n)"
    else
        fail "mcp bash completion syntax failed"
        sed -n '1,10p' "$work/mcp-bash-syntax.err" >&2
    fi
else
    fail "bash is not installed"
fi

if command -v zsh >/dev/null 2>&1; then
    if zsh -n "$root/doc/completions/hyperfart.zsh" >/dev/null 2>"$work/zsh-syntax.err"; then
        pass "zsh completion syntax (zsh -n)"
    else
        fail "zsh completion syntax failed"
        sed -n '1,10p' "$work/zsh-syntax.err" >&2
    fi
    if zsh -n "$root/doc/completions/hyperfart-plot.zsh" >/dev/null 2>"$work/plot-zsh-syntax.err"; then
        pass "plot zsh completion syntax (zsh -n)"
    else
        fail "plot zsh completion syntax failed"
        sed -n '1,10p' "$work/plot-zsh-syntax.err" >&2
    fi
    if zsh -n "$root/doc/completions/hyperfart-mcp.zsh" >/dev/null 2>"$work/mcp-zsh-syntax.err"; then
        pass "mcp zsh completion syntax (zsh -n)"
    else
        fail "mcp zsh completion syntax failed"
        sed -n '1,10p' "$work/mcp-zsh-syntax.err" >&2
    fi
else
    printf 'skip: zsh completion syntax (zsh not installed)\n'
fi

if command -v fish >/dev/null 2>&1; then
    if fish -n "$root/doc/completions/hyperfart.fish" >/dev/null 2>"$work/fish-syntax.err"; then
        pass "fish completion syntax (fish -n)"
    else
        fail "fish completion syntax failed"
        sed -n '1,10p' "$work/fish-syntax.err" >&2
    fi
    if fish -n "$root/doc/completions/hyperfart-plot.fish" >/dev/null 2>"$work/plot-fish-syntax.err"; then
        pass "plot fish completion syntax (fish -n)"
    else
        fail "plot fish completion syntax failed"
        sed -n '1,10p' "$work/plot-fish-syntax.err" >&2
    fi
    if fish -n "$root/doc/completions/hyperfart-mcp.fish" >/dev/null 2>"$work/mcp-fish-syntax.err"; then
        pass "mcp fish completion syntax (fish -n)"
    else
        fail "mcp fish completion syntax failed"
        sed -n '1,10p' "$work/mcp-fish-syntax.err" >&2
    fi
else
    printf 'skip: fish completion syntax (fish not installed)\n'
fi

if [ "$failures" -gt 0 ]; then
    printf 'FAILED: %s install target check(s)\n' "$failures" >&2
    exit 1
fi
printf 'passed: install target checks\n'
