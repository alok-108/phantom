"""Phantom's own source must not contain the characters it warns about.

Invisible and bidirectional characters embedded in source are exactly the "Trojan Source"
problem `phantom check --strict` exists to find, so the code that handles them spells them
as explicit code points (``chr(0x202E)``) and a reviewer can read every line.
"""

from __future__ import annotations

import argparse
import ast
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

from phantom.grammar import INSTRUCTION_REGISTRY

ROOT = Path(__file__).parent.parent
SCANNED = [
    *sorted((ROOT / "src").rglob("*.py")),
    *sorted((ROOT / "scripts").rglob("*.py")),
    *[
    p for p in sorted((ROOT / "tests").rglob("*.py"))
    if "fixtures" not in p.parts
    ],
    *sorted((ROOT / ".github").rglob("*.yml")),
    ROOT / "action.yml",
    ROOT / "pyproject.toml",
]
# Categories: Cf (format: zero-width, bidi), Zl/Zp (line and paragraph separators),
# Cc (control) except the ordinary whitespace controls.
SUSPICIOUS_CATEGORIES = {"Cf", "Zl", "Zp", "Cc"}
ALLOWED_CONTROLS = {"\n", "\r", "\t", "\x0c"}


def _suspicious(text: str) -> list[tuple[int, str]]:
    found = []
    for line_no, line in enumerate(text.split("\n"), start=1):
        for ch in line:
            if unicodedata.category(ch) in SUSPICIOUS_CATEGORIES and ch not in ALLOWED_CONTROLS:
                found.append((line_no, f"U+{ord(ch):04X}"))
    return found


def test_the_scanner_itself_finds_hidden_characters():
    assert _suspicious("a" + chr(0x200B) + "b\nc" + chr(0x202E)) == [(1, "U+200B"), (2, "U+202E")]
    assert _suspicious("plain text\twith\r\nwhitespace") == []


def test_project_source_contains_no_invisible_or_bidirectional_characters():
    problems = {}
    for path in SCANNED:
        if not path.exists():
            continue
        found = _suspicious(path.read_text(encoding="utf-8"))
        if found:
            problems[str(path.relative_to(ROOT))] = found
    assert problems == {}, f"hidden characters in project files: {problems}"

def test_py_typed_exists():
    assert (ROOT / "src" / "phantom" / "py.typed").is_file()


# Bash and zsh completion scripts must offer every subcommand and, scoped to
# each subcommand's case branch, every flag the live CLI accepts for it.
# Flags are the long form without dashes; value lists are checked separately.
COMPLETION_SCRIPTS = {
    "bash": ROOT / "scripts" / "completions" / "phantom.bash",
    "zsh": ROOT / "scripts" / "completions" / "phantom.zsh",
}
EXPECTED_COMPLETION_SUBCOMMANDS = (
    "check",
    "inspect",
    "run",
    "generate",
    "diff",
    "verify",
    "catalog",
    "strip",
    "convert",
    "init",
)
EXPECTED_COMPLETION_FLAGS = {
    "check": ("strict", "format", "json", "exclude", "polyglot", "homoglyphs", "deny", "allow-only"),
    "inspect": ("json", "strict", "deny", "allow-only"),
    "run": ("timeout", "max-output", "deny", "allow-only", "handlers-from", "allow-handler", "live", "sandbox"),
    "generate": (
        "stdin",
        "intent",
        "placement",
        "encoding",
        "output",
        "dry-run",
        "provider",
        "model",
        "base-url",
        "plan-file",
        "allow-remote",
    ),
    "diff": ("host-only", "no-color"),
    "verify": ("timeout", "max-output", "args", "stdin-file", "sandbox"),
    "catalog": (
        "format",
        "json",
        "all",
        "polyglot",
        "check-stale",
        "author",
        "tag",
        "warnings-only",
        "require-meta",
        "exclude",
        "output",
    ),
    "strip": ("invisible-only", "output", "in-place", "check"),
    "convert": ("to", "output", "in-place"),
    "init": ("dir", "ci", "pre-commit", "force"),
}
EXPECTED_COMPLETION_VALUES = ("sarif", "whitespace", "unicode")


