from __future__ import annotations

import asyncio

from app.agent.plugin_runtime.registry import PluginRegistry


class PluginRuntimeComposition:
    def __init__(self):
        self.registry = PluginRegistry()
        self.writer_lock = asyncio.Lock()
        # T20 supplies the atomic validated Host/resource acquisition adapter.
        # None means unavailable, never evidence that no plugin is installed.
        self.capture_scope_inputs = None
        self.logical_scopes = {}


_composition: PluginRuntimeComposition | None = None


def get_plugin_runtime_composition() -> PluginRuntimeComposition:
    global _composition
    if _composition is None:
        _composition = PluginRuntimeComposition()
    return _composition
