"""Repository-wide Phantom metadata, ownership, and diagnostic catalog.

Scans Python files and directories (never executing host code), extracts
Phantom instructions and metadata, binds each annotation to its nearest
host Python AST symbol (module, class, or function), and renders structured
reports in text, Markdown, or JSON.
"""

from __future__ import annotations

import ast
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from phantom.discovery import discover_python_files
from phantom.ir import InstructionType
from phantom.lines import split_physical_lines
from phantom.parser import parse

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

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": {
                "scanned_files": self.scanned_files,
                "annotated_files": self.annotated_files,
                "matched_files": len(self.entries),
                "total_instructions": self.total_instructions,
                "total_warnings": self.total_warnings,
                "policy_violation_count": len(self.policy_violations),
            },
            "files": [entry.to_dict() for entry in self.entries],
            "policy_violations": self.policy_violations,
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


def _is_annotation_bridge_line(raw: str) -> bool:
    """True if *raw* can sit between a Phantom annotation and its target def/class."""
    stripped = raw.strip()
    return stripped == "" or stripped.startswith("#")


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
) -> CatalogReport:
    """Scan *paths* and construct a ``CatalogReport``."""
    files, missing = discover_python_files(paths, exclude=exclude)
    req_keys = [k.strip().lower() for k in require_meta if k.strip()]

    entries: list[FileCatalogEntry] = []
    policy_violations: list[dict[str, Any]] = []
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
        symbols = _index_ast_symbols(source)

        metadata: dict[str, str] = {}
        tags: list[str] = []
        diagnostics_list: list[dict[str, Any]] = []
        counters: list[dict[str, Any]] = []
        events: list[dict[str, Any]] = []
        instructions_list: list[dict[str, Any]] = []
        encodings_set: set[str] = set()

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
                counters.append(
                    {
                        "name": inst.get_string_arg(0) or "",
                        "limit": inst.get_int_arg(1),
                        "line": inst.source.line,
                        "symbol": symbol,
                    }
                )
            elif inst.type == InstructionType.EVENT_DECLARE:
                events.append(
                    {
                        "kind": "declare",
                        "name": inst.get_string_arg(0) or "",
                        "handler": None,
                        "line": inst.source.line,
                        "symbol": symbol,
                    }
                )
            elif inst.type == InstructionType.EVENT_ON:
                events.append(
                    {
                        "kind": "on",
                        "name": inst.get_string_arg(0) or "",
                        "handler": inst.get_string_arg(1) or "",
                        "line": inst.source.line,
                        "symbol": symbol,
                    }
                )

        if program.instruction_count > 0:
            annotated_files += 1
            total_instructions += program.instruction_count

        missing_meta = [k for k in req_keys if not metadata.get(k)]
        if missing_meta and (include_all or program.instruction_count > 0 or req_keys):
            policy_violations.append(
                {
                    "file": filepath.replace("\\", "/"),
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
                file=filepath.replace("\\", "/"),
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

    if report.policy_violations:
        out.append("")
        out.append(f"Policy violations: {len(report.policy_violations)} file(s) missing required metadata.")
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