def _completion_branch(text: str, subcommand: str) -> str:
    lines = text.split("\n")
    start = next(i for i, line in enumerate(lines) if line.strip() == f"{subcommand})")
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == ";;")
    return "\n".join(lines[start:end])


def test_shell_completion_scripts_cover_cli():
    for shell, path in COMPLETION_SCRIPTS.items():
        assert path.exists(), f"scripts/completions/{path.name} is missing"
        text = path.read_text(encoding="utf-8")
        for subcommand in EXPECTED_COMPLETION_SUBCOMMANDS:
            assert subcommand in text, f"{shell} completions miss subcommand {subcommand}"
            branch = _completion_branch(text, subcommand)
            for flag in EXPECTED_COMPLETION_FLAGS[subcommand]:
                assert f"--{flag}" in branch, (
                    f"{shell} completions miss --{flag} scoped to {subcommand}"
                )
        for value in EXPECTED_COMPLETION_VALUES:
            assert value in text, f"{shell} completions miss the {value} value"


FISH_COMPLETION = ROOT / "scripts" / "completions" / "phantom.fish"
EXPECTED_FISH_SUBCOMMANDS = ("check", "inspect", "run", "generate", "diff", "verify", "catalog", "strip", "convert", "init")
# Flags the completion script must offer per subcommand (long form, no dashes).
EXPECTED_FISH_FLAGS = {
    "check": ("strict", "format", "json", "exclude", "polyglot", "homoglyphs", "deny", "allow-only"),
    "run": ("timeout", "max-output", "deny", "allow-only", "handlers-from", "allow-handler", "live", "sandbox"),
    "verify": ("timeout", "max-output", "args", "stdin-file", "sandbox"),
    "catalog": ("format", "json", "polyglot", "check-stale", "require-meta", "exclude", "output"),
    "strip": ("invisible-only", "output", "in-place", "check"),
    "convert": ("to", "output", "in-place"),
    "init": ("dir", "ci", "pre-commit", "force"),
}


def test_fish_completion_script_covers_cli():
    assert FISH_COMPLETION.exists(), "scripts/completions/phantom.fish is missing"
    text = FISH_COMPLETION.read_text(encoding="utf-8")
    for subcommand in EXPECTED_FISH_SUBCOMMANDS:
        assert f"-a {subcommand}" in text, f"fish completions miss subcommand {subcommand}"
    for subcommand, flags in EXPECTED_FISH_FLAGS.items():
        condition = f"__fish_seen_subcommand_from {subcommand}"
        for flag in flags:
            line = next(
                (
                    line
                    for line in text.splitlines()
                    if f"-l {flag}" in line and condition in line
                ),
                None,
            )
            assert line is not None, (
                f"fish completions miss --{flag} scoped to {subcommand}"
            )
    assert "sarif" in text, "fish completions miss the sarif output format"


# Nano syntax highlighting for the Phantom instruction layer must exist and
# cover the documented instruction keywords and encoding markers (#121).
NANORC = ROOT / "scripts" / "syntax" / "phantom.nanorc"
PHANTOM_NANO_INSTRUCTIONS = (
    "event.declare",
    "event.on",
    "diagnostic.note",
    "diagnostic.warn",
    "counter.create",
    "counter.increment",
    "counter.decrement",
    "counter.reset",
    "meta.author",
    "meta.version",
    "meta.license",
    "meta.tags",
)
PHANTOM_NANO_MARKERS = ("#:ws:begin", "#:ws:end", "#:zw:begin", "#:zw:end", "#:phantom:hybrid")


