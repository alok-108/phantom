# Phantom Installation Guide

This guide provides step-by-step instructions for installing and verifying the Phantom language toolchain across Windows, macOS, and Linux.

---

## System Requirements

- **Python:** Version **3.10**, **3.11**, **3.12**, or **3.13**.
- **Operating System:**
  - Windows 10 / 11 / Server 2019+ (x86_64, ARM64)
  - macOS 12+ (Apple Silicon or Intel)
  - Linux (Ubuntu 20.04+, Debian 11+, Fedora 38+, Arch, etc.)
- **Character Encoding:** UTF-8 locale support is required.

---

## Supported Python Versions Matrix

| Python Version | Status | Notes |
| :--- | :--- | :--- |
| **Python 3.9 and older** | :x: Unsupported | Lacks modern typing and standard library features required by Phantom IR. |
| **Python 3.10** | :white_check_mark: Supported | Minimum version; passes the CI test matrix. |
| **Python 3.11** | :white_check_mark: Supported | Passes the CI test matrix. |
| **Python 3.12** | :white_check_mark: Supported | Passes the CI test matrix. |
| **Python 3.13** | :white_check_mark: Supported | The version the test suite was run on. |

---

## Virtual Environment Setup (Recommended)

Always install Phantom within an isolated Python virtual environment to prevent package version conflicts.

### On macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### On Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

