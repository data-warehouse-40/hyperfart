#!/usr/bin/env python3
"""Verify documentation links, option lists, and differential report consistency."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USAGE_PATH = ROOT / "docs" / "usage.md"
REPORT_PATH = ROOT / "bench" / "differential-linux-x86_64.json"
CLASSIFICATION_PATH = ROOT / "test" / "differential_divergence_classification.json"
COMPATIBILITY_PATH = ROOT / "docs" / "compatibility.md"
CLASSIFICATION_SCHEMA = "differential-divergence-classification/v1"
CLASSIFICATION_REPORT = "bench/differential-linux-x86_64.json"
CLASSIFICATION_EXCEPTION_SOURCE = "docs/compatibility.md"
CLASS_REQUIRED_FIELDS = ("label", "doc_markers", "owner", "reproducer", "trigger", "status")
MAN_PAGE_PATH = ROOT / "doc" / "hyperfart.1"
COMPLETION_PATHS = (
    ROOT / "doc" / "completions" / "hyperfart.bash",
    ROOT / "doc" / "completions" / "hyperfart.zsh",
    ROOT / "doc" / "completions" / "hyperfart.fish",
)
PLOT_MAN_PAGE_PATH = ROOT / "doc" / "hyperfart-plot.1"
PLOT_COMPLETION_PATHS = (
    ROOT / "doc" / "completions" / "hyperfart-plot.bash",
    ROOT / "doc" / "completions" / "hyperfart-plot.zsh",
    ROOT / "doc" / "completions" / "hyperfart-plot.fish",
)
EXPECTED_PLOT_LONG_OPTIONS = 30
EXPECTED_PLOT_SHORT_OPTIONS = ("-w",)
MCP_MAN_PAGE_PATH = ROOT / "doc" / "hyperfart-mcp.1"
MCP_COMPLETION_PATHS = (
    ROOT / "doc" / "completions" / "hyperfart-mcp.bash",
    ROOT / "doc" / "completions" / "hyperfart-mcp.zsh",
    ROOT / "doc" / "completions" / "hyperfart-mcp.fish",
)
EXPECTED_MCP_LONG_OPTIONS = ("--help", "--version")
MCP_COMPLETION_REQUIREMENTS = {
    "--help": ("exit 0",),
    "--version": ("0.1.0", "exit 0"),
}
MAIN_COMPLETION_REQUIREMENTS = {
    "-w": ("default: 0",),
    "--warmup": ("default: 0",),
    "--min-runs": ("default: 10",),
    "--max-runs": ("default: no limit",),
    "--setup": ("once per expanded benchmark",),
    "--cleanup": ("once per expanded benchmark",),
    "--style": ("default: auto",),
    "--shell": ("default: none",),
}
PLOT_COMPLETION_REQUIREMENTS = {
    "--metric": ("default: primary_metric",),
    "--reference-metrics": ("10 metrics",),
    "--time-unit": ("time_*", "seconds or milliseconds"),
    "--bins": ("1..100", "default: 10"),
    "--min": ("default: data minimum",),
    "--t-min": ("default: data minimum",),
    "--max": ("default: data maximum",),
    "--t-max": ("default: data maximum",),
    "--moving-average-width": ("1..10000", "default: samples/5"),
    "--sort-by": ("requires --whisker",),
    "--log-x": ("requires --parametrized",),
    "--log-y": ("requires --parametrized",),
    "--log-time": ("requires --parametrized",),
    "--title": ("requires --svg or --html",),
    "--summary-json": ("to FILE",),
    "--labels": ("one per result",),
    "--benchmark-names": ("one per file",),
    "--titles": ("one per file",),
    "--svg": ("to FILE",),
    "--html": ("to FILE",),
    "--help": ("exit 0",),
    "--version": ("0.1.0", "exit 0"),
}

EXPECTED_REFERENCE = {
    "commit": "c5161524980522320c7d3425e714cc0965a869a5",
    "version": "hyperfine 2.0.0",
    "size_bytes": 1390536,
    "sha256": "81e263a26efbf299e28cbc01b23d4542643782d6616102f0775694bd8e634daf",
}
ALLOWED_STATUSES = ("match", "diverge", "unavailable")
DOCUMENTED_ONLY_OPTIONS = (
    "--debug-mode",
    "--min-benchmarking-time",
    "--reference",
)
FORBIDDEN_OPTIONS = DOCUMENTED_ONLY_OPTIONS
REQUIRED_MAN_SECTIONS = (
    "NAME",
    "SYNOPSIS",
    "DESCRIPTION",
    "OPTIONS",
    "EXIT STATUS",
    "ENVIRONMENT",
    "EXAMPLES",
    "SEE ALSO",
)
SHELL_ALIASES = ("-S", "-N")
REQUIRED_TOP_LEVEL = ("harness", "reference", "candidate", "host", "summary")
LINK_RE = re.compile(r"\[[^\[\]]*\]\(([^)\n]+)\)", re.DOTALL)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
HELP_OPTION_RE = re.compile(r"^ {2,6}(?:-[A-Za-z0-9],\s+)?--([a-z][a-z0-9-]*)")
SHORT_OPTION_HELP_RE = re.compile(r"^  (-[A-Za-z0-9])(?:,|\s|$)")
LONG_OPTION_RE = re.compile(r"--[a-z][a-z0-9-]*")
ARCHIVE_POLICY_MARKER = "**Archive policy.**"
ARCHIVE_BEGIN_MARKER = "> **Archived historical records begin.**"
ARCHIVE_END_MARKER = "> **End of archived historical records.**"
ARCHIVE_RESUME_MARKER = "> **Archived historical records resume.**"
BENCH_ARCHIVE_MARKER = "> Historical measurement record (archived)."
ARCHIVE_DOCS = (
    "docs/measurement.md",
    "docs/hyperfine-parity-plan.md",
)


def mask_fenced_code(text):
    """Replace fenced code block contents with spaces, preserving newlines."""
    masked = []
    in_fence = False
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            masked.append(re.sub(r"[^\n]", " ", line))
        elif in_fence:
            masked.append(re.sub(r"[^\n]", " ", line))
        else:
            masked.append(line)
    return "".join(masked)


def heading_anchor(heading):
    """Compute a GitHub-style anchor from heading text."""
    text = heading.replace("`", "").lower()
    chars = []
    for ch in text:
        if ch.isalnum() or ch in " _-":
            chars.append(ch)
    return "".join(chars).replace(" ", "-")


def markdown_anchors(text):
    """Return heading and explicit id anchors for a markdown document."""
    masked = mask_fenced_code(text)
    anchors = set()
    counts = Counter()
    for line in masked.splitlines():
        match = HEADING_RE.match(line)
        if not match:
            continue
        base = heading_anchor(match.group(2))
        occurrence = counts[base]
        counts[base] += 1
        anchors.add(base if occurrence == 0 else "%s-%d" % (base, occurrence))
    for match in re.finditer(r"<a\s+[^>]*\bid=[\"']([^\"']+)[\"']", masked, re.IGNORECASE):
        anchors.add(match.group(1))
    return anchors


def check_markdown_links():
    files = [ROOT / "README.md"] + sorted((ROOT / "docs").glob("*.md"))
    failures = []
    anchor_cache = {}
    links_checked = 0
    anchors_checked = 0

    def get_anchors(path):
        if path not in anchor_cache:
            anchor_cache[path] = markdown_anchors(path.read_text(encoding="utf-8"))
        return anchor_cache[path]

    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        masked = mask_fenced_code(text)
        for match in LINK_RE.finditer(masked):
            raw = match.group(1).strip()
            if raw.startswith("<") and ">" in raw:
                target = raw[1:raw.index(">")]
            else:
                parts = raw.split()
                target = parts[0] if parts else raw
            if not target:
                continue
            lowered = target.lower()
            if lowered.startswith(("http://", "https://", "mailto:")):
                continue
            links_checked += 1
            line_number = masked.count("\n", 0, match.start()) + 1
            if "#" in target:
                path_part, anchor = target.split("#", 1)
            else:
                path_part, anchor = target, ""
            if path_part:
                target_path = Path(path_part)
                if not target_path.is_absolute():
                    target_path = path.parent / target_path
                target_path = target_path.resolve()
            else:
                target_path = path.resolve()
            if not target_path.exists():
                failures.append(
                    "%s:%d: missing link target '%s'" % (rel, line_number, target)
                )
                continue
            if anchor and target_path.suffix.lower() == ".md":
                anchors_checked += 1
                if anchor not in get_anchors(target_path):
                    target_rel = target_path.relative_to(ROOT).as_posix()
                    failures.append(
                        "%s:%d: missing anchor '#%s' in %s"
                        % (rel, line_number, anchor, target_rel)
                    )

    summary = "markdown links and anchors: %d files, %d links, %d anchors" % (
        len(files),
        links_checked,
        anchors_checked,
    )
    return summary, failures


def extract_help_options(help_text):
    options = set()
    for line in help_text.splitlines():
        match = HELP_OPTION_RE.match(line)
        if match:
            options.add("--" + match.group(1))
    return options


def extract_documented_options(usage_text):
    options = set()
    in_options = False
    for line in usage_text.splitlines():
        if line.startswith("## "):
            in_options = line.strip() == "## Options"
            continue
        if not in_options or not line.startswith("- "):
            continue
        in_code = False
        cut = len(line)
        for index, ch in enumerate(line):
            if ch == "`":
                in_code = not in_code
            elif ch == ":" and not in_code:
                cut = index
                break
        prefix = line[:cut]
        options.update(LONG_OPTION_RE.findall(prefix))
    return options


def resolve_binary(argument):
    candidate = Path(argument)
    if candidate.is_absolute():
        return candidate
    if candidate.exists():
        return candidate.resolve()
    return (ROOT / candidate).resolve()


def resolve_plot_binary(argument):
    main_binary = resolve_binary(argument)
    candidate = main_binary.parent / "hyperfart-plot"
    if candidate.exists():
        return candidate.resolve()
    return (ROOT / "bin" / "hyperfart-plot").resolve()


def resolve_mcp_binary(argument):
    main_binary = resolve_binary(argument)
    candidate = main_binary.parent / "hyperfart-mcp"
    if candidate.exists():
        return candidate.resolve()
    return (ROOT / "bin" / "hyperfart-mcp").resolve()


def check_option_list(binary_argument):
    failures = []
    usage_text = USAGE_PATH.read_text(encoding="utf-8")
    binary = resolve_binary(binary_argument)
    help_text = ""
    try:
        result = subprocess.run(
            [str(binary), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            failures.append(
                "%s --help exited %d" % (binary, result.returncode)
            )
        if not result.stdout.strip():
            failures.append("%s --help produced empty output" % binary)
        help_text = result.stdout
    except (OSError, subprocess.SubprocessError) as error:
        failures.append("could not run %s --help: %s" % (binary, error))

    help_options = extract_help_options(help_text)
    documented = extract_documented_options(usage_text)

    for option in sorted(help_options - documented):
        failures.append("help option %s is not documented in docs/usage.md" % option)
    exceptions = set(DOCUMENTED_ONLY_OPTIONS)
    for option in sorted(documented - help_options - exceptions):
        failures.append(
            "documented option %s is not in --help and is not a documented exception"
            % option
        )
    for option in sorted(exceptions):
        if option not in documented or option not in usage_text:
            failures.append(
                "documented exception %s is missing from docs/usage.md" % option
            )

    summary = (
        "option list matches --help: %d help options, %d documented options, "
        "%d documented exceptions"
        % (len(help_options), len(documented), len(exceptions))
    )
    return summary, failures


def extract_help_short_options(help_text):
    options = set()
    for line in help_text.splitlines():
        match = SHORT_OPTION_HELP_RE.match(line)
        if match:
            options.add(match.group(1))
    return options


def normalize_roff(text):
    text = text.replace("\\-", "-")
    return re.sub(r"\\f(?:\[[^\]]*\]|.)", "", text)


def normalize_fish_completions(text):
    text = re.sub(
        r"(-l|--long-option)(?:=|\s+)([A-Za-z0-9-]+)", r"--\2", text
    )
    return re.sub(r"(-s)(?:=|\s+)([A-Za-z0-9])", r"-\2", text)


def contains_option(text, option):
    pattern = r"(?<![A-Za-z0-9-])%s(?![A-Za-z0-9-])" % re.escape(option)
    return re.search(pattern, text) is not None


def check_man_and_completions(binary_argument):
    failures = []
    binary = resolve_binary(binary_argument)
    help_text = ""
    try:
        result = subprocess.run(
            [str(binary), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            failures.append("%s --help exited %d" % (binary, result.returncode))
        help_text = result.stdout
    except (OSError, subprocess.SubprocessError) as error:
        failures.append("could not run %s --help: %s" % (binary, error))

    long_options = sorted(extract_help_options(help_text))
    short_options = sorted(extract_help_short_options(help_text))
    for alias in SHELL_ALIASES:
        if alias not in short_options:
            failures.append("help output does not expose %s" % alias)

    if not MAN_PAGE_PATH.is_file():
        failures.append("missing man page doc/hyperfart.1")
    else:
        man_text = MAN_PAGE_PATH.read_text(encoding="utf-8")
        if not man_text.strip():
            failures.append("empty man page doc/hyperfart.1")
        else:
            normalized_man = normalize_roff(man_text)
            if not re.search(r"^\.TH\s+HYPERFART\s+1\b", man_text, re.M):
                failures.append("man page missing .TH HYPERFART 1")
            present_sections = set()
            for line in man_text.splitlines():
                stripped = line.strip()
                if stripped.startswith(".SH "):
                    present_sections.add(
                        stripped[4:].strip().strip('"\'')
                    )
            for section in REQUIRED_MAN_SECTIONS:
                if section not in present_sections:
                    failures.append("man page missing section %s" % section)
            for option in long_options + list(SHELL_ALIASES):
                if not contains_option(normalized_man, option):
                    failures.append("man page does not document %s" % option)
            for option in FORBIDDEN_OPTIONS:
                if contains_option(normalized_man, option):
                    failures.append(
                        "man page lists unsupported option %s" % option
                    )

    completion_count = 0
    for path in COMPLETION_PATHS:
        rel = path.relative_to(ROOT).as_posix()
        if not path.is_file():
            failures.append("missing completion %s" % rel)
            continue
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            failures.append("empty completion %s" % rel)
            continue
        completion_count += 1
        check_text = normalize_fish_completions(text) if path.suffix == ".fish" else text
        for option in long_options + short_options:
            if not contains_option(check_text, option):
                failures.append("%s does not complete %s" % (rel, option))
        for option in FORBIDDEN_OPTIONS:
            if contains_option(check_text, option) or contains_option(text, option):
                failures.append(
                    "%s includes unsupported option %s" % (rel, option)
                )

    summary = (
        "man page and completions match --help: %d long options, %d short options, "
        "%d man sections, %d completions"
        % (
            len(long_options),
            len(short_options),
            len(REQUIRED_MAN_SECTIONS),
            completion_count,
        )
    )
    return summary, failures


def check_plot_man_and_completions(binary_argument):
    failures = []
    binary = resolve_plot_binary(binary_argument)
    help_text = ""
    try:
        result = subprocess.run(
            [str(binary), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            failures.append("%s --help exited %d" % (binary, result.returncode))
        if not result.stdout.strip():
            failures.append("%s --help produced empty output" % binary)
        help_text = result.stdout
    except (OSError, subprocess.SubprocessError) as error:
        failures.append("could not run %s --help: %s" % (binary, error))

    long_options = sorted(set(LONG_OPTION_RE.findall(help_text)))
    short_options = sorted(extract_help_short_options(help_text))
    if len(long_options) != EXPECTED_PLOT_LONG_OPTIONS:
        failures.append(
            "hyperfart-plot --help exposes %d long options, expected %d"
            % (len(long_options), EXPECTED_PLOT_LONG_OPTIONS)
        )
    if tuple(short_options) != EXPECTED_PLOT_SHORT_OPTIONS:
        failures.append(
            "hyperfart-plot --help exposes short options %r, expected %r"
            % (short_options, list(EXPECTED_PLOT_SHORT_OPTIONS))
        )

    if not PLOT_MAN_PAGE_PATH.is_file():
        failures.append("missing plot man page doc/hyperfart-plot.1")
    else:
        plot_man_text = PLOT_MAN_PAGE_PATH.read_text(encoding="utf-8")
        if not plot_man_text.strip():
            failures.append("empty plot man page doc/hyperfart-plot.1")
        else:
            normalized_plot_man = normalize_roff(plot_man_text)
            if not re.search(
                r"^\.TH\s+HYPERFART-PLOT\s+1\b", plot_man_text, re.M
            ):
                failures.append("plot man page missing .TH HYPERFART-PLOT 1")
            present_sections = set()
            for line in plot_man_text.splitlines():
                stripped = line.strip()
                if stripped.startswith(".SH "):
                    present_sections.add(stripped[4:].strip().strip('"\''))
            for section in REQUIRED_MAN_SECTIONS:
                if section not in present_sections:
                    failures.append("plot man page missing section %s" % section)
            for option in long_options + short_options:
                if not contains_option(normalized_plot_man, option):
                    failures.append("plot man page does not document %s" % option)

    completion_count = 0
    for path in PLOT_COMPLETION_PATHS:
        rel = path.relative_to(ROOT).as_posix()
        if not path.is_file():
            failures.append("missing plot completion %s" % rel)
            continue
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            failures.append("empty plot completion %s" % rel)
            continue
        completion_count += 1
        check_text = normalize_fish_completions(text) if path.suffix == ".fish" else text
        for option in long_options + short_options:
            if not contains_option(check_text, option):
                failures.append("%s does not complete %s" % (rel, option))

    short_word = "short option" if len(short_options) == 1 else "short options"
    summary = (
        "plot man page and completions match --help: %d long options, "
        "%d %s, %d man sections, %d completions"
        % (
            len(long_options),
            len(short_options),
            short_word,
            len(REQUIRED_MAN_SECTIONS),
            completion_count,
        )
    )
    return summary, failures


def check_mcp_option_list(binary_argument):
    failures = []
    mcp_doc_text = (ROOT / "docs" / "mcp.md").read_text(encoding="utf-8")
    binary = resolve_mcp_binary(binary_argument)
    help_text = ""
    try:
        result = subprocess.run(
            [str(binary), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            failures.append("%s --help exited %d" % (binary, result.returncode))
        if not result.stdout.strip():
            failures.append("%s --help produced empty output" % binary)
        help_text = result.stdout
    except (OSError, subprocess.SubprocessError) as error:
        failures.append("could not run %s --help: %s" % (binary, error))

    help_long = tuple(sorted(extract_help_options(help_text)))
    help_short = sorted(extract_help_short_options(help_text))
    if help_long != EXPECTED_MCP_LONG_OPTIONS:
        failures.append(
            "hyperfart-mcp --help exposes long options %r, expected %r"
            % (list(help_long), list(EXPECTED_MCP_LONG_OPTIONS))
        )
    if help_short:
        failures.append(
            "hyperfart-mcp --help exposes short options %r, expected none"
            % help_short
        )

    documented = set()
    for option in EXPECTED_MCP_LONG_OPTIONS:
        if contains_option(mcp_doc_text, option):
            documented.add(option)
        else:
            failures.append(
                "mcp help option %s is not documented in docs/mcp.md" % option
            )

    if not MCP_MAN_PAGE_PATH.is_file():
        failures.append("missing mcp man page doc/hyperfart-mcp.1")
    else:
        man_text = MCP_MAN_PAGE_PATH.read_text(encoding="utf-8")
        if not man_text.strip():
            failures.append("empty mcp man page doc/hyperfart-mcp.1")
        else:
            normalized_man = normalize_roff(man_text)
            for option in EXPECTED_MCP_LONG_OPTIONS:
                if not contains_option(normalized_man, option):
                    failures.append(
                        "mcp man page does not document %s" % option
                    )

    for path in MCP_COMPLETION_PATHS:
        rel = path.relative_to(ROOT).as_posix()
        if not path.is_file():
            failures.append("missing mcp completion %s" % rel)
            continue
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            failures.append("empty mcp completion %s" % rel)
            continue
        check_text = normalize_fish_completions(text) if path.suffix == ".fish" else text
        for option in EXPECTED_MCP_LONG_OPTIONS:
            if not contains_option(check_text, option):
                failures.append("%s does not complete %s" % (rel, option))

    summary = (
        "mcp option list matches --help: %d help options, %d documented options"
        % (len(help_long), len(documented))
    )
    return summary, failures


def check_mcp_man_and_completions(binary_argument):
    failures = []
    binary = resolve_mcp_binary(binary_argument)
    help_text = ""
    try:
        result = subprocess.run(
            [str(binary), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            failures.append("%s --help exited %d" % (binary, result.returncode))
        if not result.stdout.strip():
            failures.append("%s --help produced empty output" % binary)
        help_text = result.stdout
    except (OSError, subprocess.SubprocessError) as error:
        failures.append("could not run %s --help: %s" % (binary, error))

    long_options = sorted(extract_help_options(help_text))
    short_options = sorted(extract_help_short_options(help_text))
    if tuple(long_options) != EXPECTED_MCP_LONG_OPTIONS:
        failures.append(
            "hyperfart-mcp --help exposes long options %r, expected %r"
            % (long_options, list(EXPECTED_MCP_LONG_OPTIONS))
        )
    if short_options:
        failures.append(
            "hyperfart-mcp --help exposes short options %r, expected none"
            % short_options
        )

    if not MCP_MAN_PAGE_PATH.is_file():
        failures.append("missing mcp man page doc/hyperfart-mcp.1")
    else:
        mcp_man_text = MCP_MAN_PAGE_PATH.read_text(encoding="utf-8")
        if not mcp_man_text.strip():
            failures.append("empty mcp man page doc/hyperfart-mcp.1")
        else:
            normalized_mcp_man = normalize_roff(mcp_man_text)
            if not re.search(
                r"^\.TH\s+HYPERFART-MCP\s+1\b", mcp_man_text, re.M
            ):
                failures.append("mcp man page missing .TH HYPERFART-MCP 1")
            present_sections = set()
            for line in mcp_man_text.splitlines():
                stripped = line.strip()
                if stripped.startswith(".SH "):
                    present_sections.add(stripped[4:].strip().strip('"\''))
            for section in REQUIRED_MAN_SECTIONS:
                if section not in present_sections:
                    failures.append("mcp man page missing section %s" % section)
            for option in long_options + short_options:
                if not contains_option(normalized_mcp_man, option):
                    failures.append("mcp man page does not document %s" % option)

    completion_count = 0
    for path in MCP_COMPLETION_PATHS:
        rel = path.relative_to(ROOT).as_posix()
        if not path.is_file():
            failures.append("missing mcp completion %s" % rel)
            continue
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            failures.append("empty mcp completion %s" % rel)
            continue
        completion_count += 1
        check_text = normalize_fish_completions(text) if path.suffix == ".fish" else text
        for option in long_options + short_options:
            if not contains_option(check_text, option):
                failures.append("%s does not complete %s" % (rel, option))

    short_word = "short option" if len(short_options) == 1 else "short options"
    summary = (
        "mcp man page and completions match --help: %d long options, "
        "%d %s, %d man sections, %d completions"
        % (
            len(long_options),
            len(short_options),
            short_word,
            len(REQUIRED_MAN_SECTIONS),
            completion_count,
        )
    )
    return summary, failures


def extract_plot_documented_options(usage_text):
    lines = usage_text.splitlines()
    try:
        start = lines.index("## hyperfart-plot")
    except ValueError:
        return set()
    token_re = re.compile(
        r"(?<![A-Za-z0-9-])(--[a-z][a-z0-9-]*|-[A-Za-z0-9])(?![A-Za-z0-9-])"
    )
    options = set()
    for line in lines[start + 1:]:
        if line.startswith("## ") or line.startswith("### "):
            break
        if not line.startswith("- "):
            continue
        in_code = False
        cut = len(line)
        for index, ch in enumerate(line):
            if ch == "`":
                in_code = not in_code
            elif ch == ":" and not in_code:
                cut = index
                break
        options.update(token_re.findall(line[:cut]))
    return options


def check_plot_option_list(binary_argument):
    failures = []
    usage_text = USAGE_PATH.read_text(encoding="utf-8")
    binary = resolve_plot_binary(binary_argument)
    help_text = ""
    try:
        result = subprocess.run(
            [str(binary), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            failures.append("%s --help exited %d" % (binary, result.returncode))
        if not result.stdout.strip():
            failures.append("%s --help produced empty output" % binary)
        help_text = result.stdout
    except (OSError, subprocess.SubprocessError) as error:
        failures.append("could not run %s --help: %s" % (binary, error))

    help_long = set(LONG_OPTION_RE.findall(help_text))
    help_short = set(extract_help_short_options(help_text))
    documented = extract_plot_documented_options(usage_text)
    documented_long = {option for option in documented if option.startswith("--")}
    documented_short = {option for option in documented if not option.startswith("--")}

    for option in sorted(help_long - documented_long):
        failures.append(
            "plot help option %s is not documented in docs/usage.md plot option bullets"
            % option
        )
    for option in sorted(documented_long - help_long):
        failures.append(
            "plot documented option %s is not in hyperfart-plot --help" % option
        )
    for option in sorted(help_short - documented_short):
        failures.append(
            "plot help short option %s is not documented in docs/usage.md plot option bullets"
            % option
        )
    for option in sorted(documented_short - help_short):
        failures.append(
            "plot documented short option %s is not in hyperfart-plot --help" % option
        )

    short_word = "short option" if len(documented_short) == 1 else "short options"
    summary = (
        "plot option list matches --help: %d long options, %d %s"
        % (len(documented_long), len(documented_short), short_word)
    )
    return summary, failures


def run_usage_line(binary, failures):
    try:
        result = subprocess.run(
            [str(binary), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            failures.append("%s --help exited %d" % (binary, result.returncode))
        for line in result.stdout.splitlines():
            if line.startswith("Usage: "):
                return line[len("Usage: "):].strip()
        failures.append("%s --help has no Usage line" % binary)
    except (OSError, subprocess.SubprocessError) as error:
        failures.append("could not run %s --help: %s" % (binary, error))
    return None


def extract_fenced_lines(text):
    lines = []
    in_fence = False
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            lines.append(line)
    return lines


def extract_man_synopsis(path):
    lines = []
    in_synopsis = False
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith(".SH "):
            section = stripped[4:].strip().strip('"\'')
            in_synopsis = section == "SYNOPSIS"
            continue
        if in_synopsis:
            lines.append(line)
    return normalize_roff("\n".join(lines))


def check_synopsis(binary_argument):
    failures = []
    usage_text = USAGE_PATH.read_text(encoding="utf-8")
    fenced = extract_fenced_lines(usage_text)
    binaries = (
        ("hyperfart", resolve_binary(binary_argument), "COMMAND...", MAN_PAGE_PATH, True),
        (
            "hyperfart-plot",
            resolve_plot_binary(binary_argument),
            "FILE...",
            PLOT_MAN_PAGE_PATH,
            True,
        ),
        (
            "hyperfart-mcp",
            resolve_mcp_binary(binary_argument),
            "hyperfart-mcp",
            MCP_MAN_PAGE_PATH,
            False,
        ),
    )
    man_pages_checked = 0
    for name, binary, operand, man_path, require_usage in binaries:
        usage_line = run_usage_line(binary, failures)
        if require_usage:
            synopsis_lines = [
                line.strip()
                for line in fenced
                if line.startswith(name + " ")
            ]
            if not synopsis_lines:
                failures.append("docs/usage.md has no %s synopsis line" % name)
            elif len(synopsis_lines) > 1:
                failures.append("docs/usage.md has multiple %s synopsis lines" % name)
            elif usage_line is not None and synopsis_lines[0] != usage_line:
                failures.append(
                    "docs/usage.md %s synopsis %r does not match --help usage %r"
                    % (name, synopsis_lines[0], usage_line)
                )
        elif usage_line is not None and not re.search(
            r"(?<![A-Za-z0-9-])%s(?![A-Za-z0-9-])" % re.escape(name), usage_line
        ):
            failures.append(
                "%s --help usage line %r does not name %s"
                % (name, usage_line, name)
            )

        rel = man_path.relative_to(ROOT).as_posix()
        if not man_path.is_file():
            failures.append("missing man page %s" % rel)
            continue
        man_pages_checked += 1
        synopsis = extract_man_synopsis(man_path)
        if "[OPTIONS]" not in synopsis:
            failures.append("%s SYNOPSIS does not contain [OPTIONS]" % rel)
        if not re.search(r"\b%s" % re.escape(operand), synopsis):
            failures.append("%s SYNOPSIS does not contain operand %s" % (rel, operand))
        enumerated = sorted(set(LONG_OPTION_RE.findall(synopsis)))
        if enumerated:
            failures.append(
                "%s SYNOPSIS enumerates option(s): %s"
                % (rel, ", ".join(enumerated))
            )

    summary = (
        "synopsis matches --help and man SYNOPSIS: %d binaries, %d man pages"
        % (len(binaries), man_pages_checked)
    )
    return summary, failures


def parse_zsh_descriptions(text):
    descriptions = {}
    option_re = re.compile(
        r"(?<![A-Za-z0-9-])(--[a-z][a-z0-9-]*|-[A-Za-z0-9])(?![A-Za-z0-9-])"
    )
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        desc_start = line.find("[")
        if desc_start == -1:
            continue
        desc_end = line.find("]", desc_start + 1)
        if desc_end == -1:
            continue
        description = line[desc_start + 1:desc_end]
        for option in option_re.findall(line[:desc_start]):
            descriptions[option] = description
    return descriptions


def parse_fish_descriptions(text):
    descriptions = {}
    for line in text.splitlines():
        if not line.strip().startswith("complete "):
            continue
        desc_match = re.search(r"-d\s+'([^']*)'", line)
        if not desc_match:
            continue
        description = desc_match.group(1)
        option_part = line[:desc_match.start()]
        options = [
            "--" + match.group(1)
            for match in re.finditer(
                r"(?:-l|--long-option)(?:=|\s+)([A-Za-z0-9-]+)", option_part
            )
        ]
        options.extend(
            "-" + match.group(1)
            for match in re.finditer(r"-s(?:=|\s+)([A-Za-z0-9])", option_part)
        )
        for option in options:
            descriptions[option] = description
    return descriptions


def check_completion_descriptions(binary_argument):
    failures = []
    groups = (
        (
            "hyperfart",
            ROOT / "doc" / "completions" / "hyperfart.zsh",
            ROOT / "doc" / "completions" / "hyperfart.fish",
            MAIN_COMPLETION_REQUIREMENTS,
        ),
        (
            "hyperfart-plot",
            ROOT / "doc" / "completions" / "hyperfart-plot.zsh",
            ROOT / "doc" / "completions" / "hyperfart-plot.fish",
            PLOT_COMPLETION_REQUIREMENTS,
        ),
        (
            "hyperfart-mcp",
            ROOT / "doc" / "completions" / "hyperfart-mcp.zsh",
            ROOT / "doc" / "completions" / "hyperfart-mcp.fish",
            MCP_COMPLETION_REQUIREMENTS,
        ),
    )
    completion_count = 0
    for name, zsh_path, fish_path, requirements in groups:
        parsed = []
        for path in (zsh_path, fish_path):
            rel = path.relative_to(ROOT).as_posix()
            if not path.is_file():
                failures.append("missing completion %s" % rel)
                parsed.append(None)
                continue
            text = path.read_text(encoding="utf-8")
            if not text.strip():
                failures.append("empty completion %s" % rel)
                parsed.append(None)
                continue
            completion_count += 1
            if path.suffix == ".zsh":
                parsed.append(parse_zsh_descriptions(text))
            else:
                parsed.append(parse_fish_descriptions(text))
        zsh_descriptions, fish_descriptions = parsed
        if zsh_descriptions is not None and fish_descriptions is not None:
            zsh_rel = zsh_path.relative_to(ROOT).as_posix()
            fish_rel = fish_path.relative_to(ROOT).as_posix()
            for option in sorted(set(zsh_descriptions) & set(fish_descriptions)):
                if zsh_descriptions[option] != fish_descriptions[option]:
                    failures.append(
                        "%s completion description mismatch for %s: "
                        "zsh %r vs fish %r"
                        % (
                            name,
                            option,
                            zsh_descriptions[option],
                            fish_descriptions[option],
                        )
                    )
            for label, descriptions, rel in (
                ("zsh", zsh_descriptions, zsh_rel),
                ("fish", fish_descriptions, fish_rel),
            ):
                for option in sorted(requirements):
                    if option not in descriptions:
                        failures.append(
                            "%s description for %s is missing" % (rel, option)
                        )
                        continue
                    for token in requirements[option]:
                        if token not in descriptions[option]:
                            failures.append(
                                "%s description for %s lacks required text %r"
                                % (rel, option, token)
                            )
    summary = (
        "completion descriptions match help defaults and requirements: "
        "%d binaries, %d completions" % (len(groups), completion_count)
    )
    return summary, failures


def normalized_counts(counts):
    return {key: value for key, value in counts.items() if value}


def normalized_area_counts(area_counts):
    result = {}
    for area, counts in area_counts.items():
        if not isinstance(counts, dict):
            return None
        entry = normalized_counts(counts)
        if entry:
            result[area] = entry
    return result


def check_differential_report():
    failures = []
    try:
        data = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return "differential report consistency: 0 probes", [
            "could not parse %s: %s"
            % (REPORT_PATH.relative_to(ROOT).as_posix(), error)
        ]

    if not isinstance(data, dict):
        return "differential report consistency: 0 probes", [
            "%s top level is not a JSON object"
            % REPORT_PATH.relative_to(ROOT).as_posix()
        ]

    for key in REQUIRED_TOP_LEVEL:
        if not isinstance(data.get(key), dict):
            failures.append("differential report missing top-level object '%s'" % key)
    probes = data.get("probes")
    if not isinstance(probes, list):
        failures.append("differential report missing top-level list 'probes'")
        probes = []

    seen_ids = set()
    status_counts = Counter()
    area_status = defaultdict(Counter)
    for index, probe in enumerate(probes):
        if not isinstance(probe, dict):
            failures.append("probe at index %d is not an object" % index)
            continue
        probe_id = probe.get("id")
        if not isinstance(probe_id, str) or not probe_id:
            failures.append("probe at index %d has missing or non-string id" % index)
        elif probe_id in seen_ids:
            failures.append("duplicate probe id '%s'" % probe_id)
        else:
            seen_ids.add(probe_id)
        status = probe.get("status")
        if status not in ALLOWED_STATUSES:
            failures.append(
                "probe '%s' has status '%s' outside %s"
                % (probe_id, status, "/".join(ALLOWED_STATUSES))
            )
        else:
            status_counts[status] += 1
        area = probe.get("area")
        if not isinstance(area, str) or not area:
            failures.append("probe '%s' has missing or non-string area" % probe_id)
        elif status in ALLOWED_STATUSES:
            area_status[area][status] += 1

    summary = data.get("summary")
    if not isinstance(summary, dict):
        summary = {}
        failures.append("differential report summary is not an object")
    else:
        total = summary.get("total_probes")
        if total != len(probes):
            failures.append(
                "summary.total_probes is %r, expected %d" % (total, len(probes))
            )
        by_status = summary.get("by_status")
        if not isinstance(by_status, dict):
            failures.append("summary.by_status is missing or not an object")
        else:
            reported_status = normalized_counts(by_status)
            observed_status = normalized_counts(status_counts)
            if reported_status != observed_status:
                failures.append(
                    "summary.by_status %r does not match probe counts %r"
                    % (reported_status, observed_status)
                )
            if by_status.get("nondeterministic", 0) != 0:
                failures.append(
                    "summary.by_status nondeterministic is %r, expected 0"
                    % by_status.get("nondeterministic")
                )
        if status_counts.get("nondeterministic", 0) != 0:
            failures.append("differential report has nondeterministic probe statuses")
        by_area = summary.get("by_area")
        if not isinstance(by_area, dict):
            failures.append("summary.by_area is missing or not an object")
        else:
            reported_area = normalized_area_counts(by_area)
            observed_area = normalized_area_counts(
                {area: dict(counts) for area, counts in area_status.items()}
            )
            if reported_area is None or reported_area != observed_area:
                failures.append(
                    "summary.by_area does not match probe area/status counts"
                )

    reference = data.get("reference")
    if isinstance(reference, dict):
        for key, expected in EXPECTED_REFERENCE.items():
            actual = reference.get(key)
            if actual != expected:
                failures.append(
                    "reference.%s is %r, expected %r" % (key, actual, expected)
                )
    else:
        failures.append("differential report reference is not an object")

    counts = ", ".join(
        "%d %s" % (status_counts.get(status, 0), status)
        for status in ALLOWED_STATUSES
    )
    summary_line = "differential report consistency: %d probes (%s, 0 nondeterministic)" % (
        len(probes),
        counts,
    )
    return summary_line, failures


def check_differential_divergence_classification():
    failures = []
    rel_classification = CLASSIFICATION_PATH.relative_to(ROOT).as_posix()
    summary_line = "differential divergence classification: 0 diverging probes, 0 exception classes"
    try:
        classification = json.loads(CLASSIFICATION_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return summary_line, [
            "could not parse %s: %s" % (rel_classification, error)
        ]
    if not isinstance(classification, dict):
        return summary_line, [
            "%s top level is not a JSON object" % rel_classification
        ]

    if classification.get("schema") != CLASSIFICATION_SCHEMA:
        failures.append(
            "classification schema is %r, expected %r"
            % (classification.get("schema"), CLASSIFICATION_SCHEMA)
        )
    if classification.get("report") != CLASSIFICATION_REPORT:
        failures.append(
            "classification report is %r, expected %r"
            % (classification.get("report"), CLASSIFICATION_REPORT)
        )
    if classification.get("exception_source") != CLASSIFICATION_EXCEPTION_SOURCE:
        failures.append(
            "classification exception_source is %r, expected %r"
            % (
                classification.get("exception_source"),
                CLASSIFICATION_EXCEPTION_SOURCE,
            )
        )

    classes = classification.get("classes")
    if not isinstance(classes, dict) or not classes:
        failures.append("classification classes is missing, not an object, or empty")
        classes = {}
    probe_map = classification.get("probes")
    if not isinstance(probe_map, dict):
        failures.append("classification probes is missing or not an object")
        probe_map = {}

    doc_text = None
    try:
        doc_text = COMPATIBILITY_PATH.read_text(encoding="utf-8")
    except OSError as error:
        failures.append(
            "could not read %s: %s"
            % (CLASSIFICATION_EXCEPTION_SOURCE, error)
        )

    for class_id in sorted(classes):
        entry = classes[class_id]
        if not isinstance(class_id, str) or not class_id:
            failures.append("classification class id is missing or not a string")
            continue
        if not isinstance(entry, dict):
            failures.append("class '%s' is not an object" % class_id)
            continue
        for field in CLASS_REQUIRED_FIELDS:
            if field not in entry:
                failures.append(
                    "class '%s' missing required field '%s'" % (class_id, field)
                )
                continue
            value = entry[field]
            if field == "doc_markers":
                if not isinstance(value, list) or not value:
                    failures.append(
                        "class '%s' doc_markers must be a non-empty list" % class_id
                    )
                    continue
                for marker in value:
                    if not isinstance(marker, str) or not marker:
                        failures.append(
                            "class '%s' has missing or non-string doc marker" % class_id
                        )
                    elif doc_text is not None and marker not in doc_text:
                        failures.append(
                            "class '%s' doc marker %r is absent from %s"
                            % (class_id, marker, CLASSIFICATION_EXCEPTION_SOURCE)
                        )
            elif not isinstance(value, str) or not value.strip():
                failures.append(
                    "class '%s' field '%s' is missing or not a non-empty string"
                    % (class_id, field)
                )

    used_classes = set()
    for probe_id in sorted(probe_map):
        class_ids = probe_map[probe_id]
        if not isinstance(probe_id, str) or not probe_id:
            failures.append("classification probe id is missing or not a string")
            continue
        if not isinstance(class_ids, list) or not class_ids:
            failures.append(
                "probe '%s' has an empty or non-list class mapping" % probe_id
            )
            continue
        seen_for_probe = set()
        for class_id in class_ids:
            if not isinstance(class_id, str) or not class_id:
                failures.append(
                    "probe '%s' has missing or non-string class id" % probe_id
                )
                continue
            if class_id not in classes:
                failures.append(
                    "probe '%s' maps to unknown class '%s'" % (probe_id, class_id)
                )
                continue
            if class_id in seen_for_probe:
                failures.append(
                    "probe '%s' lists class '%s' more than once"
                    % (probe_id, class_id)
                )
                continue
            seen_for_probe.add(class_id)
            used_classes.add(class_id)

    for class_id in sorted(classes):
        if class_id not in used_classes:
            failures.append(
                "class '%s' is declared but not used by any probe" % class_id
            )

    diverge_ids = set()
    report_probes = None
    rel_report = REPORT_PATH.relative_to(ROOT).as_posix()
    try:
        report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        failures.append(
            "could not parse %s for divergence classification: %s"
            % (rel_report, error)
        )
    else:
        if not isinstance(report, dict) or not isinstance(report.get("probes"), list):
            failures.append(
                "%s is not an object with a probes list for divergence classification"
                % rel_report
            )
        else:
            report_probes = {}
            for probe in report["probes"]:
                if not isinstance(probe, dict):
                    continue
                probe_id = probe.get("id")
                if isinstance(probe_id, str) and probe_id:
                    report_probes[probe_id] = probe.get("status")
            diverge_ids = {
                probe_id
                for probe_id, status in report_probes.items()
                if status == "diverge"
            }
            for probe_id in sorted(diverge_ids):
                if probe_id not in probe_map:
                    failures.append(
                        "diverging probe '%s' has no classification mapping" % probe_id
                    )
            for probe_id in sorted(probe_map):
                if probe_id not in report_probes:
                    failures.append(
                        "classified probe '%s' is absent from differential report"
                        % probe_id
                    )
                elif report_probes[probe_id] != "diverge":
                    failures.append(
                        "classified probe '%s' has status '%s', expected 'diverge'"
                        % (probe_id, report_probes[probe_id])
                    )

    summary_line = (
        "differential divergence classification: %d diverging probes, "
        "%d exception classes" % (len(diverge_ids), len(classes))
    )
    return summary_line, failures


def check_archive_notices():
    failures = []
    for rel in ARCHIVE_DOCS:
        path = ROOT / rel
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            failures.append("could not read %s: %s" % (rel, error))
            continue
        lines = text.splitlines()
        policy_count = text.count(ARCHIVE_POLICY_MARKER)
        if policy_count != 1:
            failures.append(
                "%s: %s appears %d times, expected 1"
                % (rel, ARCHIVE_POLICY_MARKER, policy_count)
            )
        else:
            first_h2 = next(
                (index for index, line in enumerate(lines) if line.startswith("## ")),
                None,
            )
            policy_line = next(
                (
                    index
                    for index, line in enumerate(lines)
                    if ARCHIVE_POLICY_MARKER in line
                ),
                None,
            )
            if first_h2 is None or policy_line is None or policy_line > first_h2:
                failures.append(
                    "%s: %s must appear before the first '## ' heading"
                    % (rel, ARCHIVE_POLICY_MARKER)
                )
        markers = [ARCHIVE_BEGIN_MARKER]
        if rel == "docs/hyperfine-parity-plan.md":
            markers.extend((ARCHIVE_END_MARKER, ARCHIVE_RESUME_MARKER))
        for marker in markers:
            count = text.count(marker)
            if count != 1:
                failures.append(
                    "%s: %s appears %d times, expected 1" % (rel, marker, count)
                )
    bench_files = sorted((ROOT / "bench").glob("*.md"))
    if not bench_files:
        failures.append("no bench/*.md files found")
    for path in bench_files:
        rel = path.relative_to(ROOT).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            failures.append("could not read %s: %s" % (rel, error))
            continue
        if BENCH_ARCHIVE_MARKER not in text:
            failures.append("%s: missing %s" % (rel, BENCH_ARCHIVE_MARKER))
    summary = "historical archive notices: %d docs, %d bench records" % (
        len(ARCHIVE_DOCS),
        len(bench_files),
    )
    return summary, failures


def main(argv):
    if len(argv) > 2:
        print("usage: verify_documentation.py [binary-path]", file=sys.stderr)
        return 2
    binary_argument = argv[1] if len(argv) == 2 else "./bin/hyperfart"

    checks = [
        check_markdown_links(),
        check_option_list(binary_argument),
        check_man_and_completions(binary_argument),
        check_plot_man_and_completions(binary_argument),
        check_plot_option_list(binary_argument),
        check_mcp_option_list(binary_argument),
        check_mcp_man_and_completions(binary_argument),
        check_synopsis(binary_argument),
        check_completion_descriptions(binary_argument),
        check_differential_report(),
        check_differential_divergence_classification(),
        check_archive_notices(),
    ]
    failed = False
    for summary_line, failures in checks:
        if failures:
            failed = True
            for failure in failures:
                print("FAIL: " + failure)
        else:
            print("ok: " + summary_line)
    if failed:
        count = sum(len(failures) for _, failures in checks)
        print("failed: %d check(s) failed" % count)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
