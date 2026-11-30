"""Production auth hooks for deterministic isolated Agent Server tests."""

from importlib import import_module

from src.agent.permission_profile.types import ApplicationPermissionProfile
from src.interfaces.langgraph import auth as authorization
from src.interfaces.langgraph.run_requests import RunRequestMiddleware
from starlette.applications import Starlette

# Eagerly load the same production dependencies as the real graph entrypoint.
import_module("src.agent.graphs.main")
async def available_binding(binding):
    pass  # External Business API availability only; real thread metadata retained.


authorization._revalidate_binding = available_binding


async def _fixture_permission_profile():
    # Trusted permission authority for the isolated, synthetic retrieval server.
    return ApplicationPermissionProfile(
        profile="ask_user",
        revision=1,
        schemaVersion=1,
        updatedAt="2026-10-14T00:00:00Z",
    )


authorization._capture_permission_profile = _fixture_permission_profile
auth = authorization.auth
from tests.fixtures.empty_plugin_runtime import lifespan

app = Starlette(lifespan=lifespan)
app.add_middleware(RunRequestMiddleware)
