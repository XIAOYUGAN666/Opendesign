from __future__ import annotations

from app.models.assistant_config import ASSISTANT_CONFIG_STORE, AssistantConfigVersion


class AssistantConfigService:
    async def apply(
        self,
        *,
        tenant_id: str,
        actor_user_id: str,
        model_profile: str,
        prompt_template: str,
        tool_profile: str,
        note: str,
    ) -> AssistantConfigVersion:
        return await ASSISTANT_CONFIG_STORE.create_version(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            model_profile=model_profile,
            prompt_template=prompt_template,
            tool_profile=tool_profile,
            note=note,
        )

    async def rollback(self, *, tenant_id: str, actor_user_id: str, version_id: str) -> AssistantConfigVersion | None:
        return await ASSISTANT_CONFIG_STORE.rollback_version(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            version_id=version_id,
        )

    async def get_active(self, *, tenant_id: str) -> AssistantConfigVersion | None:
        return await ASSISTANT_CONFIG_STORE.get_active(tenant_id=tenant_id)

    async def audit(self, *, tenant_id: str, limit: int = 50) -> list[dict]:
        return await ASSISTANT_CONFIG_STORE.list_audit(tenant_id=tenant_id, limit=limit)


ASSISTANT_CONFIG_SERVICE = AssistantConfigService()
