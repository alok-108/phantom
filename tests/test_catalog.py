"""Tests for repository-wide `phantom catalog` and AST symbol binding."""

from __future__ import annotations

import json

from phantom.catalog import build_catalog, render_catalog_markdown, render_catalog_text
from phantom.cli import main


def test_catalog_binds_annotations_to_ast_symbols(tmp_path):
    src = (
        '#: phantom:0.1.0 meta.author("Payments Team")\n'
        '#: phantom:0.1.0 meta.version("2.1.0")\n'
        '#: phantom:0.1.0 meta.license("MIT")\n'
        '#: phantom:0.1.0 meta.tags("pci, billing, critical")\n'
        '#: phantom:0.1.0 meta.description("Card checkout flow")\n'
        "\n"
        '#: phantom:0.1.0 diagnostic.warn("Legacy v1 endpoint")\n'
        "def charge(amount: float) -> bool:\n"
        '    #: phantom:0.1.0 counter.create("charges", 500)\n'
        "    return amount > 0\n"
        "\n"
        "class RefundService:\n"
        '    #: phantom:0.1.0 diagnostic.note("Idempotent refund")\n'
        "    def refund(self, tx_id: str) -> None:\n"
        "        pass\n"
    )
    f = tmp_path / "payments.py"
    f.write_text(src, encoding="utf-8")

    report = build_catalog([str(tmp_path)])
    assert report.scanned_files == 1
    assert report.annotated_files == 1
    assert report.total_warnings == 1
    (entry,) = report.entries
    assert entry.metadata["author"] == "Payments Team"
    assert entry.tags == ["pci", "billing", "critical"]

    diag_symbols = {d["message"]: d["symbol"] for d in entry.diagnostics}
    assert diag_symbols["Legacy v1 endpoint"] == "charge"
    assert diag_symbols["Idempotent refund"] == "RefundService.refund"
    assert entry.counters[0]["symbol"] == "charge"

    md = render_catalog_markdown(report)
    assert "# Phantom Project Catalog" in md
    assert "Payments Team" in md
    assert "`pci`, `billing`, `critical`" in md
    assert "Legacy v1 endpoint" in md

    txt = render_catalog_text(report)
    assert "Payments Team" in txt
    assert "Legacy v1 endpoint" in txt


def test_cli_catalog_filters_and_require_meta_gate(tmp_path, capsys):
    a = tmp_path / "a.py"
    a.write_text(
        '#: phantom:0.1.0 meta.author("Core")\n'
        '#: phantom:0.1.0 meta.tags("infra,auth")\n'
        '#: phantom:0.1.0 diagnostic.warn("Needs rotation")\n'
        "x = 1\n",
        encoding="utf-8",
    )
    b = tmp_path / "b.py"
    b.write_text("y = 2\n", encoding="utf-8")

    # Default hides unannotated files
    rc = main(["catalog", "--json", str(tmp_path)])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["scanned_files"] == 2
    assert data["summary"]["annotated_files"] == 1
    assert len(data["files"]) == 1

    # Filter by tag and warnings-only
    rc_tag = main(["catalog", "--json", "--tag", "auth", "--warnings-only", str(tmp_path)])
    assert rc_tag == 0
    assert len(json.loads(capsys.readouterr().out)["files"]) == 1

    rc_miss_tag = main(["catalog", "--json", "--tag", "nonexistent", str(tmp_path)])
    assert rc_miss_tag == 0
    assert json.loads(capsys.readouterr().out)["files"] == []

    # Policy gate: require meta.author and meta.license across repo -> fails with exit 2
    rc_policy = main(
        ["catalog", "--require-meta", "author", "--require-meta", "license", str(tmp_path)]
    )
    assert rc_policy == 2
    out = capsys.readouterr().out
    assert "Policy violations:" in out

    # Write markdown to file with -o
    out_md = tmp_path / "CATALOG.md"
    rc_md = main(["catalog", "--format", "markdown", "-o", str(out_md), str(tmp_path)])
    assert rc_md == 0
    assert out_md.is_file()
    assert "# Phantom Project Catalog" in out_md.read_text(encoding="utf-8")


def test_cli_catalog_missing_path_returns_1(tmp_path, capsys):
    rc = main(["catalog", str(tmp_path / "does_not_exist")])
    assert rc == 1
    assert "not found" in capsys.readouterr().err
