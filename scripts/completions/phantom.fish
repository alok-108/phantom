# fish shell completions for phantom.
#
# Install by copying or symlinking this file to:
#   ~/.config/fish/completions/phantom.fish
# A new fish shell then completes subcommands and flags, e.g.:
#   phantom <TAB>         -> check, inspect, run, generate, diff, verify
#   phantom check --<TAB> -> --strict, --format, --json, --deny, --allow-only, ...
#   phantom run --<TAB>   -> --timeout, --deny, --allow-only, ...

# Subcommands
complete -c phantom -n "__fish_use_subcommand" -a check -d "Validate instruction layers without running"
complete -c phantom -n "__fish_use_subcommand" -a inspect -d "Display recognized instructions"
complete -c phantom -n "__fish_use_subcommand" -a run -d "Validate and run host program"
complete -c phantom -n "__fish_use_subcommand" -a generate -d "Propose Phantom instructions"
complete -c phantom -n "__fish_use_subcommand" -a diff -d "Show diff between files"
complete -c phantom -n "__fish_use_subcommand" -a verify -d "Compare behavior equivalence"
complete -c phantom -n "__fish_use_subcommand" -a catalog -d "Build a project-wide metadata and diagnostic catalog"
complete -c phantom -n "__fish_use_subcommand" -a strip -d "Strip Phantom layers or invisible characters"
complete -c phantom -n "__fish_use_subcommand" -a convert -d "Convert Phantom instructions between encodings"
complete -c phantom -n "__fish_use_subcommand" -a init -d "Scaffold CI workflow and pre-commit config"

# Common options. -h/--help is offered by every subcommand; the global
# --version and --no-color only apply before a subcommand is given.
complete -c phantom -s h -l help -d "Show help"
complete -c phantom -n "__fish_use_subcommand" -s V -l version -d "Show version"
complete -c phantom -n "__fish_use_subcommand" -l no-color -d "Omit ANSI color escapes from output"

# check
complete -c phantom -n "__fish_seen_subcommand_from check" -l strict -d "Also report invisible/bidirectional code points outside zero-width blocks"
complete -c phantom -n "__fish_seen_subcommand_from check" -l format -d "Output format" -r -a "text sarif"
complete -c phantom -n "__fish_seen_subcommand_from check" -l json -d "Output validation findings as JSON"
complete -c phantom -n "__fish_seen_subcommand_from check" -l exclude -d "Skip files matching glob PATTERN" -r
complete -c phantom -n "__fish_seen_subcommand_from check" -l polyglot -d "Scan supported non-Python languages too"
complete -c phantom -n "__fish_seen_subcommand_from check" -l homoglyphs -d "Detect mixed-script homoglyph spoofing"
complete -c phantom -n "__fish_seen_subcommand_from check" -l deny -d "Deny a capability" -r
complete -c phantom -n "__fish_seen_subcommand_from check" -l allow-only -d "Grant only these capabilities" -r

# inspect
complete -c phantom -n "__fish_seen_subcommand_from inspect" -l json -d "Output instructions in JSON format"
complete -c phantom -n "__fish_seen_subcommand_from inspect" -l strict -d "List suspicious invisible code points"
complete -c phantom -n "__fish_seen_subcommand_from inspect" -l deny -d "Deny a capability" -r
complete -c phantom -n "__fish_seen_subcommand_from inspect" -l allow-only -d "Grant only these capabilities" -r

# run
complete -c phantom -n "__fish_seen_subcommand_from run" -l timeout -d "Host program timeout in seconds" -r
complete -c phantom -n "__fish_seen_subcommand_from run" -l max-output -d "Per-stream host output cap in bytes" -r
complete -c phantom -n "__fish_seen_subcommand_from run" -l deny -d "Deny a capability" -r
complete -c phantom -n "__fish_seen_subcommand_from run" -l allow-only -d "Grant only these capabilities" -r
complete -c phantom -n "__fish_seen_subcommand_from run" -l handlers-from -d "Only import event handlers from DIR" -r
complete -c phantom -n "__fish_seen_subcommand_from run" -l allow-handler -d "Also allow handlers matching PATTERN" -r
complete -c phantom -n "__fish_seen_subcommand_from run" -l live -d "Run in-process with live function tracing"
complete -c phantom -n "__fish_seen_subcommand_from run" -l sandbox -d "Run host subprocess in hardened isolated mode"

