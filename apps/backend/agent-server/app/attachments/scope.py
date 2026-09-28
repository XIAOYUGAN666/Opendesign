import os
from uuid import UUID

from app.attachments.contracts_generated import AttachmentScope
from app.attachments.client import AttachmentError
from app.workspace_runtime.api_server_client import ApiServerWorkspaceClient
from app.workspace_runtime.environment import load_workspace_control_environment
from app.workspace_runtime.resolver import WorkspaceRuntimeResolver
from app.workspace_runtime.thread_client import AgentRuntimeThreadClient


async def resolve_attachment_scope(thread_id: UUID) -> AttachmentScope:
    environment = load_workspace_control_environment(os.environ)
    resolved = await WorkspaceRuntimeResolver(
        AgentRuntimeThreadClient(environment), ApiServerWorkspaceClient(environment)
    ).resolve(thread_id)
    if resolved.thread.metadata.archived:
        raise AttachmentError("ATTACHMENT_THREAD_ARCHIVED", 409)
    return AttachmentScope(
        workspace_id=resolved.binding.workspace_id,
        workspace_binding_version=resolved.binding.workspace_binding_version,
        thread_id=resolved.thread.thread_id,
    )
