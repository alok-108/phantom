# PowerShell completion for phantom.
#
# Install by dot-sourcing this file from $PROFILE, e.g.:
#   . scripts/completions/phantom.ps1
# A new shell then completes subcommands and flags, e.g.:
#   phantom <TAB>         -> check, inspect, run, generate, diff, verify
#   phantom check --<TAB> -> --strict, --format, --json, --deny, --allow-only
#   phantom run --<TAB>   -> --timeout, --deny, --allow-only, ...
Register-ArgumentCompleter -CommandName 'phantom' -ScriptBlock {
    param($wordToComplete, $commandAst, $cursorPosition)
    $tokens = $commandAst.ToString() -split '\s+'
    $subcommand = $null
    foreach ($token in $tokens) {
        if ($token -in @('check', 'inspect', 'run', 'generate', 'diff', 'verify', 'catalog', 'strip', 'convert', 'init')) {
            $subcommand = $token
            break
        }
    }
    $globalFlags = @('-h', '--help', '--version', '-V', '--no-color')
    if (-not $subcommand) {
        $candidates = @('check', 'inspect', 'run', 'generate', 'diff', 'verify', 'catalog', 'strip', 'convert', 'init') + $globalFlags
        return $candidates | Where-Object { $_ -like "$wordToComplete*" } | ForEach-Object {
            [System.Management.Automation.CompletionResult]::new($_, $_, 'ParameterValue', $_)
        }
    }
    # check
    if ($subcommand -eq 'check') {
        $flags = @('-h', '--help', '-q', '--quiet', '--strict', '--format', '--json', '--exclude', '--polyglot', '--homoglyphs', '--deny', '--allow-only')
        $values = @('text', 'sarif')
        if ($wordToComplete -like '--format*') { $values = @('text', 'sarif') }
        $candidates = $flags + $values
    }
    # inspect
    elseif ($subcommand -eq 'inspect') {
        $flags = @('-h', '--help', '--json', '--strict', '--deny', '--allow-only')
        $candidates = $flags
    }
    # run
    elseif ($subcommand -eq 'run') {
        $flags = @('-h', '--help', '-q', '--quiet', '--timeout', '--max-output', '--deny', '--allow-only', '--handlers-from', '--allow-handler', '--live', '--sandbox')
        $candidates = $flags
    }
    # generate
    elseif ($subcommand -eq 'generate') {
        $flags = @('-h', '--help', '--stdin', '--intent', '--placement', '--encoding', '--output', '-o', '--dry-run', '--provider', '--model', '--base-url', '--plan-file', '--allow-remote')
        $values = @('comment', 'whitespace', 'unicode', 'gemini', 'openai', 'ollama')
        $candidates = $flags + $values
    }
    # diff
    elseif ($subcommand -eq 'diff') {
        $flags = @('-h', '--help', '--host-only', '--exit-code', '--no-color')
        $candidates = $flags
    }
    # verify
    elseif ($subcommand -eq 'verify') {
        $flags = @('-h', '--help', '--timeout', '--max-output', '--args', '--stdin-file', '--sandbox')
        $candidates = $flags
    }
    # catalog
    elseif ($subcommand -eq 'catalog') {
        $flags = @('-h', '--help', '--format', '--json', '--all', '--polyglot', '--check-stale', '--author', '--tag', '--warnings-only', '--require-meta', '--exclude', '--output', '-o')
        $values = @('text', 'markdown', 'json', 'codeowners')
        $candidates = $flags + $values
    }
    # strip
    elseif ($subcommand -eq 'strip') {
        $flags = @('-h', '--help', '--invisible-only', '--output', '-o', '--in-place', '--check')
        $candidates = $flags
    }
    # convert
    elseif ($subcommand -eq 'convert') {
        $flags = @('-h', '--help', '--to', '--output', '-o', '--in-place')
        $values = @('comment', 'whitespace', 'unicode')
        $candidates = $flags + $values
    }
    # init
    elseif ($subcommand -eq 'init') {
        $flags = @('-h', '--help', '--dir', '--ci', '--pre-commit', '--force')
        $candidates = $flags
    }
    else {
        $candidates = @()
    }
    return $candidates | Where-Object { $_ -like "$wordToComplete*" } | ForEach-Object {
        [System.Management.Automation.CompletionResult]::new($_, $_, 'ParameterValue', $_)
    }
}
