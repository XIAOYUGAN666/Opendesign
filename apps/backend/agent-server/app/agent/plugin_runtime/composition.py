from __future__ import annotations

import asyncio

from app.agent.plugin_runtime.registry import PluginRegistry


class PluginRuntimeComposition:
    def __init__(self):
        self.registry = PluginRegistry()
        self.writer_lock = asyncio.Lock()
        # Import at call time: run_scope consumes this composition's existing owner.
        def capture(*args, **kwargs):
            from app.agent.plugin_runtime.run_scope import capture_registry_inputs
            return capture_registry_inputs(self, *args, **kwargs)
        self.capture_scope_inputs = capture
        self.logical_scopes = {}


_composition: PluginRuntimeComposition | None = None


def get_plugin_runtime_composition() -> PluginRuntimeComposition:
    global _composition
    if _composition is None:
        _composition = PluginRuntimeComposition()
    return _composition