*(If script execution is disabled on Windows, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` first.)*

### On Windows (Command Prompt)
```cmd
python -m venv .venv
.\.venv\Scripts\activate.bat
```

---

## Installation Methods

### Option 1: Standard Installation from Source
To install Phantom into your active Python environment:
```bash
# from the repository root (https://github.com/alok-108/phantom); no package is published on PyPI
pip install .
```

### Option 2: Editable Development Installation
If you plan to modify Phantom or contribute code:
```bash
pip install -e ".[dev]"
```
This installs `pytest`, `pytest-cov`, and `ruff` in addition to the core `phantom` package.

### Option 3: Installation with LLM Generator Support
The optional generator talks to a remote LLM provider (Google Gemini). Installing the extra sends nothing anywhere; code is sent only when you run `phantom generate` and consent. To install the dependency:
```bash
pip install -e ".[llm]"
```
Or install all dependencies (both developer tools and LLM packages):
```bash
pip install -e ".[all]"
```
This pulls in `google-genai>=1.0.0`.

---

## Verifying the Installation

### 1. Verify the CLI
Run the `phantom` CLI to confirm that the entry point is available on your `PATH`:
```bash
phantom --help
```
Expected output:
```text
usage: phantom [-h] [--version] {check,inspect,run,generate,diff,verify} ...

Phantom dual-layer programming language CLI
```

### 2. Verify Python Import and Version
Check the library version directly from Python:
```bash
python -c "import phantom; print(phantom.__version__)"
```
Expected output:
```text
0.1.1
```

---

## Platform-Specific Notes

### Windows
- **UTF-8 Console Output:** PowerShell and Windows Command Prompt default to legacy code pages (e.g., CP437 or CP1252) on older systems. To ensure accurate rendering of Unicode zero-width diagnostics, set the UTF-8 code page:
  ```powershell
  [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
  ```
  Or set the environment variable:
  ```powershell
  $env:PYTHONUTF8 = "1"
  ```
- **Line Endings:** Phantom's parser handles both Windows CRLF (`\r\n`) and Unix LF (`\n`) line endings transparently.

### macOS
- **System Python vs. Homebrew:** Avoid modifying the macOS system Python (`/usr/bin/python3`). We recommend using a modern Python installed via Homebrew (`brew install python@3.12`) or `pyenv`.

### Linux
- **Header Packages:** When compiling CPython or installing virtual environments on minimal server distros (e.g., Alpine or Ubuntu Server), ensure `python3-venv` and `python3-pip` are installed:
  ```bash
  sudo apt-get install python3-venv python3-pip
  ```

---

## Troubleshooting Installation Issues

- **Command Not Found: `phantom`:** Ensure your virtual environment is activated (`which phantom` or `where.exe phantom`). If not using a virtual environment, ensure your user script directory (e.g., `~/.local/bin` or `%APPDATA%\Python\Python31x\Scripts`) is in your system's `PATH`.
- **Hatchling Build Failure:** Phantom uses `hatchling` as its build backend. Ensure `pip` is updated to the latest version:
  ```bash
  pip install --upgrade pip
  ```

## Shell Completions

Bash and zsh users get tab completion for subcommands and flags from
`scripts/completions/phantom.bash` and `scripts/completions/phantom.zsh`.
For bash, source the script from `~/.bashrc`:

```bash
source scripts/completions/phantom.bash
```

For zsh, copy the script to a directory on `$fpath` as `_phantom`
(e.g. `~/.zsh/completions/_phantom`) and run
`autoload -Uz compinit && compinit`.

PowerShell users get tab completion for subcommands and flags from
`scripts/completions/phantom.ps1`. Dot-source it from `$PROFILE`:

```powershell
. scripts/completions/phantom.ps1
```

Fish users get tab completion for subcommands and flags from
`scripts/completions/phantom.fish`. Copy or symlink it into fish's
completions directory, then start a new shell:

```bash
cp scripts/completions/phantom.fish ~/.config/fish/completions/phantom.fish
```

Nushell users get tab completion for subcommands and flags from
`scripts/completions/phantom.nu`. Source it in your Nushell config (`config.nu`):

```nu
source scripts/completions/phantom.nu
```

Elvish users get tab completion for subcommands and flags from
`scripts/completions/phantom.elv`. Source it in your Elvish `rc.elv`:

```elvish
source scripts/completions/phantom.elv
```

Xonsh users get tab completion for subcommands, flags and flag values from
`scripts/completions/phantom.xsh`. Source it in your `~/.xonshrc`:

```xonsh
source scripts/completions/phantom.xsh
```

tcsh users get tab completion for subcommands, flags and flag values from
`scripts/completions/phantom.tcsh`. Source it in your `~/.tcshrc`:

```tcsh
source scripts/completions/phantom.tcsh
```

After that, `phantom <TAB>` suggests the subcommands (`check`,
`inspect`, `run`, `generate`, `diff`, `verify`), and
`phantom check --<TAB>` or `phantom run --<TAB>` suggest that
subcommand's flags.

## Pre-commit Integration

Phantom ships a `.pre-commit-hooks.yaml`, so it can run automatically before
each commit via [pre-commit](https://pre-commit.com/). Add Phantom to your
project's `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/alok-108/phantom
    rev: v0.1.1        # pin to a released tag
    hooks:
      - id: phantom-check    # validate the Phantom instruction layer
      # - id: phantom-strict # also audit invisible/bidirectional characters
```

Then install the git hook once per clone:

```bash
pre-commit install
```

`phantom-check` runs `phantom check` on every staged Python file that is passed
to it. `phantom-strict` adds `--strict`, which also reports invisible and
bidirectional code points outside zero-width blocks. Both hooks read files only
and never execute the host program.

## Editor Support

### Nano

`scripts/syntax/phantom.nanorc` adds syntax highlighting for the Phantom
instruction layer on top of the standard Python rules. It highlights the
`#: phantom:<version>` prefix, the Phantom instruction keywords, and the
whitespace, zero-width and hybrid encoding markers (`#:ws:begin`, `#:ws:end`, `#:zw:begin`, `#:zw:end`, `#:phantom:hybrid`).

Enable it by copying the file into nano's syntax directory and including it
from your `~/.nanorc` (create the directory if it does not exist):

```bash
mkdir -p ~/.nanorc.d
cp scripts/syntax/phantom.nanorc ~/.nanorc.d/phantom.nanorc
printf 'include "~/.nanorc.d/phantom.nanorc"\n' >> ~/.nanorc
```

Nano then highlights `*.py` files with the `phantom` syntax. To use the
rules for one session only, start nano with
`nano --rcfile=~/.nanorc.d/phantom.nanorc`.

### Emacs

`scripts/syntax/phantom-mode.el` is a major mode derived from `python-mode`.
It highlights the `#: phantom:<version>` prefix, the Phantom instruction
keywords, and the whitespace, zero-width and hybrid encoding markers
(`#:ws:begin`, `#:ws:end`, `#:zw:begin`, `#:zw:end`, `#:phantom:hybrid`).

Copy the file to a directory on `load-path` and add to your init file:

```elisp
(add-to-list 'auto-mode-alist '("\\.py\\'" . phantom-mode))
(autoload 'phantom-mode "phantom-mode" nil t)
```

### Vim / Neovim

The `scripts/syntax/phantom.vim` syntax file extends standard Python highlighting with Phantom instruction keywords and encoding markers.

For Vim, copy the syntax file into Vim's syntax directory:

```bash
mkdir -p ~/.vim/syntax
cp scripts/syntax/phantom.vim ~/.vim/syntax/phantom.vim
```

For Neovim, use its configuration directory:

```bash
mkdir -p ~/.config/nvim/syntax
cp scripts/syntax/phantom.vim ~/.config/nvim/syntax/phantom.vim
```

Add the following filetype detection to your `~/.vimrc` or `~/.config/nvim/init.vim`:

```vim
au BufRead,BufNewFile *.py setfiletype phantom
```

Restart Vim or Neovim to load the configuration.
### VS Code

The experimental VS Code extension in `editors/vscode` also highlights and
decodes Phantom instructions; see its README for details.

### Sublime Text

Copy the syntax definition file into your local Sublime Text user packages directory:

```bash
cp scripts/syntax/Phantom.sublime-syntax ~/.config/sublime-text/Packages/User/
```

### Kate / KWrite

Copy [phantom.xml](../scripts/syntax/phantom.xml) into the
[custom syntax directory](https://docs.kde.org/stable_kf6/en/kate/katepart/highlight.html)
for your Kate or KWrite installation. On a typical Linux installation, this is
`$XDG_DATA_HOME/org.kde.syntax-highlighting/syntax/` or
`~/.local/share/org.kde.syntax-highlighting/syntax/` when `XDG_DATA_HOME` is unset.
On Windows, use `%LOCALAPPDATA%\org.kde.syntax-highlighting\syntax`.

Restart the editor and select **Tools → Highlighting → Sources → Phantom** for
a Phantom file. Other Python files continue to use the usual Python highlighting.

### Micro

Copy the syntax definition file into Micro's syntax directory:

```bash
mkdir -p ~/.config/micro/syntax
cp scripts/syntax/phantom.yaml ~/.config/micro/syntax/
```

### Kakoune

`scripts/syntax/phantom.kak` draws the Phantom instruction layer on top of
Kakoune's own `python` highlighting. It highlights the `#: phantom:<version>`
prefix, the Phantom instruction keywords, string, integer and identifier
arguments, and the whitespace, zero-width and hybrid encoding markers
(`#:ws:begin`, `#:ws:end`, `#:zw:begin`, `#:zw:end`, `#:phantom:hybrid`).

Copy the file into your Kakoune configuration directory and source it from
your `kakrc`:

```bash
mkdir -p ~/.config/kak
cp scripts/syntax/phantom.kak ~/.config/kak/phantom.kak
printf 'source "%%val{config}/phantom.kak"\n' >> ~/.config/kak/kakrc
```

Kakoune reads the `kakrc` after its own filetype scripts, and that order matters:
if `python.kak` loads after this file, its colours cover the Phantom ones. Every
`*.py` file gets the extra highlighting, and lines outside the instruction layer
look the same as before.

### TextMate

The standard TextMate grammar definition is available in `scripts/syntax/phantom.tmLanguage.json`. It can be used in TextMate, VS Code, and other editors or language tooling supporting `.tmLanguage.json` grammars.

### Pygments

`scripts/syntax/pygments_phantom.py` is a standalone Pygments lexer for Phantom
dual-layer Python. It extends Pygments' Python lexer and highlights the
`#: phantom:<version>` prefix, the Phantom instruction keywords, and the
whitespace, zero-width and hybrid encoding markers (`#:ws:begin`, `#:ws:end`,
`#:zw:begin`, `#:zw:end`, `#:phantom:hybrid`).

Pygments is optional. Install it with `pip install pygments`, add
`scripts/syntax` to `sys.path`, and use `PhantomLexer` with any Pygments
formatter:

```python
from pygments import highlight
from pygments.formatters import HtmlFormatter

from pygments_phantom import PhantomLexer

html = highlight(source, PhantomLexer(), HtmlFormatter())
```

---

## Next Steps

Now that Phantom is installed, continue to the [Quick Start Guide](QUICKSTART.md) to write and execute your first dual-layer program!
