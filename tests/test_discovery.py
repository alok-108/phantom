"""Tests for recursive file discovery and directory scanning in `phantom check`."""

from __future__ import annotations

import json

from phantom.cli import main
from phantom.discovery import discover_python_files


def test_discover_python_files_walks_and_skips_ignored_dirs(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "pkg" / "b.txt").write_text("not python\n", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "ignored.py").write_text("x = 2\n", encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "cached.py").write_text("x = 3\n", encoding="utf-8")
    (tmp_path / "demo.egg-info").mkdir()
    (tmp_path / "demo.egg-info" / "meta.py").write_text("x = 4\n", encoding="utf-8")

    files, missing = discover_python_files([str(tmp_path)])
    assert missing == []
    assert len(files) == 1
    assert files[0].endswith("a.py")


def test_discover_python_files_exclude_and_missing(tmp_path):
    (tmp_path / "keep.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "skip_me.py").write_text("x = 2\n", encoding="utf-8")

    files, missing = discover_python_files(
        [str(tmp_path), str(tmp_path / "nope.py")],
        exclude=("skip_*.py",),
    )
    assert len(files) == 1
    assert files[0].endswith("keep.py")
    assert len(missing) == 1
    assert missing[0].endswith("nope.py")


def test_discover_python_files_deduplicates(tmp_path):
    f = tmp_path / "dup.py"
    f.write_text("x = 1\n", encoding="utf-8")
    files, missing = discover_python_files([str(f), str(tmp_path)])
    assert missing == []
    assert len(files) == 1


def test_cli_check_directory_strict_catches_bidi_and_respects_exclude(tmp_path, capsys):
    good = tmp_path / "good.py"
    good.write_text('#: phantom:0.1.0 meta.author("Team")\nx = 1\n', encoding="utf-8")
    bad = tmp_path / "bad.py"
    rlo = chr(0x202E)
    bad.write_text(f"x = 1  # {rlo}hidden\n", encoding="utf-8")

    rc = main(["check", "--strict", "--json", str(tmp_path)])
    assert rc == 2
    data = json.loads(capsys.readouterr().out)
    assert len(data) == 2
    by_name = {entry["file"].replace("\\", "/").split("/")[-1]: entry for entry in data}
    assert by_name["good.py"]["valid"] is True
    assert by_name["bad.py"]["valid"] is False

    # Excluding bad.py makes the directory check pass cleanly.
    rc2 = main(["check", "--strict", "--exclude", "bad.py", str(tmp_path)])
    assert rc2 == 0
    out2 = capsys.readouterr().out
    assert "0 error(s), 0 warning(s)" in out2
