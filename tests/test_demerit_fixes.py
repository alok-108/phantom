"""Comprehensive tests for polyglot support, homoglyph auditing, hardened
sandbox execution, live in-process tracing, encoding conversion, stale
annotation detection, CODEOWNERS generation, and `phantom init`.
"""

from __future__ import annotations

import json
import os

from phantom.cli import main
from phantom.encoding import UnicodeEncoder
from phantom.host import execute_host_program
from phantom.live import trace_session
from phantom.strip import convert_encoding
from phantom.validator import audit_homoglyphs


def test_polyglot_check_and_catalog_js_go_rust(tmp_path, capsys):
    ts_file = tmp_path / "checkout.ts"
    ts_file.write_text(
        '//: phantom:0.1.0 meta.author("@frontend-team")\n'
        '//: phantom:0.1.0 diagnostic.warn("Legacy checkout flow")\n'
        "export async function submitOrder(id: string) {\n"
        "  return id;\n"
        "}\n",
        encoding="utf-8",
    )
    rs_file = tmp_path / "billing.rs"
    rs_file.write_text(
        '//: phantom:0.1.0 meta.author("Rust Core")\n'
        '//: phantom:0.1.0 meta.tags("billing,rust")\n'
        "pub fn charge_card() -> bool { true }\n",
        encoding="utf-8",
    )

    assert main(["check", "--polyglot", "--strict", str(tmp_path)]) == 0
    assert "0 error(s), 0 warning(s)" in capsys.readouterr().out

    assert main(["catalog", "--polyglot", "--json", str(tmp_path)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["scanned_files"] == 2
    assert data["summary"]["annotated_files"] == 2
    by_name = {e["file"].split("/")[-1]: e for e in data["files"]}
    assert by_name["checkout.ts"]["diagnostics"][0]["symbol"] == "submitOrder"
    assert by_name["billing.rs"]["instructions"][0]["symbol"] == "charge_card"


def test_homoglyph_audit_catches_spoof_and_ignores_international_comments(tmp_path, capsys):
    cyrillic_a = chr(0x0430)
    greek_alpha = chr(0x03B1)

    spoofed = f"p{cyrillic_a}yment = 100\nis_{greek_alpha}dmin = False\n"
    findings = audit_homoglyphs(spoofed, "spoof.py")
    assert len(findings) == 2
    assert "U+0430" in findings[0].message
    assert "U+03B1" in findings[1].message

    # Ordinary international comments must not produce false positives
    clean = "# Привет мир — café 日本語\nnormal_var = 42\n"
    assert audit_homoglyphs(clean, "clean.py") == []

    bad_file = tmp_path / "bad.py"
    bad_file.write_text(spoofed, encoding="utf-8")
    assert main(["check", "--homoglyphs", str(bad_file)]) == 2
    assert "homoglyph" in capsys.readouterr().err.lower()


def test_sandbox_scrubs_secrets_and_isolates_cwd(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PHANTOM_SUPER_SECRET_KEY", "do-not-leak-me")
    script = tmp_path / "probe.py"
    script.write_text(
        "import os, pathlib\n"
        'print("SECRET=" + os.environ.get("PHANTOM_SUPER_SECRET_KEY", "ABSENT"))\n'
        'pathlib.Path("relative_artifact.txt").write_text("hi", encoding="utf-8")\n',
        encoding="utf-8",
    )

    res = execute_host_program(str(script), sandbox=True)
    assert res.exit_code == 0
    assert "SECRET=ABSENT" in res.stdout
    # Relative write stayed inside the temporary sandbox dir, not current cwd or tmp_path
    assert not (tmp_path / "relative_artifact.txt").exists()
    assert not os.path.exists("relative_artifact.txt")

    # Verify CLI --sandbox works and rejects --live + --sandbox together
    assert main(["run", "--sandbox", str(script)]) == 0
    assert "SECRET=ABSENT" in capsys.readouterr().out
    assert main(["run", "--live", "--sandbox", str(script)]) == 1
    assert "cannot be combined" in capsys.readouterr().err


def test_live_in_process_tracing_counts_actual_function_calls(tmp_path, capsys):
    app = tmp_path / "live_app.py"
    app.write_text(
        '#: phantom:0.1.0 counter.create("work_calls", 10)\n'
        "\n"
        '#: phantom:0.1.0 counter.increment("work_calls")\n'
        "def do_work(n: int) -> int:\n"
        "    return n * 2\n"
        "\n"
        "total = sum(do_work(i) for i in range(4))\n"
        'print(f"TOTAL={total}")\n',
        encoding="utf-8",
    )

    rc = main(["run", "--live", str(app)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "TOTAL=12" in out
    assert "do_work: 4 call(s)" in out
    assert "work_calls: 4/10" in out


def test_trace_session_context_manager_for_regular_python(tmp_path):
    mod_file = tmp_path / "calc_mod.py"
    mod_file.write_text(
        '#: phantom:0.1.0 counter.create("hits", 5)\n'
        '#: phantom:0.1.0 counter.increment("hits")\n'
        "def square(x: int) -> int:\n"
        "    return x * x\n",
        encoding="utf-8",
    )

    import importlib.util

    spec = importlib.util.spec_from_file_location("calc_mod", str(mod_file))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    with trace_session([str(mod_file)]) as session:
        assert mod.square(3) == 9
        assert mod.square(4) == 16

    assert session.stats["square"].calls == 2
    assert session.runtime.get_counter("hits") == (2, 5)


def test_convert_migrates_zw_to_formatter_safe_comments(tmp_path, capsys):
    zw_block = UnicodeEncoder.encode_block('phantom:0.1.0 meta.author("Ada")')
    src = f"x = 1\n{zw_block}\n"

    res = convert_encoding(src)
    assert res.changed is True
    assert res.ast_preserved is True
    assert "#:zw:begin" not in res.source
    assert '#: phantom:0.1.0 meta.author("Ada")' in res.source

    f = tmp_path / "zw_app.py"
    f.write_text(src, encoding="utf-8")
    out_f = tmp_path / "comment_app.py"
    assert main(["convert", str(f), "--to", "comment", "-o", str(out_f)]) == 0
    converted = out_f.read_text(encoding="utf-8")
    assert "#:zw:begin" not in converted
    assert '#: phantom:0.1.0 meta.author("Ada")' in converted


def test_catalog_check_stale_and_codeowners_export(tmp_path, capsys):
    f1 = tmp_path / "stale.py"
    f1.write_text(
        '#: phantom:0.1.0 meta.author("@payments-team, @alice")\n'
        '#: phantom:0.1.0 counter.create("unused_counter", 5)\n'
        '#: phantom:0.1.0 event.declare("orphan.event")\n'
        "x = 1\n",
        encoding="utf-8",
    )

    # --check-stale flags unused counter and unhandled event with exit 2
    assert main(["catalog", "--check-stale", str(tmp_path)]) == 2
    out = capsys.readouterr().out
    assert "unused_counter" in out
    assert "orphan.event" in out

    # --format codeowners generates GitHub CODEOWNERS entries
    assert main(["catalog", "--format", "codeowners", str(tmp_path)]) == 0
    co = capsys.readouterr().out
    assert "@payments-team @alice" in co
    assert "stale.py" in co


def test_phantom_init_scaffolds_ci_and_precommit(tmp_path, capsys):
    assert main(["init", "--dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    wf = tmp_path / ".github" / "workflows" / "phantom.yml"
    pc = tmp_path / ".pre-commit-config.yaml"
    assert wf.is_file()
    assert pc.is_file()
    assert "--homoglyphs" in wf.read_text(encoding="utf-8")
    assert "phantom-strict" in pc.read_text(encoding="utf-8")
    assert "Created:" in out

    # Second run without --force skips existing files
    assert main(["init", "--dir", str(tmp_path)]) == 0
    assert "Skipped" in capsys.readouterr().out

    # With --force overwrites cleanly
    assert main(["init", "--dir", str(tmp_path), "--force"]) == 0
    assert "Created:" in capsys.readouterr().out
