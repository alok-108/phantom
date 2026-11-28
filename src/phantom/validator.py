"""Phantom Validator.

Static checks on a parsed PhantomProgram: spec version, argument count and
types, and cross-instruction invariants (events, counters, metadata).
"""

from __future__ import annotations

import re

from phantom.capabilities import CapabilityGrant, get_required_capabilities
from phantom.grammar import INSTRUCTION_REGISTRY, SUPPORTED_VERSIONS
from phantom.ir import (
    InstructionType,
    PhantomInstruction,
    PhantomProgram,
    Severity,
    ValidationError,
)
from phantom.lines import split_physical_lines

BUILTIN_EVENTS = frozenset({"phantom.pre_execute", "phantom.post_execute", "phantom.shutdown"})
_HANDLER_PATH = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+$")


def validate(program: PhantomProgram) -> list[ValidationError]:
    """Validate a program and return all findings (errors and warnings)."""
    findings: list[ValidationError] = []

    def add(
        message: str,
        inst: PhantomInstruction,
        severity: Severity = Severity.ERROR,
    ) -> None:
        findings.append(ValidationError(message, inst, inst.source, severity))

    events: set[str] = set(BUILTIN_EVENTS)
    counters: dict[str, int] = {}
    increments: dict[str, int] = {}
    metas: dict[InstructionType, PhantomInstruction] = {}

    for inst in program.instructions:
        if inst.spec_version not in SUPPORTED_VERSIONS:
            add(f"Unsupported spec version '{inst.spec_version}'", inst)

        spec = INSTRUCTION_REGISTRY.get(inst.identifier)
        if spec is None:
            add(f"Instruction '{inst.identifier}' is not in specification", inst)
            continue

        if len(inst.arguments) < spec.required_count or len(inst.arguments) > spec.total_count:
            add(
                f"Instruction '{inst.identifier}' takes {spec.total_count} argument(s), "
                f"got {len(inst.arguments)}",
                inst,
            )
            continue

        type_ok = True
        for idx, (arg, arg_spec) in enumerate(zip(inst.arguments, spec.arguments, strict=True)):
            if arg.type != arg_spec.type:
                add(
                    f"Argument {idx + 1} ('{arg_spec.name}') of '{inst.identifier}' must be "
                    f"{arg_spec.type.value}, got {arg.type.value}",
                    inst,
                )
                type_ok = False
        if not type_ok:
            continue

        if inst.type == InstructionType.EVENT_DECLARE:
            name = inst.get_string_arg(0) or ""
            if not name.strip():
                add("Event name must not be empty", inst)
            elif name in events:
                add(f"Event '{name}' is already declared", inst, Severity.WARNING)
            events.add(name)

        elif inst.type == InstructionType.EVENT_ON:
            name = inst.get_string_arg(0) or ""
            handler = inst.get_string_arg(1) or ""
            if name not in events:
                add(f"Handler registered for undeclared event '{name}'", inst)
            if not _HANDLER_PATH.match(handler):
                add(f"Handler '{handler}' is not a dotted module path", inst)

        elif inst.type == InstructionType.COUNTER_CREATE:
            name = inst.get_string_arg(0) or ""
            limit = inst.get_int_arg(1)
            if not name.strip():
                add("Counter name must not be empty", inst)
            elif name in counters:
                add(f"Counter '{name}' is already created", inst)
            if limit is not None and limit <= 0:
                add(f"Counter limit must be > 0, got {limit}", inst)
            if name.strip() and name not in counters:
                counters[name] = limit if (limit is not None and limit > 0) else 0

        elif inst.type == InstructionType.COUNTER_INCREMENT:
            name = inst.get_string_arg(0) or ""
            if name not in counters:
                add(f"Counter '{name}' incremented before it is created", inst)
            else:
                increments[name] = increments.get(name, 0) + 1
                if increments[name] > counters[name]:
                    add(
                        f"Counter '{name}' exceeds its limit of {counters[name]}",
                        inst,
                        Severity.WARNING,
                    )

        elif inst.type == InstructionType.COUNTER_DECREMENT:
            name = inst.get_string_arg(0) or ""
            if name not in counters:
                add(f"Counter '{name}' decremented before it is created", inst)
            else:
                increments[name] = max(0, increments.get(name, 0) - 1)

        elif inst.type == InstructionType.COUNTER_RESET:
            name = inst.get_string_arg(0) or ""
            if name not in counters:
                add(f"Counter '{name}' reset before it is created", inst)
            else:
                # The counter is back at 0, so later increments are
                # counted against the limit from the reset, not from creation.
                increments[name] = 0

        elif inst.type in (
            InstructionType.META_AUTHOR,
            InstructionType.META_VERSION,
            InstructionType.META_LICENSE,
            InstructionType.META_TAGS,
            InstructionType.META_DESCRIPTION,
        ):
            prior: PhantomInstruction | None = metas.get(inst.type)
            if prior is not None:
                add(
                    f"Duplicate '{inst.identifier}' (first at line {prior.source.line})",
                    inst,
                    Severity.WARNING,
                )
            else:
                metas[inst.type] = inst

    return findings


