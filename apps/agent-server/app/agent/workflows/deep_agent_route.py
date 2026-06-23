from __future__ import annotations


async def deep_agent_route(state: dict, deep_agent: object | None) -> dict:
    if deep_agent is None:
        return {"finalResponse": "该任务需要 Deep Agent route，但当前测试未装配 Deep Agent。"}
    result = await deep_agent.ainvoke({"messages": state["messages"]})
    return {"messages": result.get("messages", state["messages"])}
