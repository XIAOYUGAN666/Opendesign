"""Production end authority with the existing deterministic zero-effect test graph.

The Workspace readiness presentation remains the existing browser fixture. This
does not claim a real Business API, engineering Provider, or native acceptance.
"""

import os

from starlette.routing import Route
from tests.integration.agent.test_plugin_task_end import _FIXTURE
from workspace_preflight_control_api import readiness

# Reuse the already exercised graph and production App/auth/coordinator rather
# than a second browser implementation of END, receipts, or logical scopes.
exec(compile(_FIXTURE, __file__, "exec"))  # noqa: S102 - fixed tracked deterministic test graph only

# The browser's existing synthetic Workspace has no real execution environment.
# Only its readiness presentation is supplied here; /end remains production.
app.router.routes.insert(  # noqa: F821 - exported by the fixed test fixture above
    0,
    Route(
        "/workspace-runtime/workspaces/{workspace_id}/readiness",
        readiness,
        methods=["GET"],
    ),
)

# The in-process synthetic Business API routes share this fixture's authenticated
# server. Use its runtime test principal, never a production/business credential.
os.environ["API_SERVER_AGENT_TOKEN"] = os.environ["AGENT_SERVER_RUNTIME_TOKEN"]
