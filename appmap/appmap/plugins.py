"""Resolve a plugin from a short name or a "module:attribute" string."""
from __future__ import annotations

import importlib


def load(name: str, registry: dict[str, str], kind: str):
    target = registry.get(name, name)
    module, separator, attribute = target.partition(":")
    if not separator:
        raise ValueError(f"unknown {kind} {name!r}; known: {', '.join(sorted(registry))}, or module:Class")
    try:
        return getattr(importlib.import_module(module), attribute)
    except (ImportError, AttributeError) as error:
        raise ValueError(f"cannot load {kind} {name!r}: {error}") from error
