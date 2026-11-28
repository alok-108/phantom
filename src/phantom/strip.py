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

from phantom.generator.diff import strip_phantom_layer
from phantom.grammar import ZW_PERMITTED_CODEPOINTS, ZW_REJECTED_CODEPOINTS
from phantom.lines import split_physical_lines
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