# generate
complete -c phantom -n "__fish_seen_subcommand_from generate" -l stdin -d "Read the program from stdin"
complete -c phantom -n "__fish_seen_subcommand_from generate" -l intent -d "What the Phantom layer should do" -r
complete -c phantom -n "__fish_seen_subcommand_from generate" -l placement -d "Where to place new instructions" -r
complete -c phantom -n "__fish_seen_subcommand_from generate" -l encoding -d "Instruction encoding" -r -a "comment whitespace unicode"
complete -c phantom -n "__fish_seen_subcommand_from generate" -s o -l output -d "Write the candidate here (never the input file)" -r
complete -c phantom -n "__fish_seen_subcommand_from generate" -l dry-run -d "Show the diff; write nothing"
complete -c phantom -n "__fish_seen_subcommand_from generate" -l provider -d "LLM provider" -r -a "gemini openai ollama"
complete -c phantom -n "__fish_seen_subcommand_from generate" -l model -d "Model name override" -r
complete -c phantom -n "__fish_seen_subcommand_from generate" -l base-url -d "API base URL override" -r
complete -c phantom -n "__fish_seen_subcommand_from generate" -l plan-file -d "Use this local JSON plan instead of calling a provider" -r
complete -c phantom -n "__fish_seen_subcommand_from generate" -l allow-remote -d "Consent to sending the source to the remote provider"

# diff
complete -c phantom -n "__fish_seen_subcommand_from diff" -l host-only -d "Compare only the Python host layer"
complete -c phantom -n "__fish_seen_subcommand_from diff" -l exit-code -d "Exit with 1 if different, 2 on usage or file errors"
complete -c phantom -n "__fish_seen_subcommand_from diff" -l no-color -d "Omit ANSI color escapes from the diff"

# verify
complete -c phantom -n "__fish_seen_subcommand_from verify" -l timeout -d "Per-program timeout in seconds" -r
complete -c phantom -n "__fish_seen_subcommand_from verify" -l max-output -d "Per-stream host output cap in bytes" -r
complete -c phantom -n "__fish_seen_subcommand_from verify" -l args -d "Repeatable arg group passed to both programs" -r
complete -c phantom -n "__fish_seen_subcommand_from verify" -l stdin-file -d "Stdin file supplied to both runs" -r
complete -c phantom -n "__fish_seen_subcommand_from verify" -l sandbox -d "Run both host subprocesses in hardened isolated mode"

# catalog
complete -c phantom -n "__fish_seen_subcommand_from catalog" -l format -d "Output format" -r -a "text markdown json codeowners"
complete -c phantom -n "__fish_seen_subcommand_from catalog" -l json -d "Output catalog as JSON"
complete -c phantom -n "__fish_seen_subcommand_from catalog" -l all -d "Include unannotated source files"
complete -c phantom -n "__fish_seen_subcommand_from catalog" -l polyglot -d "Scan supported non-Python languages too"
complete -c phantom -n "__fish_seen_subcommand_from catalog" -l check-stale -d "Flag unused counters, unhandled events, and parse errors"
complete -c phantom -n "__fish_seen_subcommand_from catalog" -l author -d "Filter by meta.author" -r
complete -c phantom -n "__fish_seen_subcommand_from catalog" -l tag -d "Filter by meta.tags" -r
complete -c phantom -n "__fish_seen_subcommand_from catalog" -l warnings-only -d "Only show files with diagnostic.warn"
complete -c phantom -n "__fish_seen_subcommand_from catalog" -l require-meta -d "Require meta.KEY" -r -a "author description license tags version"
complete -c phantom -n "__fish_seen_subcommand_from catalog" -l exclude -d "Skip files matching glob PATTERN" -r
complete -c phantom -n "__fish_seen_subcommand_from catalog" -s o -l output -d "Write catalog to FILE" -r

# strip
complete -c phantom -n "__fish_seen_subcommand_from strip" -l invisible-only -d "Strip only invisible/bidirectional characters"
complete -c phantom -n "__fish_seen_subcommand_from strip" -s o -l output -d "Write stripped output to FILE" -r
complete -c phantom -n "__fish_seen_subcommand_from strip" -l in-place -d "Modify FILE in place"
complete -c phantom -n "__fish_seen_subcommand_from strip" -l check -d "Exit 1 if stripping would change the file"

# convert
complete -c phantom -n "__fish_seen_subcommand_from convert" -l to -d "Target encoding" -r -a "comment whitespace unicode"
complete -c phantom -n "__fish_seen_subcommand_from convert" -s o -l output -d "Write converted output to FILE" -r
complete -c phantom -n "__fish_seen_subcommand_from convert" -l in-place -d "Modify FILE in place"

# init
complete -c phantom -n "__fish_seen_subcommand_from init" -l dir -d "Target repository directory" -r
complete -c phantom -n "__fish_seen_subcommand_from init" -l ci -d "Generate GitHub Actions workflow"
complete -c phantom -n "__fish_seen_subcommand_from init" -l pre-commit -d "Generate pre-commit config"
complete -c phantom -n "__fish_seen_subcommand_from init" -l force -d "Overwrite existing files"
