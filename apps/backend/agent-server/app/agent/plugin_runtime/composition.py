from __future__ import annotations

import asyncio

from app.agent.plugin_runtime.registry import PluginRegistry


class PluginRuntimeComposition:
    def __init__(self):
        self.registry = PluginRegistry()
        self.writer_lock = asyncio.Lock()


_composition: PluginRuntimeComposition | None = None


def get_plugin_runtime_composition() -> PluginRuntimeComposition:
    global _composition
    if _composition is None:
        _composition = PluginRuntimeComposition()
    return _composition
