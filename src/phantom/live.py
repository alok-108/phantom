"""Live in-process function tracing and instrumentation for Phantom.

Uses Python's standard ``sys.setprofile`` and ``runpy.run_path`` (zero
``eval``/``exec``, zero host imports) so Phantom instructions attached to a
function or method execute live whenever that function is called:

- Tracks real call counts and cumulative execution time (ms) per symbol.
- Applies symbol-bound ``counter.increment`` / ``counter.decrement`` /
  ``counter.reset`` live on every call.
- Fires symbol-bound declared events live on every call.
- Can be invoked from the CLI via ``phantom run --live app.py`` or embedded
  into existing Python / pytest suites via ``with trace_session([path]):``.
"""

from __future__ import annotations

import contextlib
import os
import runpy
import sys
import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from types import FrameType
from typing import Any

from phantom.catalog import _bind_line_to_symbol, _index_ast_symbols
from phantom.ir import InstructionType, PhantomInstruction, PhantomProgram
from phantom.lines import split_physical_lines
from phantom.parser import parse
from phantom.runtime import PhantomRuntime


@dataclass
class FunctionTraceStats:
    """Live call statistics for one Phantom-annotated function or method."""

    symbol: str
    file: str
    calls: int = 0
    total_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "file": self.file,
            "calls": self.calls,
            "total_ms": round(self.total_ms, 3),
        }


@dataclass
class LiveRunResult:
    """Outcome of a live in-process Phantom run."""

    exit_code: int
    duration_ms: float
    stats: dict[str, FunctionTraceStats] = field(default_factory=dict)
    counters: dict[str, tuple[int, int]] = field(default_factory=dict)
    exception: str | None = None


class LiveTraceSession:
    """Active ``sys.setprofile`` tracer bound to Phantom-annotated files."""

    def __init__(self, runtime: PhantomRuntime | None = None) -> None:
        self.runtime = runtime if runtime is not None else PhantomRuntime()
        self.stats: dict[str, FunctionTraceStats] = {}
        # Map (normcase_abspath, func_name) -> (qualname, list[PhantomInstruction])
        self._bindings: dict[tuple[str, str], tuple[str, list[PhantomInstruction]]] = {}
        self._call_starts: dict[int, tuple[str, float]] = {}
        self._prev_profiler: Any = None

    def register_program(self, filepath: str, source: str, program: PhantomProgram) -> None:
        """Bind all function-scoped instructions in *program* for live tracing."""
        norm_file = os.path.normcase(os.path.abspath(filepath))
        lines = split_physical_lines(source)
        symbols = _index_ast_symbols(source)

        grouped: dict[str, list[PhantomInstruction]] = {}
        for inst in program.instructions:
            sym = _bind_line_to_symbol(inst.source.line, lines, symbols)
            if sym != "<module>":
                grouped.setdefault(sym, []).append(inst)

        for qualname, insts in grouped.items():
            short_name = qualname.rsplit(".", 1)[-1]
            self._bindings[(norm_file, short_name)] = (qualname, insts)
            self.stats[qualname] = FunctionTraceStats(
                symbol=qualname,
                file=filepath.replace("\\", "/"),
            )

    def _apply_live_instructions(
        self, qualname: str, insts: list[PhantomInstruction], call_count: int
    ) -> None:
        for inst in insts:
            with contextlib.suppress(Exception):
                if inst.type == InstructionType.COUNTER_INCREMENT:
                    name = inst.get_string_arg(0)
                    if name:
                        self.runtime.increment_counter(name)
                elif inst.type == InstructionType.COUNTER_DECREMENT:
                    name = inst.get_string_arg(0)
                    if name:
                        self.runtime.decrement_counter(name)
                elif inst.type == InstructionType.COUNTER_RESET:
                    name = inst.get_string_arg(0)
                    if name:
                        self.runtime.reset_counter(name)
                elif inst.type == InstructionType.EVENT_DECLARE:
                    name = inst.get_string_arg(0)
                    if name:
                        self.runtime.fire_event(name, function=qualname, call_count=call_count)

    def _profiler(self, frame: FrameType, event: str, arg: Any) -> None:
        if event == "call":
            code = frame.f_code
            norm_file = os.path.normcase(os.path.abspath(code.co_filename))
            binding = self._bindings.get((norm_file, code.co_name))
            if binding is not None:
                qualname, insts = binding
                stat = self.stats[qualname]
                stat.calls += 1
                self._call_starts[id(frame)] = (qualname, time.perf_counter())
                self._apply_live_instructions(qualname, insts, stat.calls)
        elif event == "return":
            started = self._call_starts.pop(id(frame), None)
            if started is not None:
                qualname, t0 = started
                self.stats[qualname].total_ms += (time.perf_counter() - t0) * 1000.0

    def start(self) -> None:
        self._prev_profiler = sys.getprofile()
        sys.setprofile(self._profiler)

    def stop(self) -> None:
        sys.setprofile(self._prev_profiler)
        self._prev_profiler = None


