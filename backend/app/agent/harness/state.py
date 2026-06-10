from __future__ import annotations

from typing import Any

from typing_extensions import TypedDict

AgentNamespace = dict[str, Any]


class LayeredAgentState(TypedDict, total=False):
    conversation: AgentNamespace
    runtime: AgentNamespace
    harness: AgentNamespace
    model: AgentNamespace
    tools: AgentNamespace
    extensions: AgentNamespace
    planning: AgentNamespace
    memory: AgentNamespace
    context: AgentNamespace
    knowledge: AgentNamespace
    tasks: AgentNamespace
    ui: AgentNamespace


class StatePatch(TypedDict, total=False):
    conversation: AgentNamespace
    runtime: AgentNamespace
    harness: AgentNamespace
    model: AgentNamespace
    tools: AgentNamespace
    extensions: AgentNamespace
    planning: AgentNamespace
    memory: AgentNamespace
    context: AgentNamespace
    knowledge: AgentNamespace
    tasks: AgentNamespace
    ui: AgentNamespace
