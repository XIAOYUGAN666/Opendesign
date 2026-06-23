from __future__ import annotations


async def current_lookup_workflow(state: dict) -> dict:
    return {"finalResponse": "当前查询需要实时数据源；本阶段只验证路由和预算。"}