@contextlib.contextmanager
def trace_session(
    filepaths: Sequence[str],
    runtime: PhantomRuntime | None = None,
) -> Iterator[LiveTraceSession]:
    """Context manager enabling live Phantom tracing inside normal Python / pytest runs."""
    rt = runtime if runtime is not None else PhantomRuntime()
    session = LiveTraceSession(runtime=rt)
    for filepath in filepaths:
        if os.path.isfile(filepath):
            with open(filepath, encoding="utf-8-sig") as f:
                source = f.read()
            program = parse(source, filepath)
            initialize_for_live(rt, source, program)
            session.register_program(filepath, source, program)
    session.start()
    try:
        yield session
    finally:
        session.stop()


_LIVE_DEFERRED_TYPES = frozenset(
    {
        InstructionType.COUNTER_INCREMENT,
        InstructionType.COUNTER_DECREMENT,
        InstructionType.COUNTER_RESET,
    }
)


def initialize_for_live(
    runtime: PhantomRuntime, source: str, program: PhantomProgram
) -> list[RuntimeError]:
    """Initialize *runtime* for live mode, deferring function-bound counter mutations to call time."""
    lines = split_physical_lines(source)
    symbols = _index_ast_symbols(source)
    init_instructions = []
    for inst in program.instructions:
        sym = _bind_line_to_symbol(inst.source.line, lines, symbols)
        if sym != "<module>" and inst.type in _LIVE_DEFERRED_TYPES:
            continue
        init_instructions.append(inst)
    init_prog = PhantomProgram(
        instructions=init_instructions,
        source_file=program.source_file,
        spec_version=program.spec_version,
        errors=program.errors,
    )
    return runtime.initialize(init_prog)


def execute_host_live(
    host_file: str,
    source: str,
    program: PhantomProgram,
    runtime: PhantomRuntime,
    args: list[str] | None = None,
) -> LiveRunResult:
    """Execute *host_file* in-process with live Phantom function tracing.

    Module-level instructions (counters, events, metadata) are initialized once
    before running; function-bound counter operations and events fire live on
    every actual call to those functions.
    """
    abs_host = os.path.abspath(host_file)
    host_dir = os.path.dirname(abs_host)

    session = LiveTraceSession(runtime=runtime)
    session.register_program(abs_host, source, program)

    orig_argv = list(sys.argv)
    orig_sys_path = list(sys.path)
    inserted = False
    if host_dir not in sys.path:
        sys.path.append(host_dir)
        inserted = True

    sys.argv = [abs_host, *(args or [])]
    start = time.perf_counter()
    exit_code = 0
    exc_text: str | None = None

    try:
        runtime.fire_event("phantom.pre_execute", host_file=host_file, args=args or [])
        session.start()
        try:
            runpy.run_path(abs_host, run_name="__main__")
        except SystemExit as exc:
            if exc.code is None:
                exit_code = 0
            elif isinstance(exc.code, int):
                exit_code = exc.code
            else:
                print(str(exc.code), file=sys.stderr)
                exit_code = 1
        except Exception as exc:
            exit_code = 1
            exc_text = f"{type(exc).__name__}: {exc}"
            print(f"[LiveHost] Unhandled {exc_text}", file=sys.stderr)
        finally:
            session.stop()
        runtime.fire_event("phantom.post_execute", host_file=host_file, exit_code=exit_code)
    finally:
        sys.argv = orig_argv
        if inserted:
            try:
                sys.path.remove(host_dir)
            except ValueError:
                sys.path[:] = orig_sys_path

    duration_ms = (time.perf_counter() - start) * 1000.0
    return LiveRunResult(
        exit_code=exit_code,
        duration_ms=duration_ms,
        stats=session.stats,
        counters=runtime.get_all_counters(),
        exception=exc_text,
    )
