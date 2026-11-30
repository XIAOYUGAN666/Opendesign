import os
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from src.agent.plugins.composition import get_plugin_runtime_composition
from src.agent.plugins.service import PluginRuntime


@asynccontextmanager
async def lifespan(_):
    composition = get_plugin_runtime_composition()
    with TemporaryDirectory(prefix="plugin-runtime-test-") as temporary:
        runtime = PluginRuntime(Path(os.environ.get("AGENT_SERVER_STATE_DIR") or temporary))
        composition.local_runtime = runtime
        runtime.start()
        try:
            yield
        finally:
            await runtime.close()
            composition.local_runtime = None
