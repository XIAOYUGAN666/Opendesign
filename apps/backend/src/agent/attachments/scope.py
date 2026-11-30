import os
from uuid import UUID

from src.agent.attachments.contracts_generated import AttachmentScope
from src.agent.attachments.client import AttachmentError
from src.agent.workspace.api_server_client import ApiServerWorkspaceClient
from src.agent.workspace.environment import load_workspace_control_environment
from src.agent.workspace.resolver import WorkspaceRuntimeResolver
from src.agent.workspace.thread_client import AgentRuntimeThreadClient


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