# Bidirectional controls enable "Trojan Source" style display tricks.
_BIDI_CONTROLS = frozenset(
    chr(codepoint)
    for codepoint in (
        0x200E, 0x200F,  # LRM, RLM
        0x202A, 0x202B, 0x202C, 0x202D, 0x202E,  # LRE, RLE, PDF, LRO, RLO
        0x2066, 0x2067, 0x2068, 0x2069,  # LRI, RLI, FSI, PDI
    )
)


def audit_source(source: str, filename: str = "<string>") -> list[ValidationError]:
    """Strict-mode scan for invisible characters that are not legitimate payload.

    Reports (as errors): bidirectional controls and rejected invisible code
    points anywhere, and zero-width payload characters outside a `#:zw:` block.
    Reads text only; never executes or rewrites it.
    """
    from phantom.grammar import (
        WS_BEGIN_MARKER,
        WS_END_MARKER,
        ZW_BEGIN_MARKER,
        ZW_END_MARKER,
        ZW_PERMITTED_CODEPOINTS,
        ZW_REJECTED_CODEPOINTS,
    )
    from phantom.ir import EncodingMode, SourceLocation

    findings: list[ValidationError] = []
    in_zw = False
    zw_begin_lineno: int | None = None
    in_ws = False
    ws_begin_lineno: int | None = None
    audited_separators = "\x85\u2028\u2029"
    for lineno, line in enumerate(split_physical_lines(source), start=1):
        stripped = line.strip()
        if stripped == WS_BEGIN_MARKER:
            if in_ws:
                findings.append(
                    ValidationError(
                        f"Nested or duplicate whitespace block begin marker '{WS_BEGIN_MARKER}'",
                        source=SourceLocation(filename, lineno, 0, EncodingMode.WHITESPACE),
                    )
                )
            in_ws = True
            ws_begin_lineno = lineno
            continue
        if stripped == WS_END_MARKER:
            if not in_ws:
                findings.append(
                    ValidationError(
                        f"Unexpected whitespace block closing marker '{WS_END_MARKER}' without preceding begin marker",
                        source=SourceLocation(filename, lineno, 0, EncodingMode.WHITESPACE),
                    )
                )
            in_ws = False
            ws_begin_lineno = None
            continue
        if stripped == ZW_BEGIN_MARKER:
            if in_zw:
                findings.append(
                    ValidationError(
                        f"Nested or duplicate zero-width block begin marker '{ZW_BEGIN_MARKER}'",
                        source=SourceLocation(filename, lineno, 0, EncodingMode.UNICODE),
                    )
                )
            in_zw = True
            zw_begin_lineno = lineno
            continue
        if stripped == ZW_END_MARKER:
            if not in_zw:
                findings.append(
                    ValidationError(
                        f"Unexpected zero-width block closing marker '{ZW_END_MARKER}' without preceding begin marker",
                        source=SourceLocation(filename, lineno, 0, EncodingMode.UNICODE),
                    )
                )
            in_zw = False
            zw_begin_lineno = None
            continue
        for col, ch in enumerate(line):
            if ch in audited_separators:
                findings.append(
                    ValidationError(
                        f"Unexpected Unicode line separator U+{ord(ch):04X}",
                        source=SourceLocation(filename, lineno, col, EncodingMode.UNICODE),
                    )
                )
                continue
            if ch in ZW_PERMITTED_CODEPOINTS and in_zw:
                continue
            if ch in ZW_PERMITTED_CODEPOINTS or ch in ZW_REJECTED_CODEPOINTS or ch in _BIDI_CONTROLS:
                where = "inside a zero-width block" if in_zw else "outside a zero-width block"
                findings.append(
                    ValidationError(
                        f"Unexpected invisible code point U+{ord(ch):04X} {where}",
                        source=SourceLocation(filename, lineno, col, EncodingMode.UNICODE),
                    )
                )
    if in_zw:
        findings.append(
            ValidationError(
                f"Unterminated zero-width block missing closing marker '{ZW_END_MARKER}'",
                source=SourceLocation(filename, zw_begin_lineno or 1, 0, EncodingMode.UNICODE),
            )
        )
    if in_ws:
        findings.append(
            ValidationError(
                f"Unterminated whitespace block missing closing marker '{WS_END_MARKER}'",
                source=SourceLocation(filename, ws_begin_lineno or 1, 0, EncodingMode.WHITESPACE),
            )
        )
    return findings


