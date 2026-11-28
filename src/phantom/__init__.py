"""Phantom — A dual-layer programming language and source-audit toolkit.

Phantom adds a structured instruction layer to ordinary Python source code
using comments, whitespace patterns, or zero-width Unicode characters, and
provides static validation, hidden-Unicode auditing, repository-wide
metadata cataloging, and AST-verified stripping/generation.
"""

from phantom.catalog import (
    CatalogReport,
    FileCatalogEntry,
    build_catalog,
    render_catalog_codeowners,
    render_catalog_json,
    render_catalog_markdown,
    render_catalog_text,
)
from phantom.discovery import (
    POLYGLOT_EXTENSIONS,
    PYTHON_EXTENSIONS,
    discover_python_files,
    discover_source_files,
)
from phantom.live import FunctionTraceStats, LiveRunResult, LiveTraceSession, trace_session
from phantom.parser import parse, parse_file
from phantom.runtime import PhantomRuntime
from phantom.strip import StripResult, convert_encoding, strip_invisible, strip_phantom
from phantom.validator import audit_homoglyphs, audit_source, validate
from phantom.version import __version__

__all__ = [
    "POLYGLOT_EXTENSIONS",
    "PYTHON_EXTENSIONS",
    "CatalogReport",
    "FileCatalogEntry",
    "FunctionTraceStats",
    "LiveRunResult",
    "LiveTraceSession",
    "PhantomRuntime",
    "StripResult",
    "__version__",
    "audit_homoglyphs",
    "audit_source",
    "build_catalog",
    "convert_encoding",
    "discover_python_files",
    "discover_source_files",
    "parse",
    "parse_file",
    "render_catalog_codeowners",
    "render_catalog_json",
    "render_catalog_markdown",
    "render_catalog_text",
    "strip_invisible",
    "strip_phantom",
    "trace_session",
    "validate",
]
