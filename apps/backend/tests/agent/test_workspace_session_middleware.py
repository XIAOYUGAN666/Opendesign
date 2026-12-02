from unittest.mock import AsyncMock
from uuid import uuid4

from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.workspace.middleware.middleware import WorkspaceSessionMiddleware


async def test_only_terminal_hook_releases_the_native_run():
    session = AsyncMock()
    effective = EffectiveRunContext(
        thread_id=uuid4(), logical_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=2, permission_profile="ask_user",
        permission_profile_revision=7, reviewer_route="human", web_access_enabled=False,
    )
    middleware = WorkspaceSessionMiddleware(session, effective)
    assert await middleware.abefore_agent({}, None) == {"effective_run_context": effective.storage_value()}
    session.finish.assert_not_called()
    await middleware.aafter_agent({}, None)
    session.finish.assert_awaited_once_with()
