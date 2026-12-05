# Kakoune highlighting for Phantom dual-layer Python.
#
# Phantom keeps ordinary Python as the host language and puts a typed
# instruction layer in comments. This file keeps Kakoune's python
# highlighting and draws that layer on top of it, for example:
#
#     #: phantom:0.1.0 meta.author("Payments team")
#     #:ws:begin ... #:ws:end    (whitespace encoding)
#     #:zw:begin ... #:zw:end    (zero-width encoding)
#     #:phantom:hybrid           (hybrid-mode header)
#
# Install: source this file from your kakrc. Kakoune reads the kakrc after
# its own filetype scripts, so these colours land on top of the python ones;
# if python.kak loads after this file instead, its colours cover them.
# See docs/INSTALLATION.md ("Kakoune") for details.

hook -group phantom-highlight global WinSetOption filetype=python %{
    require-module phantom
    add-highlighter window/phantom ref phantom
    hook -once -always window WinSetOption filetype=.* %{ remove-highlighter window/phantom }
}

provide-module phantom %{

add-highlighter shared/phantom group

# Encoding block markers and the hybrid-mode header, each alone on its line.
add-highlighter shared/phantom/markers regex '^\h*(#:ws:begin|#:ws:end|#:zw:begin|#:zw:end|#:phantom:hybrid)\h*$' 1:meta

# Instruction lines: #: phantom:<version> <instruction>(<arguments>)
add-highlighter shared/phantom/instructions regions
add-highlighter shared/phantom/instructions/line region '^\h*#:\h*phantom:\d+\.\d+\.\d+\h' '$' group
add-highlighter shared/phantom/instructions/line/ regex '#:\h*(phantom:\d+\.\d+\.\d+)\h+(?:(event\.declare|event\.on|diagnostic\.note|diagnostic\.warn|counter\.create|counter\.increment|counter\.decrement|counter\.reset|meta\.author|meta\.version|meta\.license|meta\.tags|meta\.description)(?=\())?' 1:meta 2:keyword
add-highlighter shared/phantom/instructions/line/ regex '[(,]\h*(-?\d+)\h*(?=[,)])' 1:value
add-highlighter shared/phantom/instructions/line/ regex '[(,]\h*([A-Za-z_][A-Za-z0-9_.]*)\h*(?=[,)])' 1:variable
add-highlighter shared/phantom/instructions/line/ regex '"(?:[^"\\]|\\.)*"' 0:string

}
