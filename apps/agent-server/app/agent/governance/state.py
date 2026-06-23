from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langgraph.graph.message import add_messages


class GovernanceState(TypedDict, total=False):
    messages: Annotated[list[Any], add_messages]
    runtimeContext: object
    taskClass: str
    requiredCapabilities: list[str]
    route: str
    finalResponse: str