def test_nano_syntax_highlights_phantom_instructions():
    assert NANORC.is_file(), "scripts/syntax/phantom.nanorc is missing"
    text = NANORC.read_text(encoding="utf-8")
    assert 'syntax "phantom" "\\.py$"' in text, "nanorc must define the phantom syntax for *.py"
    assert "#:[[:space:]]*phantom:[0-9]" in text, (
        "nanorc must highlight the #: phantom:<version> prefix"
    )
    for instruction in PHANTOM_NANO_INSTRUCTIONS:
        escaped = instruction.replace(".", r"\.")
        assert escaped in text, f"nanorc does not highlight {instruction}"
    for marker in PHANTOM_NANO_MARKERS:
        assert marker in text, f"nanorc does not highlight the {marker} marker"


def test_nano_syntax_prefix_is_anchored_to_phantom_comments():
    text = NANORC.read_text(encoding="utf-8")
    prefix_rules = [line for line in text.splitlines() if "phantom:[0-9]" in line]
    assert prefix_rules, "nanorc has no Phantom version-prefix rule"
    for rule in prefix_rules:
        assert '"^[[:space:]]*#:' in rule, (
            "the Phantom prefix rule must be anchored to a '#' comment, "
            "otherwise ordinary text is highlighted as an instruction"
        )


# Sublime text syntax highlighting test
# Check that scripts/syntax/Phantom.sublime-syntax exists and
# covers all keywords and markers (mirrored from nano test)
SUBLIME_SYNTAX = ROOT / "scripts" / "syntax" / "Phantom.sublime-syntax"
PHANTOM_SUBLIME_INSTRUCTIONS = (
    "event.declare",
    "event.on",
    "diagnostic.note",
    "diagnostic.warn",
    "counter.create",
    "counter.increment",
    "counter.decrement",
    "counter.reset",
    "meta.author",
    "meta.version",
    "meta.license",
    "meta.tags",
)
PHANTOM_SUBLIME_MARKERS = (
    "#:ws:begin",
    "#:ws:end",
    "#:zw:begin",
    "#:zw:end",
    "#:phantom:hybrid",
)


def test_sublime_syntax_highlights_phantom_instructions():
    assert SUBLIME_SYNTAX.is_file(), "scripts/syntax/Phantom.sublime-syntax is missing"
    text = SUBLIME_SYNTAX.read_text(encoding="utf-8")
    assert "%YAML 1.2" in text, "Phantom.sublime-syntax must use %YAML 1.2 format"
    assert "#: phantom:[0-9]" in text, (
        "Phantom.sublime-syntax must highlight the #: phantom:<version> prefix"
    )
    for instruction in PHANTOM_SUBLIME_INSTRUCTIONS:
        escaped = instruction.replace(".", r"\.")
        assert escaped in text, f"Phantom.sublime-syntax does not highlight {instruction}"
    for marker in PHANTOM_SUBLIME_MARKERS:
        assert marker in text, f"Phantom.sublime-syntax does not highlight the {marker} marker"


def test_sublime_syntax_prefix_is_anchored_to_phantom_comments():
    text = SUBLIME_SYNTAX.read_text(encoding="utf-8")
    prefix_rules = [line for line in text.splitlines() if "phantom:[0-9]" in line]
    assert prefix_rules, "Phantom.sublime-syntax has no Phantom version-prefix rule"
    for rule in prefix_rules:
        assert "#: phantom:" in rule, (
            "the Phantom prefix rule must be anchored to a '#:' comment"
        )


def test_sublime_syntax_prefix_matches_a_full_semver():
    # The spec version is major.minor.patch; a two-component pattern leaves
    # the patch segment (".0" in "0.1.0") unhighlighted.
    text = SUBLIME_SYNTAX.read_text(encoding="utf-8")
    assert r"#: phantom:[0-9]+\.[0-9]+\.[0-9]+" in text, (
        "the Phantom prefix rule must match a full major.minor.patch version"
    )


PRE_COMMIT_HOOKS = ROOT / ".pre-commit-hooks.yaml"


