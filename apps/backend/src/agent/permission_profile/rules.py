from __future__ import annotations

from pathlib import PureWindowsPath
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

WORKSPACE_RULES_NAMESPACE = ("application", "permission-rules")

RuleDecision = Literal["allow", "needsHumanApproval", "forbidden"]
Argument = Annotated[str, StringConstraints(min_length=1, max_length=1024, pattern=r"^[^\x00-\x1f]+$")]


class _RuleModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class CommandRuleInput(_RuleModel):
    kind: Literal["command"]
    decision: RuleDecision
    prefix: tuple[Argument, ...] = Field(min_length=1, max_length=32)


class FolderRuleInput(_RuleModel):
    kind: Literal["read", "write"]
    decision: RuleDecision
    path: Argument

    @field_validator("path")
    @classmethod
    def normalize_selection(cls, value: str) -> str:
        normalized = value.strip().removeprefix("/workspace/")
        path = PureWindowsPath(normalized)
        if not normalized or path.drive and not path.is_absolute() or ".." in path.parts:
            raise ValueError("invalid directory rule")
        return normalized


class NetworkRuleInput(_RuleModel):
    kind: Literal["network"]
    decision: RuleDecision
    protocol: Literal["http", "https", "socks5"]
    host: str = Field(min_length=1, max_length=253, pattern=r"^[\w.:%-]+$")
    port: int = Field(ge=1, le=65535, strict=True)


RuleDefinition = Annotated[CommandRuleInput | FolderRuleInput | NetworkRuleInput, Field(discriminator="kind")]


class WorkspacePermissionRule(_RuleModel):
    id: UUID
    rule: RuleDefinition


class WorkspacePermissionRules(_RuleModel):
    workspace_id: UUID = Field(alias="workspaceId")
    binding_version: int = Field(alias="bindingVersion", gt=0, strict=True)
    revision: int = Field(ge=0, strict=True)
    rules: tuple[WorkspacePermissionRule, ...] = ()
