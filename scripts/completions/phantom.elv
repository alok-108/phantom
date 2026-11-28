# Elvish completion for the Phantom command-line interface.
#
# Install by sourcing this file from your Elvish rc.elv:
#   use ./scripts/completions/phantom
# Or source it directly:
#   source scripts/completions/phantom.elv
#
# The current CLI exposes check, inspect, run, generate, diff and verify.
# Version is a global option (--version / -V), not a subcommand. There is
# currently no decode subcommand.

set edit:completion:arg-completer[phantom] = {|@args|
    var n = (count $args)
    if (== $n 2) {
        put check inspect run generate diff verify catalog strip convert init
        put --help --version -V --no-color
    } elif (>= $n 3) {
        var subcommand = $args[2]
        var current = $args[-1]
        var previous = ''
        if (>= $n 4) {
            set previous = $args[-2]
        }

        if (== $previous --format) {
            put text sarif markdown json codeowners
        } elif (or (== $previous --encoding) (== $previous --to)) {
            put comment whitespace unicode
        } elif (== $previous --placement) {
            put beginning end line:1 main-guard
        } elif (== $previous --provider) {
            put gemini openai ollama
        } elif (== $previous --deny) {
            put cap.stdio cap.events cap.diagnostics cap.counters cap.metadata
        } elif (== $previous --allow-only) {
            put cap.stdio cap.events cap.diagnostics cap.counters cap.metadata
        } else {
            if (== $subcommand check) {
                put -h --help -q --quiet --strict --format --json --exclude --polyglot --homoglyphs --deny --allow-only
            } elif (== $subcommand inspect) {
                put -h --help --json --strict --deny --allow-only
            } elif (== $subcommand run) {
                put -h --help -q --quiet --timeout --max-output --deny --allow-only --handlers-from --allow-handler --live --sandbox
            } elif (== $subcommand generate) {
                put -h --help --stdin --intent --placement --encoding --output -o --dry-run --provider --model --base-url --plan-file --allow-remote
            } elif (== $subcommand diff) {
                put -h --help --host-only --phantom-only --exit-code --no-color
            } elif (== $subcommand verify) {
                put -h --help --timeout --max-output --args --stdin-file --sandbox
            } elif (== $subcommand catalog) {
                put -h --help --format --json --all --polyglot --check-stale --author --tag --warnings-only --require-meta --exclude --output -o
            } elif (== $subcommand strip) {
                put -h --help --invisible-only --output -o --in-place --check
            } elif (== $subcommand convert) {
                put -h --help --to --output -o --in-place
            } elif (== $subcommand init) {
                put -h --help --dir --ci --pre-commit --force
            }

            edit:complete-filename $current
        }
    }
}