def test_pre_commit_hooks_definition_is_valid():
    assert PRE_COMMIT_HOOKS.is_file(), ".pre-commit-hooks.yaml is missing"
    raw = PRE_COMMIT_HOOKS.read_text(encoding="utf-8")

    try:
        import yaml
    except ImportError:  # PyYAML is optional; fall back to a structural check.
        pass
    else:
        loaded = yaml.safe_load(raw)
        assert isinstance(loaded, list), ".pre-commit-hooks.yaml must be a list"
        hooks = {hook["id"]: hook for hook in loaded}
        assert set(hooks) == {"phantom-check", "phantom-strict"}
        assert hooks["phantom-check"]["entry"] == "phantom check"
        assert hooks["phantom-strict"]["entry"] == "phantom check --strict"
        for hook in hooks.values():
            assert hook["language"] == "python"
            assert hook["types"] == ["python"]
            assert hook["pass_filenames"] is True
            assert hook["name"] and hook["description"]
        return

    for token in (
        "id: phantom-check",
        "id: phantom-strict",
        "entry: phantom check",
        "entry: phantom check --strict",
        "language: python",
        "types: [python]",
        "pass_filenames: true",
    ):
        assert token in raw, f".pre-commit-hooks.yaml missing {token!r}"

POWERSHELL_COMPLETION = ROOT / "scripts" / "completions" / "phantom.ps1"
EXPECTED_POWERSHELL_FLAGS = {
    "check": ("strict", "format", "json", "exclude", "polyglot", "homoglyphs", "deny", "allow-only"),
    "inspect": ("json", "strict", "deny", "allow-only"),
    "run": ("timeout", "max-output", "deny", "allow-only", "handlers-from", "allow-handler", "live", "sandbox"),
    "generate": ("stdin", "intent", "placement", "encoding", "output", "dry-run", "provider", "model", "base-url", "plan-file", "allow-remote"),
    "diff": ("host-only", "no-color"),
    "verify": ("timeout", "max-output", "args", "stdin-file", "sandbox"),
    "catalog": ("format", "json", "all", "polyglot", "check-stale", "author", "tag", "warnings-only", "require-meta", "exclude", "output"),
    "strip": ("invisible-only", "output", "in-place", "check"),
    "convert": ("to", "output", "in-place"),
    "init": ("dir", "ci", "pre-commit", "force"),
}


def test_powershell_completion_script_covers_cli():
    assert POWERSHELL_COMPLETION.exists(), "scripts/completions/phantom.ps1 is missing"
    text = POWERSHELL_COMPLETION.read_text(encoding="utf-8")
    assert "Register-ArgumentCompleter" in text
    for subcommand in EXPECTED_COMPLETION_SUBCOMMANDS:
        assert subcommand in text, f"powershell completions miss subcommand {subcommand}"
    for subcommand, flags in EXPECTED_POWERSHELL_FLAGS.items():
        for flag in flags:
            assert f"--{flag}" in text, f"powershell completions miss --{flag} for {subcommand}"
    for value in EXPECTED_COMPLETION_VALUES:
        assert value in text, f"powershell completions miss the {value} value"


NUSHELL_COMPLETION = ROOT / "scripts" / "completions" / "phantom.nu"
EXPECTED_NUSHELL_FLAGS = {
    "check": ("strict", "format", "json", "exclude", "polyglot", "homoglyphs", "deny", "allow-only"),
    "inspect": ("json", "strict", "deny", "allow-only"),
    "run": ("timeout", "max-output", "deny", "allow-only", "handlers-from", "allow-handler", "live", "sandbox"),
    "generate": ("stdin", "intent", "placement", "encoding", "output", "dry-run", "provider", "model", "base-url", "plan-file", "allow-remote"),
    "diff": ("host-only", "phantom-only", "exit-code", "no-color"),
    "verify": ("timeout", "max-output", "args", "stdin-file", "sandbox"),
    "catalog": ("format", "json", "all", "polyglot", "check-stale", "author", "tag", "warnings-only", "require-meta", "exclude", "output"),
    "strip": ("invisible-only", "output", "in-place", "check"),
    "convert": ("to", "output", "in-place"),
    "init": ("dir", "ci", "pre-commit", "force"),
}


