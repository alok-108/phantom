# Phantom

🌐 **Translations:** [हिन्दी](docs/hi/README.md) · [Deutsch](docs/de/QUICKSTART.md) · [Español](docs/es/QUICKSTART.md) · [Português (Brasil)](docs/pt-BR/QUICKSTART.md) · [Français](docs/fr/QUICKSTART.md) · [简体中文](docs/zh-CN/QUICKSTART.md) · [日本語](docs/ja/QUICKSTART.md) · [Bahasa Indonesia](docs/id/QUICKSTART.md) · [Tiếng Việt](docs/vi/QUICKSTART.md)

[![tests](https://github.com/alok-108/phantom/actions/workflows/tests.yml/badge.svg)](https://github.com/alok-108/phantom/actions/workflows/tests.yml)
[![release](https://img.shields.io/github/v/release/alok-108/phantom)](https://github.com/alok-108/phantom/releases)
[![license: MIT](https://img.shields.io/github/license/alok-108/phantom)](LICENSE)
[![python](https://img.shields.io/badge/python-3.10%E2%80%933.13-blue)](docs/COMPATIBILITY.md)
[![good first issues](https://img.shields.io/github/issues/alok-108/phantom/good%20first%20issue?label=good%20first%20issues&color=7057ff)](https://github.com/alok-108/phantom/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
[![first timers only](https://img.shields.io/badge/first--timers--only-friendly-blue.svg)](https://github.com/alok-108/phantom/issues?q=is%3Aissue+is%3Aopen+label%3A%22first-timers-only%22)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![discussions](https://img.shields.io/github/discussions/alok-108/phantom)](https://github.com/alok-108/phantom/discussions)
[![GitHub stars](https://img.shields.io/github/stars/alok-108/phantom?style=social)](https://github.com/alok-108/phantom/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/alok-108/phantom?style=social)](https://github.com/alok-108/phantom/network/members)

> **Contributors welcome.** New here? ⭐ **Star this repository** to bookmark it, pick a [good first issue](https://github.com/alok-108/phantom/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) (comment `/take` to claim instantly!), read the [Contributor Guide](docs/CONTRIBUTOR_GUIDE.md), and say hello in [Discussions](https://github.com/alok-108/phantom/discussions). Adding a new instruction takes four code edits. Issues labelled `mentor available` come with maintainer help. [Open in a Codespace](https://codespaces.new/alok-108/phantom) for a ready-to-go environment.

**Phantom** is a zero-dependency dual-layer toolkit for Python: **audit entire repositories for hidden Unicode / Trojan Source attacks**, **build AST-bound ownership & provenance catalogs without imports**, and **embed a typed, validated instruction layer in ordinary Python comments**.

> Version **0.1.1** — zero runtime dependencies, tested on Python 3.10–3.13, and honest about what it does not do (see [Limitations](#current-limitations)).

<p align="center">
  <img src="docs/assets/demo.svg" alt="Terminal demo: python ignores the Phantom lines; phantom check validates them; phantom run applies them; phantom generate proposes them as a diff" width="100%">
</p>

## Why use Phantom?

Phantom solves three practical problems in Python repositories without adding a single runtime dependency or modifying your code's AST:

1. **Zero-dependency Hidden-Unicode & Trojan Source Scanner (`phantom check --strict .`)**
   Recursively scans any Python repository for bidirectional overrides (CVE-2021-42574), zero-width smuggling, Hangul fillers, variation selectors, and Unicode tag-block LLM prompt injections (`U+E0000–U+E0FFF`). Exports **JSON** and **SARIF 2.1.0** for GitHub Code Scanning, and strips hidden characters safely with `phantom strip --invisible-only`.
2. **Zero-Import Ownership, Provenance & Audit Catalog (`phantom catalog .`)**
   Annotate modules, classes, or functions with `meta.author`, `meta.license`, `meta.version`, `meta.tags`, `meta.description`, and `diagnostic.warn` in plain `#:` comments — no imports, no decorators, zero runtime overhead. Aggregate your whole repo into Markdown (`--format markdown -o CATALOG.md`) or JSON, bind annotations to Python AST symbols, and enforce compliance in CI with `--require-meta author --require-meta license`.
3. **AST-Verified Dual-Layer Instrumentation & Local/Cloud AI Generation (`phantom generate`)**
   Keep operational scaffolding (lifecycle hooks, bounded counters, diagnostics) in a typed, capability-gated second layer. Generate annotations safely via **local Ollama** (private, offline, zero dependencies), **OpenAI / OpenRouter / Groq / vLLM**, or **Gemini** — insert-only, AST-checked, and never rewriting your host code.

- **Your code stays untouched.** `python app.py` runs it identically; `phantom strip` cleanly extracts pure Python.
- **Zero core dependencies.** Pure Python standard library (`>=3.10`), including HTTP support for OpenAI-compatible and Ollama endpoints.
- **13 typed instructions & strict security gates.** Formal grammar, capability policies, SARIF/JSON exports, and pre-commit + GitHub Action integration.

## Try it in 30 seconds

```bash
pip install "git+https://github.com/alok-108/phantom.git"

# 1. Audit any Python repo for hidden Unicode / Trojan Source characters
phantom check --strict .

# 2. Generate a Markdown ownership & diagnostics catalog for a repo
phantom catalog docs/examples --format markdown

# 3. Run a dual-layer Python file (zero imports in host code)
printf 'print("Hello")\n#: phantom:0.1.0 diagnostic.note("it works")\n' > hello.py
phantom run hello.py
```

You should see `Hello` followed by a Phantom diagnostic `it works`. (Not on PyPI yet; see [docs/RELEASING.md](docs/RELEASING.md).)

If Phantom is useful to your team or workflow, a star helps other developers discover it. If you want to shape it, the [good first issues](https://github.com/alok-108/phantom/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) are the best way in.

## What it is

```python
def process_payment(amount: float) -> bool:
    return amount > 0

#: phantom:0.1.0 meta.author("Payments team")
#: phantom:0.1.0 counter.create("payments", 1000)
#: phantom:0.1.0 diagnostic.note("Payment module annotated")
```

- `python app.py` runs your code; Phantom lines are comments and are **not** executed by stock Python.
- `phantom run app.py` parses and validates the instruction layer, applies it, then runs your unmodified file as a subprocess.

Phantom does not modify Python, install import hooks, or change your environment. The execution model is spelled out in [docs/RUNTIME.md](docs/RUNTIME.md).

## Features

- **13 typed instructions**: events, bounded counters, diagnostic notes/warnings, and provenance metadata (`author`, `version`, `license`, `tags`, `description`) ([reference](docs/LANGUAGE_GUIDE.md)).
- **Recursive repo auditing**: `phantom check --strict .` scans entire repositories (skipping `.git`, `.venv`, `__pycache__`) with `--exclude`, `--json`, and **SARIF 2.1.0** output.
- **Project catalog & compliance gates**: `phantom catalog . --format markdown` builds AST-bound ownership and diagnostic reports and enforces `--require-meta` policies in CI.
- **Safe stripping & Unicode sanitization**: `phantom strip` extracts pure host Python (AST-verified) or removes hidden invisible/bidirectional characters (`--invisible-only`).
- **Four encodings**: **comment** (recommended), whitespace, zero-width Unicode, hybrid ([ENCODINGS.md](docs/ENCODINGS.md)).
- **Multi-provider LLM generator**: built-in zero-dependency **Ollama** (local/private) and **OpenAI-compatible** (`openai`, OpenRouter, Groq, vLLM) providers plus optional **Gemini** ([GENERATOR.md](docs/GENERATOR.md)).
- **Python library API**: import `parse`, `validate`, `audit_source`, `build_catalog`, `strip_phantom`, `strip_invisible`, and `PhantomRuntime` directly from `phantom`.
- **Zero core runtime dependencies.** No network calls unless you run `generate` with a remote provider and consent.

## Install

Python ≥ 3.10.

```bash
pip install .                 # core
pip install -e ".[dev]"       # development (pytest, ruff)
pip install -e ".[llm]"       # optional: google-genai for `phantom generate`
```

See [docs/INSTALLATION.md](docs/INSTALLATION.md) for details and editor support.
Kate and KWrite users can install [the Phantom syntax definition](scripts/syntax/phantom.xml)
using the [Kate / KWrite instructions](docs/INSTALLATION.md#kate--kwrite).

## Quick start

```bash
phantom check   docs/examples/comments.py     # validate, run nothing
phantom inspect docs/examples/comments.py     # show decoded instructions
phantom run     docs/examples/comments.py     # apply instructions, run the host
```

```text
=== Phantom Runtime v0.1.1 ===
[OK] Validation passed (5 instruction(s), 0 warning(s))
Hello, World!

--- Phantom Diagnostics ---
[INFO] [docs/examples/comments.py:18:0 [comment]] Greeting counter initialised
```

Walkthrough: [docs/QUICKSTART.md](docs/QUICKSTART.md).

## Commands

| Command | Purpose | Executes your code? |
| :--- | :--- | :--- |
| `phantom check PATH... [--strict] [--json] [--format sarif] [--exclude GLOB] [--deny CAP]` | Recursively validate files or directories and audit hidden Unicode; exit 2 on errors | No |
| `phantom catalog [PATH...] [--format text\|markdown\|json] [--author S] [--tag T] [--require-meta KEY] [-o FILE]` | Build an AST-bound repository metadata, ownership, and diagnostic catalog (exit 2 on missing required metadata) | No |
| `phantom strip FILE [--invisible-only] [--check] [-o FILE \| --in-place]` | Remove Phantom layers (AST-verified) or sanitize invisible/bidi Unicode characters | No |
| `phantom inspect FILE [--json] [--strict] [--deny CAP] [--allow-only CAP]` | Show recognised instructions, locations, capabilities, and parse errors | No |
| `phantom run FILE [--timeout SEC] [--max-output BYTES] [--deny CAP] [--handlers-from DIR] [-- ARGS]` | Validate, apply instructions, and run the host; exits with the host's status | **Yes** |
| `phantom generate FILE --intent TEXT [--provider gemini\|openai\|ollama] [--model M] [--base-url URL] [--allow-remote]` | Propose an AST-verified candidate with Phantom instructions | No (local Ollama stays offline; remote providers require consent) |
| `phantom diff ORIGINAL CANDIDATE [--host-only] [--exit-code]` | Unified diff; opt in to exit 1 on differences, 2 on errors | No |
| `phantom verify ORIGINAL CANDIDATE [--args ...] [--stdin-file FILE]` | Run both and compare stdout/stderr/exit code across test cases | **Yes** (both) |

`python -m phantom …` is equivalent to `phantom …`.

## Instructions

| Instruction | Effect |
| :--- | :--- |
| `event.declare(name)` | declare an event |
| `event.on(event, handler)` | register `"module.function"` for a declared event |
| `diagnostic.note(message)` | record a located informational note |
| `diagnostic.warn(message)` | record a located warning diagnostic |
| `counter.create(name, limit)` | bounded counter (`limit > 0`) |
| `counter.increment(name)` | add 1 (logs an error diagnostic past the limit) |
| `counter.decrement(name)` | subtract 1 (logs an error diagnostic below 0) |
| `counter.reset(name)` | reset counter value back to 0 |
| `meta.author(name)` | record module/component owner or author |
| `meta.version(version)` | record module or annotation schema version |
| `meta.license(spdx)` | record SPDX license identifier |
| `meta.tags(csv)` | record comma-separated classification tags |
| `meta.description(text)` | record short description of the instruction layer |

Instruction effects are applied **at initialisation, before the host starts**, not when execution reaches the line. Only the lifecycle events `phantom.pre_execute`, `phantom.post_execute` and `phantom.shutdown` are fired.

## LLM generator

`phantom generate` asks a model for a JSON plan from the real instruction registry, validates it, inserts the instructions as new lines at a location it resolves itself, and checks that the result is valid Python, valid Phantom, and has an **identical Python AST** to your original. It never overwrites your file and never runs the candidate.

- **Local & private (zero dependencies):** `phantom generate app.py --provider ollama --model llama3.2 --intent "add provenance metadata" -o candidate.py`
- **OpenAI-compatible (zero dependencies):** `OPENAI_API_KEY=... phantom generate app.py --provider openai --model gpt-4o-mini --allow-remote --intent "..." -o candidate.py` (works with OpenAI, OpenRouter, Groq, Together, vLLM via `--base-url` or `OPENAI_BASE_URL`)
- **Gemini:** `GEMINI_API_KEY=... phantom generate app.py --provider gemini --allow-remote --intent "..." -o candidate.py`

Remote providers always require explicit consent (`--allow-remote`). Details and limits: [docs/GENERATOR.md](docs/GENERATOR.md).

## Security notes

- Parsing, `check`, `inspect`, `diff` never execute or rewrite your files (covered by tests).
- Instruction arguments are literals; nothing decoded is passed to `eval`/`exec`/a shell.
- **`phantom run` executes the file, and handler paths import modules** — only run files you trust. There is no sandbox.
- Whitespace / zero-width encodings are not secret or secure; `--strict` exists to surface them.

See [SECURITY.md](SECURITY.md) and [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).

## Current limitations

- Python hosts only; instructions cannot hook into host control flow.
- Custom events can be declared but not fired from host code.
- Whitespace and zero-width encodings are fragile under formatters and normalisation.
- `verify` compares one run; it is not a proof of equivalence.
- CI has passed on Python 3.10–3.13 on Ubuntu and Windows; macOS is untested.
- **Phantom C** (a dual-layer model for compiled languages and a study of observer visibility) is a long-term **research vision**, not implemented: [docs/research/PHANTOM_C.md](docs/research/PHANTOM_C.md). Status of every feature: [docs/RESEARCH_STATUS.md](docs/RESEARCH_STATUS.md).

## Tests

```bash
pytest                                   # full suite
pytest --cov=phantom --cov-report=term-missing
ruff check src tests scripts
python scripts/verify_release.py         # release consistency gates
```

## Contributing

Contributions of every size are welcome: bug fixes, tests, docs, new instructions, encodings, LLM providers and research experiments. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the step-by-step [Contributor Guide](docs/CONTRIBUTOR_GUIDE.md) (adding an instruction takes four code edits). Ideas are tracked as GitHub issues labelled `good first issue`, `help wanted`, `mentor available` and `needs design`. Before a pull request run `ruff check src tests scripts`, `pytest` and `python scripts/verify_release.py`. Questions and ideas are welcome in [Discussions](https://github.com/alok-108/phantom/discussions); maintainers are listed in [MAINTAINERS.md](MAINTAINERS.md) and design decisions in [docs/adr/](docs/adr/).

### Contributors

<a href="https://github.com/alok-108/phantom/graphs/contributors"><img src="https://contrib.rocks/image?repo=alok-108/phantom" alt="Contributors"></a>

Everyone who has a pull request merged is thanked in the release notes.

### Star History

[![Star History Chart](https://api.star-history.com/svg?repos=alok-108/phantom&type=Date)](https://star-history.com/#alok-108/phantom&Date)

---

### ⭐ Support Phantom

If you find this project interesting, please consider **starring the repository ⭐** and sharing it! It helps other developers discover dual-layer programming.

## Documentation

[SPECIFICATION](SPECIFICATION.md) · [VISION](VISION.md) · [ROADMAP](ROADMAP.md) · [CHANGELOG](CHANGELOG.md) · [SECURITY](SECURITY.md) · [CONTRIBUTING](CONTRIBUTING.md)

Guides: [Contributor guide](docs/CONTRIBUTOR_GUIDE.md) · [Installation](docs/INSTALLATION.md) · [CI](docs/CI.md) · [Quickstart](docs/QUICKSTART.md) · [Language](docs/LANGUAGE_GUIDE.md) · [Encodings](docs/ENCODINGS.md) · [Runtime](docs/RUNTIME.md) · [Generator](docs/GENERATOR.md) · [Architecture](docs/ARCHITECTURE.md) · [Compatibility](docs/COMPATIBILITY.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [FAQ](docs/FAQ.md) · [Threat model](docs/THREAT_MODEL.md) · [Research status](docs/RESEARCH_STATUS.md)

Research: [overview](docs/research/README.md) · [Phantom C](docs/research/PHANTOM_C.md) · [Observability](docs/research/OBSERVABILITY.md) · [Method](docs/research/EXPERIMENTAL_METHOD.md)

## License

MIT — see [LICENSE](LICENSE).
