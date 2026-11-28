"""Repository-wide Phantom metadata, ownership, and diagnostic catalog.

Scans Python files and directories (never executing host code), extracts
Phantom instructions and metadata, binds each annotation to its nearest
host Python AST symbol (module, class, or function), and renders structured
reports in text, Markdown, or JSON.
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from phantom.discovery import (
    POLYGLOT_EXTENSIONS,
    PYTHON_EXTENSIONS,
    discover_source_files,
)
from phantom.ir import InstructionType
from phantom.lines import split_physical_lines
from phantom.parser import parse

_POLYGLOT_SYMBOL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("function", re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_]\w*)\b")),
    ("function", re.compile(r"^\s*(?:pub\s+)?(?:async\s+)?fn\s+([A-Za-z_]\w*)\b")),
    ("function", re.compile(r"^\s*func\s+(?:\([^)]*\)\s+)?([A-Za-z_]\w*)\b")),
    ("class", re.compile(r"^\s*(?:export\s+)?(?:public\s+|private\s+|abstract\s+)?(?:class|struct|interface|enum|trait)\s+([A-Za-z_]\w*)\b")),
)

_META_KEYS: dict[InstructionType, str] = {
    InstructionType.META_AUTHOR: "author",
    InstructionType.META_VERSION: "version",
    InstructionType.META_LICENSE: "license",
    InstructionType.META_TAGS: "tags",
    InstructionType.META_DESCRIPTION: "description",
}

VALID_META_KEYS: frozenset[str] = frozenset(_META_KEYS.values())


@dataclass(frozen=True)
class SymbolRange:
    """Line span of a Python class or function definition."""

    name: str
    kind: str
    start_line: int
    end_line: int


@dataclass
class FileCatalogEntry:
    """Aggregated Phantom annotations for a single Python source file."""

    file: str
    instruction_count: int
    encodings: list[str] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    diagnostics: list[dict[str, Any]] = field(default_factory=list)
    counters: list[dict[str, Any]] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    instructions: list[dict[str, Any]] = field(default_factory=list)
    parse_errors: int = 0
    missing_required_meta: list[str] = field(default_factory=list)
    stale_findings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "file": self.file,
            "instruction_count": self.instruction_count,
            "encodings": self.encodings,
            "metadata": self.metadata,
            "tags": self.tags,
            "diagnostics": self.diagnostics,
            "counters": self.counters,
            "events": self.events,
            "instructions": self.instructions,
            "parse_errors": self.parse_errors,
            "missing_required_meta": self.missing_required_meta,
            "stale_findings": self.stale_findings,
        }


@dataclass
class CatalogReport:
    """Repository-wide catalog report across all scanned files."""

    scanned_files: int
    annotated_files: int
    total_instructions: int
    total_warnings: int
    entries: list[FileCatalogEntry] = field(default_factory=list)
    missing_paths: list[str] = field(default_factory=list)
    policy_violations: list[dict[str, Any]] = field(default_factory=list)
    stale_findings: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": {
                "scanned_files": self.scanned_files,
                "annotated_files": self.annotated_files,
                "matched_files": len(self.entries),
                "total_instructions": self.total_instructions,
                "total_warnings": self.total_warnings,
                "policy_violation_count": len(self.policy_violations),
                "stale_finding_count": len(self.stale_findings),
            },
            "files": [entry.to_dict() for entry in self.entries],
            "policy_violations": self.policy_violations,
            "stale_findings": self.stale_findings,
            "missing_paths": self.missing_paths,
        }


def _index_ast_symbols(source: str) -> list[SymbolRange]:
    """Return sorted ``SymbolRange`` entries for classes and functions in *source*."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    symbols: list[SymbolRange] = []

    def _visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                qualname = f"{prefix}.{child.name}" if prefix else child.name
                kind = "class" if isinstance(child, ast.ClassDef) else "function"
                dec_lines = [getattr(d, "lineno", child.lineno) for d in child.decorator_list]
                start = min([child.lineno, *dec_lines])
                end = getattr(child, "end_lineno", None) or child.lineno
                symbols.append(SymbolRange(name=qualname, kind=kind, start_line=start, end_line=end))
                _visit(child, qualname)
            else:
                _visit(child, prefix)

    _visit(tree, "")
    symbols.sort(key=lambda s: (s.start_line, -(s.end_line - s.start_line)))
    return symbols


