"""Production auth hooks for deterministic isolated Agent Server tests."""

from importlib import import_module

from src.interfaces.langgraph import auth as authorization
from src.interfaces.langgraph.run_requests import RunRequestMiddleware
from starlette.applications import Starlette

# Eagerly load the same production dependencies as the real graph entrypoint.
import_module("src.agent.graphs.main")
async def available_binding(binding):
    pass  # External Business API availability only; real thread metadata retained.


authorization._revalidate_binding = available_binding


auth = authorization.auth
from tests.fixtures.empty_plugin_runtime import lifespan

app = Starlette(lifespan=lifespan)
app.add_middleware(RunRequestMiddleware)
