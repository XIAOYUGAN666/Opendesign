from __future__ import annotations


async def provider_status_workflow(state: dict) -> dict:
    return {"finalResponse": "当前能力状态由 Tool Runtime State 决定。"}
