"""The documented examples must behave exactly as the documentation shows."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "docs" / "examples"


def _phantom(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONUTF8="1")
    return subprocess.run(
        [sys.executable, "-m", "phantom", *args],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        cwd=ROOT,
        env=env,
        timeout=60,
    )


def _python(path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(path)], capture_output=True, text=True, encoding="utf-8", timeout=60
    )


@pytest.mark.parametrize("name", ["hello", "comments", "whitespace", "unicode", "hybrid", "events", "policy", "hooks", "counters", "diagnostics"])
def test_plain_python_runs_every_example(name):
    result = _python(EXAMPLES / f"{name}.py")
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "name",
    ["hello", "comments", "whitespace", "unicode", "hybrid", "events", "policy", "hooks", "diagnostics"],
)
def test_examples_check_clean_even_in_strict_mode(name):
    result = _phantom("check", "--strict", f"docs/examples/{name}.py")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "0 error(s), 0 warning(s)" in result.stdout


@pytest.mark.parametrize("invalid_utf8", [False, True])
def test_check_load_failure_omits_empty_summary(tmp_path, invalid_utf8):
    target = tmp_path / "example.py"
    if invalid_utf8:
        target.write_bytes(b"\xff")

    result = _phantom("check", str(target))

    assert result.returncode == 1
    assert ("not valid UTF-8" if invalid_utf8 else "File not found") in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize("host_only", [False, True])
def test_diff_exit_code_documented_usage(tmp_path, host_only):
    original = tmp_path / "program.py"
    candidate = tmp_path / "candidate.py"
    source = '#: phantom:0.1.0 meta.author("original")\nprint(1)\n'
    original.write_text(source, encoding="utf-8")
    candidate.write_text(source.replace('"original"', '"candidate"'), encoding="utf-8")
    flags = ["--host-only"] if host_only else []
    args = ("diff", *flags, "--no-color", str(original), str(candidate))
    normal = _phantom(*args)
    checked = _phantom(*args, "--exit-code")
    assert normal.returncode == 0
    assert checked.returncode == (0 if host_only else 1)
    assert checked.stdout == normal.stdout
    assert checked.stderr == normal.stderr == ""

    candidate.write_text(source.replace("print(1)", "print(2)"), encoding="utf-8")
    changed = _phantom(*args, "--exit-code")
    assert changed.returncode == 1
    assert "-print(1)" in changed.stdout and "+print(2)" in changed.stdout
    assert changed.stderr == ""

    original.unlink()
    missing = _phantom(*args, "--exit-code")
    assert missing.returncode == 2
    assert missing.stdout == ""
    assert "Original file not found" in missing.stderr


def test_comments_run_output():
    result = _phantom("run", "docs/examples/comments.py")
    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "=== Phantom Runtime v0.1.1 ===",
        "[OK] Validation passed (5 instruction(s), 0 warning(s))",
        "Hello, World!",
        "",
        "--- Phantom Diagnostics ---",
        "[INFO] [docs/examples/comments.py:18:0 [comment]] Greeting counter initialised",
    ]


def test_events_run_output():
    result = _phantom("run", "docs/examples/events.py")
    assert result.stdout.splitlines() == [
        "=== Phantom Runtime v0.1.1 ===",
        "[OK] Validation passed (2 instruction(s), 0 warning(s))",
        "[hook] about to run events.py",
        "[hook] finished with exit code 0",
        "Doing the work.",
    ]


def test_counters_run_output():
    result = _phantom("run", "docs/examples/counters.py")
    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "=== Phantom Runtime v0.1.1 ===",
        "[OK] Validation passed (17 instruction(s), 1 warning(s))",
        "Handling request 1",
        "Handling request 2",
        "",
        "--- Phantom Diagnostics ---",
        "[INFO] [docs/examples/counters.py:20:0 [comment]] api_calls at 2/3",
        "[INFO] [docs/examples/counters.py:22:0 [comment]] after decrement: 1/3",
        "[INFO] [docs/examples/counters.py:24:0 [comment]] counter reset to 0/3",
        "[ERROR] RuntimeError: Counter 'api_calls' exceeded limit (3)",
        "[WARNING] RuntimeError: Counter 'api_calls' decremented below 0",
        "[INFO] [docs/examples/counters.py:33:0 [comment]] boundary handling complete",
    ]


def test_diagnostics_run_output():
    result = _phantom("run", "docs/examples/diagnostics.py")
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "=== Phantom Runtime v0.1.1 ===",
        "[OK] Validation passed (2 instruction(s), 0 warning(s))",
        "Average of 3 readings: 12.92",
        "",
        "--- Phantom Diagnostics ---",
        "[INFO] [docs/examples/diagnostics.py:23:0 [comment]] average() expects at least one reading",
        "[WARNING] [docs/examples/diagnostics.py:24:0 [comment]] the readings are hard-coded for this example",
    ]


def test_diagnostics_example_with_the_capability_denied():
    run = _phantom("run", "docs/examples/diagnostics.py", "--deny", "cap.diagnostics")
    assert run.returncode == 2
    assert run.stdout.splitlines() == ["=== Phantom Runtime v0.1.1 ==="]
    assert run.stderr.splitlines() == [
        "[ERROR] docs/examples/diagnostics.py:23:0 [comment]: Instruction 'diagnostic.note' "
        "requires cap.diagnostics, which the capability policy denies",
        "[ERROR] docs/examples/diagnostics.py:24:0 [comment]: Instruction 'diagnostic.warn' "
        "requires cap.diagnostics, which the capability policy denies",
        "Validation failed: 2 error(s), 0 warning(s)",
    ]

    inspect = _phantom("inspect", "docs/examples/diagnostics.py", "--deny", "cap.diagnostics")
    assert inspect.returncode == 0, inspect.stderr
    assert inspect.stdout.count("BLOCKED (denied: cap.diagnostics)") == 2


def test_run_forwards_stdout_and_stderr_without_extra_blank_lines(tmp_path):
    target = tmp_path / "streams.py"
    target.write_text(
        'import sys\nprint("output")\nprint("warning", file=sys.stderr)\n', encoding="utf-8"
    )

    result = _phantom("run", "--quiet", str(target))

    assert result.returncode == 0, result.stderr
    assert result.stdout == "output\n"
    assert result.stderr == "warning\n"


@pytest.mark.parametrize(
    "name,encoding,message",
    [
        ("whitespace", "whitespace", "hidden in whitespace"),
        ("unicode", "unicode", "hidden in zero-width characters"),
    ],
)
def test_encoded_example_diagnostics(name, encoding, message):
    result = _phantom("run", f"docs/examples/{name}.py")
    assert result.returncode == 0
    assert f"[{encoding}]] {message}" in result.stdout
    assert "Executing core Python logic!" in result.stdout


def test_hybrid_example_has_three_instructions_in_three_encodings():
    result = _phantom("inspect", "--json", "docs/examples/hybrid.py")
    import json

    data = json.loads(result.stdout)
    assert [i["encoding"] for i in data["instructions"]] == ["comment", "whitespace", "unicode"]


def test_invalid_example_is_rejected_in_line_order():
    result = _phantom("check", "docs/examples/invalid.py")
    assert result.returncode == 2
    assert "3 error(s), 0 warning(s)" in result.stdout
    lines = [ln for ln in result.stderr.splitlines() if ln.startswith("  -->")]
    assert [ln.rsplit(":", 2)[1] for ln in lines] == ["5", "6", "7"]
    # nothing in the invalid file was executed or imported
    assert "handlers" not in sys.modules


def test_build_examples_is_reproducible(tmp_path):
    before = {p.name: p.read_bytes() for p in EXAMPLES.glob("*.py")}
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "build_examples.py")],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    after = {p.name: p.read_bytes() for p in EXAMPLES.glob("*.py")}
    assert before == after


GEN = "docs/examples/generation"


def test_generation_example_produces_valid_candidate(tmp_path):
    out = tmp_path / "candidate.py"
    result = _phantom(
        "generate", f"{GEN}/program.py", "--intent", "annotate",
        "--plan-file", f"{GEN}/plan.json", "--output", str(out),
    )
    assert result.returncode == 0, result.stderr
    assert '+#: phantom:0.1.0 meta.author("Example plan")' in result.stdout
    assert "Behavior has NOT been executed" in result.stdout
    assert out.read_text(encoding="utf-8").startswith("#: phantom:0.1.0 meta.author")
    original = (ROOT / GEN / "program.py").read_text(encoding="utf-8")
    assert "phantom" not in original  # untouched

    verify = _phantom("verify", f"{GEN}/program.py", str(out))
    assert verify.returncode == 0
    assert "Result: Tested equivalence for the single tested run" in verify.stdout


def test_generation_example_rejects_unknown_instruction():
    result = _phantom(
        "generate", f"{GEN}/program.py", "--intent", "trace",
        "--plan-file", f"{GEN}/bad_plan.json",
    )
    assert result.returncode == 2
    assert "error: instruction 1 (trace.span): unknown instruction" in result.stderr


def test_verify_example_detects_change():
    result = _phantom("verify", f"{GEN}/program.py", f"{GEN}/changed.py")
    assert result.returncode == 1
    assert "Result: Behavior difference detected" in result.stdout
    assert "-12" in result.stderr and "+13" in result.stderr


def test_host_only_diff_is_read_only(tmp_path):
    original = tmp_path / "original.py"
    candidate = tmp_path / "candidate.py"
    host = 'raise RuntimeError("diff must not execute host code")\n'
    original.write_text(host, encoding="utf-8")
    candidate_text = '#: phantom:0.1.0 meta.author("Example")\n' + host
    candidate.write_text(candidate_text, encoding="utf-8")

    result = _phantom("diff", "--host-only", str(original), str(candidate))

    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""
    assert original.read_text(encoding="utf-8") == host
    assert candidate.read_text(encoding="utf-8") == candidate_text


def test_policy_example_security_flags():
    """Test policy.py with --deny and --handlers-from flags."""
    # Test inspect with --deny (inspect prints to stdout)
    inspect_res = _phantom("inspect", "docs/examples/policy.py", "--deny", "cap.counters")
    assert inspect_res.returncode == 0, inspect_res.stderr
    assert "BLOCKED (denied: cap.counters)" in inspect_res.stdout

    # Test run with --deny (validation errors go to stderr)
    deny_res = _phantom("run", "docs/examples/policy.py", "--deny", "cap.counters")
    assert deny_res.returncode == 2
    assert "requires cap.counters, which the capability policy denies" in deny_res.stderr

    # Test allowed handlers path
    allowed_res = _phantom("run", "docs/examples/policy.py", "--handlers-from", "docs/examples")
    assert allowed_res.returncode == 0, allowed_res.stderr
    assert "[hook] starting docs/examples/policy.py" in allowed_res.stdout

    # Test blocked handlers path (diagnostics/errors go to stderr)
    blocked_res = _phantom("run", "docs/examples/policy.py", "--handlers-from", "/tmp/elsewhere")
    assert "is not allowed by the handler policy" in blocked_res.stdout

