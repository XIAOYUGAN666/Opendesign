import os
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agent.plugin_runtime.composition import get_plugin_runtime_composition
from app.agent.plugin_runtime.service import PluginRuntime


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