def _index_polyglot_symbols(source: str) -> list[SymbolRange]:
    """Lightweight regex symbol extractor for JS/TS/Go/Rust/C/C++/Java files."""
    symbols: list[SymbolRange] = []
    for lineno, line in enumerate(split_physical_lines(source), start=1):
        for kind, pattern in _POLYGLOT_SYMBOL_PATTERNS:
            m = pattern.match(line)
            if m:
                symbols.append(SymbolRange(name=m.group(1), kind=kind, start_line=lineno, end_line=lineno))
                break
    return symbols


def _index_symbols_for_file(source: str, filepath: str) -> list[SymbolRange]:
    if filepath.lower().endswith((".py", ".pyi", ".pyw")):
        return _index_ast_symbols(source)
    return _index_polyglot_symbols(source)


def _is_annotation_bridge_line(raw: str) -> bool:
    """True if *raw* can sit between a Phantom annotation and its target def/class."""
    stripped = raw.strip()
    return stripped == "" or stripped.startswith("#") or stripped.startswith("//")


def _bind_line_to_symbol(line: int, lines: list[str], symbols: list[SymbolRange]) -> str:
    """Bind a 1-based instruction line to the target or enclosing Python symbol."""
    if not symbols:
        return "<module>"

    # 1. Check if the instruction sits immediately above a class/function definition
    # (separated only by blank lines or comments).
    for sym in symbols:
        if line < sym.start_line:
            between = lines[line : sym.start_line - 1]
            if all(_is_annotation_bridge_line(b) for b in between):
                return sym.name
            break

    # 2. Otherwise check the innermost enclosing class/function.
    enclosing = [s for s in symbols if s.start_line <= line <= s.end_line]
    if enclosing:
        enclosing.sort(key=lambda s: (s.end_line - s.start_line, -s.start_line))
        return enclosing[0].name

    return "<module>"


def _read_utf8_source(filepath: str) -> str | None:
    try:
        with open(filepath, "rb") as f:
            data = f.read()
        return data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except (OSError, UnicodeDecodeError):
        return None