def test_nushell_completion_script_covers_cli():
    assert NUSHELL_COMPLETION.exists(), "scripts/completions/phantom.nu is missing"
    text = NUSHELL_COMPLETION.read_text(encoding="utf-8")
    assert "export extern" in text
    for subcommand in EXPECTED_COMPLETION_SUBCOMMANDS:
        assert f'export extern "phantom {subcommand}"' in text, (
            f"nushell completions miss extern declaration for {subcommand}"
        )
    for subcommand, flags in EXPECTED_NUSHELL_FLAGS.items():
        for flag in flags:
            assert f"--{flag}" in text, (
                f"nushell completions miss --{flag} for {subcommand}"
            )
    for value in EXPECTED_COMPLETION_VALUES:
        assert value in text, f"nushell completions miss the {value} value"


ELVISH_COMPLETION = ROOT / "scripts" / "completions" / "phantom.elv"


def test_elvish_completion_script_covers_cli():
    assert ELVISH_COMPLETION.exists(), "scripts/completions/phantom.elv is missing"
    text = ELVISH_COMPLETION.read_text(encoding="utf-8")
    assert "edit:completion:arg-completer[phantom]" in text
    for subcommand in EXPECTED_COMPLETION_SUBCOMMANDS:
        assert subcommand in text, f"elvish completions miss subcommand {subcommand}"
    for subcommand, flags in EXPECTED_NUSHELL_FLAGS.items():
        for flag in flags:
            assert f"--{flag}" in text, (
                f"elvish completions miss --{flag} for {subcommand}"
            )
    for value in EXPECTED_COMPLETION_VALUES:
        assert value in text, f"elvish completions miss the {value} value"


XONSH_COMPLETION = ROOT / "scripts" / "completions" / "phantom.xsh"


def _xonsh_flag_table(text: str) -> dict[str, tuple[str, ...]]:
    start = text.index("_PHANTOM_FLAGS = {")
    end = text.index("\n}\n", start) + len("\n}")
    return ast.literal_eval(text[start:end].split("=", 1)[1].strip())


def _cli_option_strings() -> dict[str, set[str]]:
    from phantom.cli import create_parser

    parser = create_parser()
    subparsers = next(
        action for action in parser._actions if isinstance(action, argparse._SubParsersAction)
    )
    return {
        name: {option for action in subparser._actions for option in action.option_strings}
        for name, subparser in subparsers.choices.items()
    }


def test_xonsh_completion_script_covers_cli():
    assert XONSH_COMPLETION.exists(), "scripts/completions/phantom.xsh is missing"
    text = XONSH_COMPLETION.read_text(encoding="utf-8")
    assert 'add_one_completer("phantom"' in text
    flags = _xonsh_flag_table(text)
    assert set(flags) == set(EXPECTED_COMPLETION_SUBCOMMANDS)
    for subcommand, expected in EXPECTED_COMPLETION_FLAGS.items():
        for flag in expected:
            assert f"--{flag}" in flags[subcommand], (
                f"xonsh completions miss --{flag} scoped to {subcommand}"
            )
    for subcommand, options in _cli_option_strings().items():
        assert set(flags[subcommand]) == options, (
            f"xonsh completions for {subcommand} differ from the CLI parser"
        )
    for value in EXPECTED_COMPLETION_VALUES:
        assert value in text, f"xonsh completions miss the {value} value"


TCSH_COMPLETION = ROOT / "scripts" / "completions" / "phantom.tcsh"


def _tcsh_flag_table(text: str) -> dict[str, tuple[str, ...]]:
    table = {}
    for match in re.finditer(r"^set _phantom_([a-z]+)_flags = \(([^)]*)\)$", text, re.MULTILINE):
        table[match.group(1)] = tuple(match.group(2).split())
    return table


