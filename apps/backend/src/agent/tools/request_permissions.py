from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Any, Literal

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolArg
from langgraph.types import Command
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.agent.execution.contracts_generated import (
    RequestedScope1,
    RequestedScope2,
    RequestedScope3,
)
from src.agent.runtime.run_context import EffectiveRunContext

REQUEST_PERMISSIONS = "request_permissions"
EXECUTE_OUTSIDE_SANDBOX = "execute_outside_sandbox"
GRANT_STATE = "native_permission_grants"
PermissionScope = Annotated[RequestedScope1 | RequestedScope2 | RequestedScope3, Field(discriminator="kind")]


class PermissionRequestArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scopes: list[PermissionScope] = Field(min_length=1, max_length=16)
    lifetime: Literal["turn", "session"] = "turn"


class _RuntimePermissionRequestArgs(PermissionRequestArgs):
    runtime: Annotated[Any, InjectedToolArg]


class NativePermissionGrant(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    tool_call_id: str
    thread_id: str
    logical_run_id: str
    workspace_id: str
    binding_version: int
    request: PermissionRequestArgs

    def applies_to(self, context: EffectiveRunContext) -> bool:
        return (
            self.thread_id == str(context.thread_id)
            and self.workspace_id == str(context.workspace_id)
            and self.binding_version == context.workspace_binding_version
            and (self.request.lifetime == "session" or self.logical_run_id == str(context.logical_run_id))
        )


def matching_native_scopes(state: Mapping[str, Any], context: EffectiveRunContext) -> list[PermissionScope]:
    scopes: list[PermissionScope] = []
    for value in state.get(GRANT_STATE) or ():
        try:
            grant = NativePermissionGrant.model_validate(value)
        except ValidationError:
            continue
        if grant.applies_to(context):
            scopes.extend(scope for scope in grant.request.scopes if scope not in scopes)
    return scopes


def merge_native_grants(
    current: list[dict[str, Any]], incoming: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    return list({(item["logical_run_id"], item["tool_call_id"]): item for item in [*current, *incoming]}.values())


@tool(REQUEST_PERMISSIONS, args_schema=_RuntimePermissionRequestArgs)
def request_permissions(
    scopes: list[PermissionScope],
    runtime: ToolRuntime,
    lifetime: Literal["turn", "session"] = "turn",
) -> Command[Any]:
    """Request permission for specific folders or network destinations before using them.

    Use kind 'write' or 'read' with the exact folder path, or kind 'network' with
    a protocol, hostname and port. Choose 'turn' for this task or 'session' if
    the user asked to reuse the permission for the rest of this conversation.
    """
    context = EffectiveRunContext.model_validate(runtime.state["effective_run_context"])
    grant = NativePermissionGrant(
        tool_call_id=runtime.tool_call_id,
        thread_id=str(context.thread_id),
        logical_run_id=str(context.logical_run_id),
        workspace_id=str(context.workspace_id),
        binding_version=context.workspace_binding_version,
        request=PermissionRequestArgs(scopes=scopes, lifetime=lifetime),
    )
    return Command(update={
        GRANT_STATE: [grant.model_dump(mode="json")],
        "messages": [ToolMessage(
            name=REQUEST_PERMISSIONS,
            tool_call_id=runtime.tool_call_id,
            content="已取得所请求的权限。" if lifetime == "turn" else "已为本对话取得所请求的权限。",
        )],
    })


@tool(EXECUTE_OUTSIDE_SANDBOX)
def execute_outside_sandbox(command: str, justification: str) -> str:
    """Request one command outside the sandbox when a scoped folder or network grant is insufficient."""
    raise RuntimeError("local execution middleware is required")
