"""Phantom — A dual-layer programming language and source-audit toolkit.

Phantom adds a structured instruction layer to ordinary Python source code
using comments, whitespace patterns, or zero-width Unicode characters, and
provides static validation, hidden-Unicode auditing, repository-wide
metadata cataloging, and AST-verified stripping/generation.
"""

from phantom.catalog import CatalogReport, FileCatalogEntry, build_catalog
from phantom.discovery import discover_python_files
from phantom.parser import parse, parse_file
from phantom.runtime import PhantomRuntime
from phantom.strip import StripResult, strip_invisible, strip_phantom
from phantom.validator import audit_source, validate
from phantom.version import __version__

__all__ = [
    "CatalogReport",
    "FileCatalogEntry",
    "PhantomRuntime",
    "StripResult",
    "__version__",
    "audit_source",
    "build_catalog",
    "discover_python_files",
    "parse",
    "parse_file",
    "strip_invisible",
    "strip_phantom",
    "validate",
]