def test_tcsh_completion_script_covers_cli():
    assert TCSH_COMPLETION.exists(), "scripts/completions/phantom.tcsh is missing"
    text = TCSH_COMPLETION.read_text(encoding="utf-8")
    assert "complete phantom" in text
    subcommands = re.search(r"^set _phantom_subcommands = \(([^)]*)\)$", text, re.MULTILINE)
    assert subcommands, "tcsh completions do not list the subcommands"
    assert set(subcommands.group(1).split()) == set(EXPECTED_COMPLETION_SUBCOMMANDS)
    flags = {name: options for name, options in _tcsh_flag_table(text).items() if name != "global"}
    assert set(flags) == set(EXPECTED_COMPLETION_SUBCOMMANDS)
    for subcommand, options in _cli_option_strings().items():
        assert set(flags[subcommand]) == options, (
            f"tcsh completions for {subcommand} differ from the CLI parser"
        )
        assert f'"* {subcommand} *") echo $_phantom_{subcommand}_flags' in text, (
            f"tcsh completions never offer the {subcommand} flags"
        )
    values = {
        flag: set(choices.split())
        for flag, choices in re.findall(r"'n/(--[a-z-]+)/\(([^)]*)\)/'", text)
    }
    assert {"text", "sarif"} <= values.get("--format", set()), (
        "tcsh completions miss --format values"
    )
    assert {"comment", "whitespace", "unicode"} <= values.get("--encoding", set()), (
        "tcsh completions miss --encoding values"
    )



EMACS_MODE = ROOT / "scripts" / "syntax" / "phantom-mode.el"
PHANTOM_EMACS_INSTRUCTIONS = (
    "event.declare",
    "event.on",
    "diagnostic.note",
    "diagnostic.warn",
    "counter.create",
    "counter.increment",
    "counter.decrement",
    "counter.reset",
    "meta.author",
    "meta.version",
    "meta.license",
    "meta.tags",
)
PHANTOM_EMACS_MARKERS = ("#:ws:begin", "#:ws:end", "#:zw:begin", "#:zw:end", "#:phantom:hybrid")


def test_emacs_mode_highlights_phantom_instructions():
    assert EMACS_MODE.is_file(), "scripts/syntax/phantom-mode.el is missing"
    text = EMACS_MODE.read_text(encoding="utf-8")
    assert "define-derived-mode phantom-mode python-mode" in text, (
        "phantom-mode.el must derive from python-mode"
    )
    assert "#: *phantom:[0-9]" in text, (
        "phantom-mode.el must highlight the #: phantom:<version> prefix"
    )
    for instruction in PHANTOM_EMACS_INSTRUCTIONS:
        assert instruction in text, f"phantom-mode.el does not highlight {instruction}"
    for marker in PHANTOM_EMACS_MARKERS:
        assert marker in text, f"phantom-mode.el does not highlight the {marker} marker"


# Micro editor syntax definition must cover the instruction layer (#210).
MICRO_SYNTAX = ROOT / "scripts" / "syntax" / "phantom.yaml"


def test_micro_syntax_highlights_phantom_instructions():
    assert MICRO_SYNTAX.is_file(), "scripts/syntax/phantom.yaml is missing"
    text = MICRO_SYNTAX.read_text(encoding="utf-8")
    assert "filetype: phantom" in text, "phantom.yaml must define the phantom filetype"
    assert r"filename: '\.py$'" in text, "phantom.yaml must detect *.py files"
    assert r"#:\s*phantom:[0-9]" in text, (
        "phantom.yaml must highlight the #: phantom:<version> prefix"
    )
    for instruction in PHANTOM_NANO_INSTRUCTIONS:
        escaped = instruction.replace(".", r"\.")
        assert escaped in text, f"phantom.yaml does not highlight {instruction}"
    for marker in PHANTOM_NANO_MARKERS:
        assert marker in text, f"phantom.yaml does not highlight the {marker} marker"

