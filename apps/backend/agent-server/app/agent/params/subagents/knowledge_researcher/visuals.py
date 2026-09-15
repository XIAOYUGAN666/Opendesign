"""Keep image bytes scoped to one child invocation, including cancellation."""

from __future__ import annotations

from langchain_core.runnables import Runnable, RunnableLambda

from app.agent.params.subagents.knowledge_researcher.tools import EphemeralVisualCache


class PrivateVisualRunnable(RunnableLambda):
    """Invocation guard with an inspectable, official compiled child graph."""

    wrapped_graph: Runnable


def private_visual_invocation(
    graph: Runnable, cache: EphemeralVisualCache
) -> PrivateVisualRunnable:
    """Preserve the child subgraph while clearing cache on every exit path."""

    def invoke(state: dict, config: dict) -> dict:
        token = cache.activate()
        try:
            return graph.invoke(state, config)
        finally:
            cache.deactivate(token)

    async def ainvoke(state: dict, config: dict) -> dict:
        token = cache.activate()
        try:
            return await graph.ainvoke(state, config)
        finally:
            cache.deactivate(token)

    wrapper = PrivateVisualRunnable(invoke, afunc=ainvoke, name="knowledge-private-invocation")
    wrapper.wrapped_graph = graph
    return wrapper