def build_catalog(
    paths: Sequence[str],
    *,
    exclude: Sequence[str] = (),
    include_all: bool = False,
    author: str | None = None,
    tag: str | None = None,
    warnings_only: bool = False,
    require_meta: Sequence[str] = (),
    polyglot: bool = False,
    check_stale: bool = False,
) -> CatalogReport:
    """Scan *paths* and construct a ``CatalogReport``."""
    extensions = POLYGLOT_EXTENSIONS if polyglot else PYTHON_EXTENSIONS
    files, missing = discover_source_files(paths, extensions=extensions, exclude=exclude)
    req_keys = [k.strip().lower() for k in require_meta if k.strip()]

    entries: list[FileCatalogEntry] = []
    policy_violations: list[dict[str, Any]] = []
    all_stale: list[dict[str, Any]] = []
    annotated_files = 0
    total_instructions = 0
    total_warnings = 0

    author_filter = author.lower() if author else None
    tag_filter = tag.lower() if tag else None

    for filepath in files:
        source = _read_utf8_source(filepath)
        if source is None:
            continue

        program = parse(source, filepath)
        lines = split_physical_lines(source)
        symbols = _index_symbols_for_file(source, filepath)

        metadata: dict[str, str] = {}
        tags: list[str] = []
        diagnostics_list: list[dict[str, Any]] = []
        counters: list[dict[str, Any]] = []
        events: list[dict[str, Any]] = []
        instructions_list: list[dict[str, Any]] = []
        encodings_set: set[str] = set()
        created_counters: set[str] = set()
        used_counters: set[str] = set()
        declared_events: set[str] = set()
        handled_events: set[str] = set()

        for inst in program.instructions:
            enc = inst.source.encoding.value
            encodings_set.add(enc)
            symbol = _bind_line_to_symbol(inst.source.line, lines, symbols)
            instructions_list.append(
                {
                    "type": inst.type.value,
                    "arguments": [arg.value for arg in inst.arguments],
                    "line": inst.source.line,
                    "encoding": enc,
                    "symbol": symbol,
                }
            )

            if inst.type in _META_KEYS:
                key = _META_KEYS[inst.type]
                val = inst.get_string_arg(0) or ""
                metadata[key] = val
                if inst.type == InstructionType.META_TAGS:
                    tags = [t.strip() for t in val.split(",") if t.strip()]
            elif inst.type == InstructionType.DIAGNOSTIC_NOTE:
                diagnostics_list.append(
                    {
                        "severity": "info",
                        "message": inst.get_string_arg(0) or "",
                        "line": inst.source.line,
                        "symbol": symbol,
                    }
                )
            elif inst.type == InstructionType.DIAGNOSTIC_WARN:
                diagnostics_list.append(
                    {
                        "severity": "warning",
                        "message": inst.get_string_arg(0) or "",
                        "line": inst.source.line,
                        "symbol": symbol,
                    }
                )
                total_warnings += 1
            elif inst.type == InstructionType.COUNTER_CREATE:
                cname = inst.get_string_arg(0) or ""
                created_counters.add(cname)
                counters.append(
                    {
                        "name": cname,
                        "limit": inst.get_int_arg(1),
                        "line": inst.source.line,
                        "symbol": symbol,
                    }
                )
            elif inst.type in (
                InstructionType.COUNTER_INCREMENT,
                InstructionType.COUNTER_DECREMENT,
                InstructionType.COUNTER_RESET,
            ):
                used_counters.add(inst.get_string_arg(0) or "")
            elif inst.type == InstructionType.EVENT_DECLARE:
                ename = inst.get_string_arg(0) or ""
                declared_events.add(ename)
                events.append(
                    {
                        "kind": "declare",
                        "name": ename,
                        "handler": None,
                        "line": inst.source.line,
                        "symbol": symbol,
                    }
                )
            elif inst.type == InstructionType.EVENT_ON:
                ename = inst.get_string_arg(0) or ""
                handled_events.add(ename)
                events.append(
                    {
                        "kind": "on",
                        "name": ename,
                        "handler": inst.get_string_arg(1) or "",
                        "line": inst.source.line,
                        "symbol": symbol,
                    }
                )

        if program.instruction_count > 0:
            annotated_files += 1
            total_instructions += program.instruction_count

        norm_path = filepath.replace("\\", "/")
        file_stale: list[str] = []
        if check_stale and program.instruction_count > 0:
            for unused_c in sorted(created_counters - used_counters):
                file_stale.append(f"counter '{unused_c}' is created but never incremented/decremented/reset")
            for unused_e in sorted(declared_events - handled_events):
                file_stale.append(f"event '{unused_e}' is declared but has no event.on handler")
            if program.errors:
                file_stale.append(f"{len(program.errors)} parse error(s) in Phantom layer")
            for msg in file_stale:
                all_stale.append({"file": norm_path, "message": msg})

        missing_meta = [k for k in req_keys if not metadata.get(k)]
        if missing_meta and (include_all or program.instruction_count > 0 or req_keys):
            policy_violations.append(
                {
                    "file": norm_path,
                    "missing": missing_meta,
                }
            )

        if not include_all and program.instruction_count == 0 and not missing_meta:
            continue

        if author_filter and author_filter not in metadata.get("author", "").lower():
            continue
        if tag_filter and not any(t.lower() == tag_filter for t in tags):
            continue
        if warnings_only and not any(d["severity"] == "warning" for d in diagnostics_list):
            continue

        entries.append(
            FileCatalogEntry(
                file=norm_path,
                instruction_count=program.instruction_count,
                encodings=sorted(encodings_set),
                metadata=metadata,
                tags=tags,
                diagnostics=diagnostics_list,
                counters=counters,
                events=events,
                instructions=instructions_list,
                parse_errors=len(program.errors),
                missing_required_meta=missing_meta,
                stale_findings=file_stale,
            )
        )

    return CatalogReport(
        scanned_files=len(files),
        annotated_files=annotated_files,
        total_instructions=total_instructions,
        total_warnings=total_warnings,
        entries=entries,
        missing_paths=missing,
        policy_violations=policy_violations,
        stale_findings=all_stale,
    )