# Vim syntax highlighting for the Phantom instruction layer (#151).
VIM_SYNTAX = ROOT / "scripts" / "syntax" / "phantom.vim"
PHANTOM_VIM_INSTRUCTIONS = PHANTOM_NANO_INSTRUCTIONS
PHANTOM_VIM_MARKERS = PHANTOM_NANO_MARKERS


def test_vim_syntax_highlights_phantom_instructions():
    assert VIM_SYNTAX.is_file(), "scripts/syntax/phantom.vim is missing"
    text = VIM_SYNTAX.read_text(encoding="utf-8")

    assert "runtime! syntax/python.vim" in text, (
        "Vim syntax must inherit standard Python syntax"
    )
    assert r"phantom:\d\+\.\d\+\.\d\+" in text, (
        "Vim syntax must highlight the Phantom version prefix"
    )

    for instruction in PHANTOM_VIM_INSTRUCTIONS:
        escaped = instruction.replace(".", r"\.")
        assert escaped in text, f"Vim syntax does not highlight {instruction}"

    for marker in PHANTOM_VIM_MARKERS:
        marker_body = marker[2:]
        assert marker_body in text, (
            f"Vim syntax does not highlight the {marker} marker"
        )


# TextMate syntax highlighting for the Phantom instruction layer (#263).
TEXTMATE_SYNTAX = ROOT / "scripts" / "syntax" / "phantom.tmLanguage.json"
PHANTOM_TEXTMATE_INSTRUCTIONS = PHANTOM_NANO_INSTRUCTIONS
PHANTOM_TEXTMATE_MARKERS = PHANTOM_NANO_MARKERS


def test_textmate_syntax_highlights_phantom_instructions():
    import json

    assert TEXTMATE_SYNTAX.is_file(), "scripts/syntax/phantom.tmLanguage.json is missing"
    raw = TEXTMATE_SYNTAX.read_text(encoding="utf-8")
    data = json.loads(raw)

    assert data.get("scopeName") == "source.python.phantom", (
        "TextMate syntax must define scopeName as source.python.phantom"
    )
    assert "py" in data.get("fileTypes", []), (
        "TextMate syntax must associate with py fileTypes"
    )
    assert "comment.line.phantom" in raw, (
        "TextMate syntax must include comment.line.phantom scope"
    )
    assert "constant.numeric.version.phantom" in raw, (
        "TextMate syntax must include constant.numeric.version.phantom scope"
    )
    assert "support.function.phantom" in raw, (
        "TextMate syntax must include support.function.phantom scope"
    )
    assert "keyword.other.marker.phantom" in raw, (
        "TextMate syntax must include keyword.other.marker.phantom scope"
    )
    assert "string.quoted.double.phantom" in raw, (
        "TextMate syntax must include string.quoted.double.phantom scope"
    )

    prefix_pattern = data.get("repository", {}).get("prefix", {}).get("match", "")
    assert r"phantom:[0-9]+\.[0-9]+\.[0-9]+" in prefix_pattern, (
        "TextMate syntax must match semver in version prefix"
    )

    instructions_pattern = data.get("repository", {}).get("instructions", {}).get("match", "")
    for instruction in PHANTOM_TEXTMATE_INSTRUCTIONS:
        escaped = instruction.replace(".", r"\.")
        assert escaped in instructions_pattern, (
            f"TextMate syntax does not highlight {instruction}"
        )

    markers_pattern = data.get("repository", {}).get("markers", {}).get("match", "")
    for marker in PHANTOM_TEXTMATE_MARKERS:
        assert marker in markers_pattern, (
            f"TextMate syntax does not highlight the {marker} marker"
        )