# Common Cyrillic and Greek letters visually confusable with ASCII Latin letters
# (spelled as hex code points to keep source files pure ASCII).
_CONFUSABLE_CODEPOINTS: frozenset[int] = frozenset(
    {
        # Cyrillic uppercase/lowercase lookalikes (A, B, C, E, H, I, J, K, M, O, P, S, T, X, Y, ...)
        0x0405, 0x0406, 0x0408, 0x0410, 0x0412, 0x0415, 0x041A, 0x041C, 0x041D, 0x041E,
        0x0420, 0x0421, 0x0422, 0x0425, 0x0430, 0x0435, 0x043E, 0x0440, 0x0441, 0x0443,
        0x0445, 0x0455, 0x0456, 0x0458, 0x04BB, 0x04CF,
        # Greek uppercase/lowercase lookalikes (A, B, E, H, I, K, M, N, O, P, T, X, Y, Z, alpha, omicron, rho, ...)
        0x0391, 0x0392, 0x0395, 0x0396, 0x0397, 0x0399, 0x039A, 0x039C, 0x039D, 0x039F,
        0x03A1, 0x03A4, 0x03A5, 0x03A7, 0x03B1, 0x03BF, 0x03C1, 0x03C5, 0x03BD,
    }
)

_IDENT_WORD_RE = re.compile(r"[^\W\d_][\w]*", re.UNICODE)


def audit_homoglyphs(source: str, filename: str = "<string>") -> list[ValidationError]:
    """Detect mixed-script homoglyph / confusable characters inside identifiers.

    Flags identifiers that mix ASCII Latin letters with Cyrillic/Greek
    lookalikes (for example Cyrillic U+0430 inside ``p\\u0430yment``) or
    identifiers composed entirely of Cyrillic/Greek ASCII-lookalikes in code.
    Reads text only; never executes or rewrites it.
    """
    import unicodedata

    from phantom.ir import EncodingMode, SourceLocation

    findings: list[ValidationError] = []
    for lineno, line in enumerate(split_physical_lines(source), start=1):
        # Strip standard single-line comments before scanning code identifiers
        # so international comments in Russian/Greek are never false positives.
        code_part = line
        for marker in ("#", "//"):
            idx = code_part.find(marker)
            if idx != -1:
                # Only strip if not inside quotes (simple odd-quote check)
                prefix = code_part[:idx]
                if prefix.count('"') % 2 == 0 and prefix.count("'") % 2 == 0:
                    code_part = prefix
        for match in _IDENT_WORD_RE.finditer(code_part):
            word = match.group(0)
            has_ascii_letter = any("A" <= ch <= "Z" or "a" <= ch <= "z" for ch in word)
            confusables = [
                (match.start() + offset, ch)
                for offset, ch in enumerate(word)
                if ord(ch) in _CONFUSABLE_CODEPOINTS
            ]
            if not confusables:
                continue
            # Flag mixed-script (Latin + confusable) or pure-confusable ASCII-spoof identifiers.
            all_confusable = all(
                ord(ch) in _CONFUSABLE_CODEPOINTS or ch == "_" or ch.isdigit()
                for ch in word
            )
            if has_ascii_letter or all_confusable:
                col, ch = confusables[0]
                uname = unicodedata.name(ch, f"U+{ord(ch):04X}")
                kind = "mixed-script" if has_ascii_letter else "confusable-script"
                findings.append(
                    ValidationError(
                        f"Suspicious {kind} homoglyph U+{ord(ch):04X} ({uname}) "
                        f"in identifier '{word}'",
                        source=SourceLocation(filename, lineno, col, EncodingMode.COMMENT),
                    )
                )
    return findings


def check_policy(program: PhantomProgram, grant: CapabilityGrant) -> list[ValidationError]:
    """Report every instruction that needs a capability the policy does not grant.

    Statically decidable, so a denied capability stops a run before anything starts.
    """
    findings: list[ValidationError] = []
    for inst in program.instructions:
        missing = get_required_capabilities(inst.type) - grant.granted
        if missing:
            names = ", ".join(sorted(c.value for c in missing))
            findings.append(
                ValidationError(
                    f"Instruction '{inst.identifier}' requires {names}, "
                    "which the capability policy denies",
                    inst,
                    inst.source,
                )
            )
    return findings
