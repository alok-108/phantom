"""Deterministic source file discovery for repository-wide Phantom commands.

Expands directories recursively into ``*.py`` files while skipping common
virtual environment, build, cache, and VCS directories.
"""

from __future__ import annotations

import fnmatch
import os
from collections.abc import Sequence

DEFAULT_IGNORE_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        ".tox",
        ".nox",
        "__pycache__",
        "node_modules",
        "build",
        "dist",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".eggs",
    }
)


def _matches_exclude(path: str, patterns: Sequence[str]) -> bool:
    """Return True if *path* matches any glob pattern in *patterns*."""
    if not patterns:
        return False
    posix = path.replace("\\", "/")
    rel = posix[2:] if posix.startswith("./") else posix
    name = os.path.basename(path)
    for pat in patterns:
        norm_pat = pat.replace("\\", "/")
        if (
            fnmatch.fnmatch(posix, norm_pat)
            or fnmatch.fnmatch(rel, norm_pat)
            or fnmatch.fnmatch(name, norm_pat)
        ):
            return True
    return False


PYTHON_EXTENSIONS: tuple[str, ...] = (".py",)

POLYGLOT_EXTENSIONS: tuple[str, ...] = (
    ".py",
    ".pyi",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".ts",
    ".tsx",
    ".go",
    ".rs",
    ".c",
    ".h",
    ".cc",
    ".cpp",
    ".hpp",
    ".java",
    ".kt",
    ".swift",
    ".cs",
    ".rb",
    ".sh",
    ".bash",
    ".zsh",
    ".yaml",
    ".yml",
    ".toml",
    ".md",
)


def discover_source_files(
    paths: Sequence[str],
    *,
    extensions: Sequence[str] = PYTHON_EXTENSIONS,
    exclude: Sequence[str] = (),
    ignore_dirs: frozenset[str] = DEFAULT_IGNORE_DIRS,
) -> tuple[list[str], list[str]]:
    """Expand *paths* into ``(files, missing)`` for the requested *extensions*.

    - Existing files are kept as given (unless excluded by *exclude*).
    - Existing directories are walked recursively for files ending with any
      suffix in *extensions* in deterministic sorted order, skipping
      *ignore_dirs* and ``*.egg-info``.
    - Non-existent paths are returned in *missing* so callers can report them.
    - Results are deduplicated by normalized path while preserving order.
    """
    norm_exts = tuple(ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in extensions)
    discovered: list[str] = []
    missing: list[str] = []
    seen: set[str] = set()

    def _add(filepath: str) -> None:
        if _matches_exclude(filepath, exclude):
            return
        key = os.path.normcase(os.path.abspath(filepath))
        if key not in seen:
            seen.add(key)
            discovered.append(filepath)

    for raw_path in paths:
        if os.path.isfile(raw_path):
            _add(raw_path)
        elif os.path.isdir(raw_path):
            for dirpath, dirnames, filenames in os.walk(raw_path):
                dirnames[:] = sorted(
                    d
                    for d in dirnames
                    if d not in ignore_dirs
                    and not d.endswith(".egg-info")
                    and not _matches_exclude(os.path.join(dirpath, d), exclude)
                )
                for fname in sorted(filenames):
                    lower = fname.lower()
                    if any(lower.endswith(ext) for ext in norm_exts):
                        _add(os.path.join(dirpath, fname))
        else:
            missing.append(raw_path)

    return discovered, missing


def discover_python_files(
    paths: Sequence[str],
    exclude: Sequence[str] = (),
    ignore_dirs: frozenset[str] = DEFAULT_IGNORE_DIRS,
) -> tuple[list[str], list[str]]:
    """Expand *paths* into ``(files, missing)`` for ``*.py`` files."""
    return discover_source_files(
        paths,
        extensions=PYTHON_EXTENSIONS,
        exclude=exclude,
        ignore_dirs=ignore_dirs,
    )
