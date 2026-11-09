"""Production auth hooks for deterministic isolated Agent Server tests."""

from importlib import import_module

from app.permission_profile.types import ApplicationPermissionProfile
from app.security import auth as authorization
from app.security.run_requests import RunRequestMiddleware
from starlette.applications import Starlette

# Eagerly load the same production dependencies as the real graph entrypoint.
import_module("app.agent.agent")
async def available_binding(binding):
    pass  # External Business API availability only; real thread metadata retained.


authorization._revalidate_binding = available_binding


async def _fixture_permission_profile():
    # Trusted permission authority for the isolated, synthetic retrieval server.
    from app.agent.plugin_runtime.run_scope import get_plugin_runtime_composition
    from app.agent.plugin_runtime.types import HostSnapshotV2

    composition = get_plugin_runtime_composition()
    # This isolated server's explicit inventory owns no installed plugins.
    # Keep production acquisition/pinning and the same Host across messages.
    async with composition.writer_lock:
        registry = composition.registry
        await registry.replace(
            HostSnapshotV2.model_validate(
                {
                    "schemaVersion": 2,
                    "hostGeneration": registry.host_generation
                    or "00000000-0000-0000-0000-000000000021",
                    "revision": registry.revision + 1,
                    "leaseTtlSeconds": 30,
                    "connectors": [],
                    "installations": [],
                    "executionObservations": [],
                }
            )
        )
    return ApplicationPermissionProfile(
        profile="ask_user",
        revision=1,
        schemaVersion=1,
        updatedAt="2026-10-14T00:00:00Z",
    )


authorization._capture_permission_profile = _fixture_permission_profile
auth = authorization.auth
app = Starlette()
app.add_middleware(RunRequestMiddleware)
