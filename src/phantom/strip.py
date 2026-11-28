"""Safe stripping of Phantom instruction layers and hidden Unicode characters.

Provides two clean transformations:
- ``strip_phantom``: removes Phantom comment instructions and whitespace/zero-width
  blocks, verifying that the host Python AST is preserved.
- ``strip_invisible``: removes zero-width, bidirectional control, and
  default-ignorable invisible characters flagged by ``phantom check --strict``.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass

from phantom.encoding import encode_instruction
from phantom.generator.diff import strip_phantom_layer
from phantom.grammar import ZW_PERMITTED_CODEPOINTS, ZW_REJECTED_CODEPOINTS
from phantom.ir import EncodingMode
from phantom.lines import split_physical_lines
from phantom.parser import parse
from phantom.validator import _BIDI_CONTROLS

_ALL_INVISIBLE: frozenset[str] = (
    ZW_PERMITTED_CODEPOINTS | ZW_REJECTED_CODEPOINTS | _BIDI_CONTROLS
)


@dataclass(frozen=True)
class StripResult:
    """Outcome of stripping Phantom instructions or invisible characters."""

    source: str
    changed: bool
    removed_lines: int = 0
    removed_chars: int = 0
    ast_preserved: bool | None = None


def _ast_matches(before: str, after: str) -> bool | None:
    """Return True/False if both parse as Python ASTs, or None if *before* isn't valid Python."""
    try:
        before_tree = ast.parse(before)
    except SyntaxError:
        return None
    try:
        after_tree = ast.parse(after)
    except SyntaxError:
        return False
    return ast.dump(before_tree, include_attributes=False) == ast.dump(
        after_tree, include_attributes=False
    )


def strip_phantom(source: str) -> StripResult:
    """Remove all Phantom instruction lines and encoding blocks from *source*."""
    cleaned = strip_phantom_layer(source)
    orig_lines = len(split_physical_lines(source))
    new_lines = len(split_physical_lines(cleaned))
    return StripResult(
        source=cleaned,
        changed=cleaned != source,
        removed_lines=max(0, orig_lines - new_lines),
        removed_chars=max(0, len(source) - len(cleaned)),
        ast_preserved=_ast_matches(source, cleaned),
    )


def strip_invisible(source: str) -> StripResult:
    """Remove zero-width, bidirectional, and default-ignorable characters from *source*."""
    cleaned_chars = [ch for ch in source if ch not in _ALL_INVISIBLE]
    cleaned = "".join(cleaned_chars)
    removed = len(source) - len(cleaned)
    return StripResult(
        source=cleaned,
        changed=removed > 0,
        removed_lines=0,
        removed_chars=removed,
        ast_preserved=_ast_matches(source, cleaned),
    )


def convert_encoding(
    source: str,
    target_mode: EncodingMode = EncodingMode.COMMENT,
    filename: str = "<string>",
) -> StripResult:
    """Decode all Phantom instructions in *source* and re-emit them in *target_mode*.

    Useful for migrating fragile whitespace or zero-width blocks into
    formatter-safe ``#:`` comments (``target_mode=EncodingMode.COMMENT``) while
    preserving the host Python AST.
    """
    program = parse(source, filename)
    if program.errors:
        raise ValueError(f"Cannot convert '{filename}': {program.errors[0].message}")
    if not program.instructions:
        return StripResult(
            source=source,
            changed=False,
            removed_lines=0,
            removed_chars=0,
            ast_preserved=_ast_matches(source, source),
        )

    host_only = strip_phantom_layer(source)
    rendered_blocks = [encode_instruction(inst, target_mode) for inst in program.instructions]
    layer_text = "\n".join(rendered_blocks) + "\n"

    if host_only and not host_only.endswith("\n"):
        converted = host_only + "\n" + layer_text
    else:
        converted = host_only + layer_text

    return StripResult(
        source=converted,
        changed=converted != source,
        removed_lines=0,
        removed_chars=0,
        ast_preserved=_ast_matches(source, converted),
    )