def test_kate_syntax_highlights_phantom_tokens():
    syntax = ET.parse(ROOT / "scripts" / "syntax" / "phantom.xml")
    root = syntax.getroot()
    assert root.get("name") == "Phantom"
    host = root.find("./highlighting/contexts/context[@name='Python Host']")
    assert host is not None
    marker = host.find("./RegExpr[@attribute='Block Marker']")
    assert marker is not None
    for token in PHANTOM_NANO_MARKERS:
        assert re.fullmatch(marker.attrib["String"], token)
    assert re.fullmatch(marker.attrib["String"], "#: ws:begin")
    assert not re.fullmatch(marker.attrib["String"], "#:ws:beginning")

    instruction = root.find("./highlighting/contexts/context[@name='Phantom Comment']")
    assert instruction is not None
    assert instruction.get("lineEndContext") == "#pop"
    examples = {
        "Instruction": PHANTOM_NANO_INSTRUCTIONS,
        "String": (r'"escaped \"quote\""', "'text'"),
        "Integer": ("0", "-12"),
    }
    for attribute, tokens in examples.items():
        rule = instruction.find(f"./RegExpr[@attribute='{attribute}']")
        assert rule is not None
        assert all(re.fullmatch(rule.attrib["String"], token) for token in tokens)
    rule = instruction.find("./RegExpr[@attribute='Instruction']")
    assert rule is not None
    assert not re.search(rule.attrib["String"], "meta.authorized")
    version = instruction.find("./RegExpr[@attribute='Version']")
    assert version is not None
    assert re.findall(version.attrib["String"], "phantom:0.1.0") == ["0.1.0"]
    assert not re.search(version.attrib["String"], "0.1.0")


def test_kate_syntax_is_opt_in_and_preserves_python_highlighting():
    root = ET.parse(ROOT / "scripts" / "syntax" / "phantom.xml").getroot()
    assert root.get("extensions") == ""
    host = root.find("./highlighting/contexts/context[@name='Python Host']")
    assert host is not None
    assert host[-1].tag == "IncludeRules"
    assert host[-1].get("context") == "##Python"
    assert all(rule.get("firstNonSpace") == "true" for rule in host[:-1])


# Kakoune highlighting for the Phantom instruction layer (#230).
KAKOUNE_SYNTAX = ROOT / "scripts" / "syntax" / "phantom.kak"


def test_kakoune_syntax_highlights_phantom_instructions():
    assert KAKOUNE_SYNTAX.is_file(), "scripts/syntax/phantom.kak is missing"
    text = KAKOUNE_SYNTAX.read_text(encoding="utf-8")
    assert "WinSetOption filetype=python" in text, (
        "phantom.kak must draw over Kakoune's python highlighting"
    )
    assert r"#:\h*phantom:\d+\.\d+\.\d+" in text, (
        "phantom.kak must highlight the #: phantom:<version> prefix"
    )
    for instruction in INSTRUCTION_REGISTRY:
        escaped = instruction.replace(".", r"\.")
        assert escaped in text, f"phantom.kak does not highlight {instruction}"
    for marker in PHANTOM_NANO_MARKERS:
        assert marker in text, f"phantom.kak does not highlight the {marker} marker"


def test_kakoune_syntax_rules_are_anchored_to_phantom_comments():
    text = KAKOUNE_SYNTAX.read_text(encoding="utf-8")
    rules = re.findall(
        r"^add-highlighter shared/phantom/\S*[^/\s] (?:regex|region) '([^']+)'",
        text,
        re.MULTILINE,
    )
    assert len(rules) == 2, "phantom.kak should have one marker rule and one instruction region"
    for rule in rules:
        assert rule.startswith(r"^\h*") and "#:" in rule, (
            "a top-level phantom.kak rule must start at a '#:' comment, "
            "otherwise ordinary text is highlighted as Phantom"
        )


def test_all_syntax_definitions_documented_in_installation_guide():
    guide = (ROOT / "docs" / "INSTALLATION.md").read_text(encoding="utf-8")
    syntax_dir = ROOT / "scripts" / "syntax"
    syntax_files = sorted(p for p in syntax_dir.iterdir() if p.is_file())
    assert syntax_files, "scripts/syntax/ should contain editor syntax definitions"
    missing = [p.name for p in syntax_files if p.name not in guide]
    assert missing == [], f"syntax files missing from docs/INSTALLATION.md: {missing}"

