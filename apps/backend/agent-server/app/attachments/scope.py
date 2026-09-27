import os
from uuid import UUID

from app.attachments.contracts_generated import AttachmentScope
from app.attachments.client import AttachmentError
from app.project_runtime.api_server_client import ApiServerProjectClient
from app.project_runtime.environment import load_project_control_environment
from app.project_runtime.resolver import ProjectRuntimeResolver
from app.project_runtime.thread_client import AgentRuntimeThreadClient


async def resolve_attachment_scope(thread_id: UUID) -> AttachmentScope:
    environment = load_project_control_environment(os.environ)
    resolved = await ProjectRuntimeResolver(
        AgentRuntimeThreadClient(environment), ApiServerProjectClient(environment)
    ).resolve(thread_id)
    if resolved.thread.metadata.archived:
        raise AttachmentError("ATTACHMENT_THREAD_ARCHIVED", 409)
    return AttachmentScope(
        project_id=resolved.binding.project_id,
        workspace_binding_version=resolved.binding.workspace_binding_version,
        thread_id=resolved.thread.thread_id,
    )
