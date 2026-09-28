from uuid import UUID

from app.workspace_runtime.sandbox.repository import (
    SandboxGenerationRecord,
    SandboxStoreRepository,
)


async def active_generation(
    repository: SandboxStoreRepository,
    *,
    workspace_id: UUID,
    thread_id: UUID,
    workspace_binding_version: int,
    sandbox_id: str,
    lease_id: UUID,
    expected: SandboxGenerationRecord | None,
    template_id: str,
    template_fingerprint: str,
    permission_profile_revision: int = 1,
) -> SandboxGenerationRecord:
    """Build a test fixture through the current reserve/activate contract."""
    reserved = await repository.reserve_generation(
        workspace_id=workspace_id,
        thread_id=thread_id,
        workspace_binding_version=workspace_binding_version,
        lease_id=lease_id,
        expected=expected,
        template_id=template_id,
        template_fingerprint=template_fingerprint,
        permission_profile_revision=permission_profile_revision,
        network_mode="offline",
    )
    return await repository.activate_generation(reserved, sandbox_id=sandbox_id)
