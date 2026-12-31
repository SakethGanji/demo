"""Tracers record what the app does underneath. Add one by registering it here,
or pass "your.module:YourTracer" to --tracer. A tracer is built with a log
directory and implements the methods of `base.Tracer`."""
from __future__ import annotations

from ..plugins import load
from .base import Tracer

TRACERS = {"strace": "appmap.tracing.strace:StraceTracer", "etw": "appmap.tracing.etw:EtwTracer"}

__all__ = ["TRACERS", "Tracer", "create"]


def create(name: str, log_dir: str) -> Tracer | None:
    """None if tracing is off or cannot work on this machine."""
    if name == "none":
        return None
    tracer = load(name, TRACERS, "tracer")(log_dir)
    return tracer if tracer.available() else None
