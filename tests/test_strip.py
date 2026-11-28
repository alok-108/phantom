"""Tests for `phantom strip` (Phantom layer removal and invisible-Unicode sanitizer)."""

from __future__ import annotations

from phantom.cli import main
from phantom.encoding import UnicodeEncoder
from phantom.strip import strip_invisible, strip_phantom
from phantom.validator import audit_source


def test_strip_phantom_removes_comment_and_zw_layers_and_preserves_ast():
    zw_block = UnicodeEncoder.encode_block('phantom:0.1.0 diagnostic.note("hidden")')
    source = (
        '#: phantom:0.1.0 meta.author("Ada")\n'
        "def add(a: int, b: int) -> int:\n"
        "    return a + b\n"
        f"{zw_block}\n"
    )
    res = strip_phantom(source)
    assert res.changed is True
    assert res.ast_preserved is True
    assert res.removed_lines >= 2
    assert "meta.author" not in res.source
    assert "#:zw:begin" not in res.source
    assert "def add(a: int, b: int) -> int:" in res.source


def test_strip_invisible_cleans_bidi_zw_and_tag_chars():
    rlo = chr(0x202E)
    zwsp = chr(0x200B)
    tag_a = chr(0xE0041)
    dirty = f"def ok():\n    # safe{rlo}{zwsp}{tag_a} comment\n    return 42\n"
    assert len(audit_source(dirty, "dirty.py")) >= 3

    res = strip_invisible(dirty)
    assert res.changed is True
    assert res.removed_chars == 3
    assert res.ast_preserved is True
    assert audit_source(res.source, "clean.py") == []
    assert "# safe comment" in res.source


def test_cli_strip_modes(tmp_path, capsys):
    rlo = chr(0x202E)
    src = tmp_path / "app.py"
    src.write_text(
        f'#: phantom:0.1.0 diagnostic.note("hi")\nx = 1  # {rlo}sneaky\n',
        encoding="utf-8",
    )

    # --check exits 1 when file has Phantom layer
    assert main(["strip", "--check", str(src)]) == 1
    assert "would strip" in capsys.readouterr().err

    # --invisible-only --check exits 1 when invisible char present
    assert main(["strip", "--invisible-only", "--check", str(src)]) == 1
    assert "1 invisible character(s)" in capsys.readouterr().err

    # stdout mode leaves file untouched
    assert main(["strip", str(src)]) == 0
    stdout = capsys.readouterr().out
    assert "diagnostic.note" not in stdout
    assert "diagnostic.note" in src.read_text(encoding="utf-8")

    # --output writes to separate file
    out_file = tmp_path / "clean.py"
    assert main(["strip", "--invisible-only", "-o", str(out_file), str(src)]) == 0
    assert rlo not in out_file.read_text(encoding="utf-8")
    assert main(["strip", "--invisible-only", "--check", str(out_file)]) == 0

    # --output and --in-place conflict -> exit 1
    assert main(["strip", "--in-place", "-o", str(out_file), str(src)]) == 1
    assert "cannot be combined" in capsys.readouterr().err

    # --in-place rewrites cleanly
    assert main(["strip", "--in-place", str(src)]) == 0
    assert "diagnostic.note" not in src.read_text(encoding="utf-8")
    assert main(["strip", "--check", str(src)]) == 0