def render_catalog_text(report: CatalogReport) -> str:
    """Render a human-readable catalog report."""
    out: list[str] = [
        f"Phantom Catalog — scanned {report.scanned_files} file(s), "
        f"{report.annotated_files} annotated, {report.total_instructions} instruction(s), "
        f"{report.total_warnings} warning(s)"
    ]
    if not report.entries:
        out.append("  (no matching annotated files)")
    else:
        for entry in report.entries:
            out.append("")
            out.append(f"{entry.file} ({entry.instruction_count} instruction(s))")
            if entry.metadata:
                for k in ("author", "version", "license", "description", "tags"):
                    if k in entry.metadata:
                        out.append(f"  {k}: {entry.metadata[k]}")
            if entry.counters:
                names = ", ".join(f"{c['name']}(limit={c['limit']}@{c['symbol']})" for c in entry.counters)
                out.append(f"  counters: {names}")
            if entry.events:
                ev_str = ", ".join(
                    f"{e['name']}->{e['handler']}" if e["handler"] else e["name"]
                    for e in entry.events
                )
                out.append(f"  events: {ev_str}")
            for diag in entry.diagnostics:
                sev = diag["severity"].upper()
                out.append(f"  [{sev}] line {diag['line']} ({diag['symbol']}): {diag['message']}")
            if entry.missing_required_meta:
                out.append(f"  [POLICY] missing required metadata: {', '.join(entry.missing_required_meta)}")
            for stale in entry.stale_findings:
                out.append(f"  [STALE] {stale}")

    if report.policy_violations:
        out.append("")
        out.append(f"Policy violations: {len(report.policy_violations)} file(s) missing required metadata.")
    if report.stale_findings:
        out.append("")
        out.append(f"Stale annotations: {len(report.stale_findings)} finding(s).")
    return "\n".join(out)


def _md_escape(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def render_catalog_markdown(report: CatalogReport) -> str:
    """Render a GitHub-flavored Markdown catalog report."""
    out: list[str] = [
        "# Phantom Project Catalog",
        "",
        f"- **Scanned files:** {report.scanned_files}",
        f"- **Annotated files:** {report.annotated_files}",
        f"- **Total instructions:** {report.total_instructions}",
        f"- **Diagnostic warnings:** {report.total_warnings}",
        "",
    ]
    if not report.entries:
        out.append("_No matching annotated files found._")
    else:
        out.append("| File | Author | Version | License | Tags | Description | Instructions |")
        out.append("| :--- | :--- | :--- | :--- | :--- | :--- | ---: |")
        for entry in report.entries:
            m = entry.metadata
            tags_str = ", ".join(f"`{t}`" for t in entry.tags) if entry.tags else "—"
            out.append(
                f"| `{_md_escape(entry.file)}` "
                f"| {_md_escape(m.get('author', '—'))} "
                f"| {_md_escape(m.get('version', '—'))} "
                f"| {_md_escape(m.get('license', '—'))} "
                f"| {tags_str} "
                f"| {_md_escape(m.get('description', '—'))} "
                f"| {entry.instruction_count} |"
            )

        all_diags = [
            (entry.file, d) for entry in report.entries for d in entry.diagnostics
        ]
        if all_diags:
            out.append("")
            out.append("## Diagnostics & Notes")
            out.append("")
            for fname, diag in all_diags:
                sev = diag["severity"].upper()
                out.append(
                    f"- **[{sev}]** `{fname}:{diag['line']}` (`{diag['symbol']}`): {diag['message']}"
                )

    if report.policy_violations:
        out.append("")
        out.append("## Policy Violations")
        out.append("")
        for v in report.policy_violations:
            out.append(f"- `{v['file']}`: missing {', '.join(f'`meta.{k}`' for k in v['missing'])}")

    return "\n".join(out)


def render_catalog_json(report: CatalogReport, indent: int = 2) -> str:
    """Render the catalog report as JSON."""
    return json.dumps(report.to_dict(), indent=indent)


def _format_codeowners_handle(author: str) -> str:
    """Convert a ``meta.author`` value into a valid GitHub CODEOWNERS token."""
    raw = author.strip()
    if raw.startswith("@") or ("@" in raw and " " not in raw):
        return raw
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw).strip("-").lower()
    return f"@{slug}" if slug else "@unknown"


def render_catalog_codeowners(report: CatalogReport) -> str:
    """Render a GitHub-compatible CODEOWNERS file derived from ``meta.author``."""
    lines = [
        "# Auto-generated by `phantom catalog --format codeowners`.",
        "# Source of truth: `meta.author(...)` annotations inside source files.",
        "",
    ]
    rows = 0
    for entry in report.entries:
        author = entry.metadata.get("author", "").strip()
        if not author:
            continue
        # Support comma-separated owners in meta.author (e.g. "@alice, @payments-team")
        owners = " ".join(
            _format_codeowners_handle(part) for part in author.split(",") if part.strip()
        )
        path = entry.file.lstrip("./")
        lines.append(f"/{path} {owners}")
        rows += 1
    if rows == 0:
        lines.append("# (no files with meta.author annotations found)")
    return "\n".join(lines)
