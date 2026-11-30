"""Typed input for the Agent's read-only connector discovery tool."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

PLUGIN_DISCOVERY_TOOL_NAME = "find_plugin_tools"

ServerId = Annotated[str, StringConstraints(pattern=r"^server_[0-9a-f]{16}$")]


class PluginDiscoveryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    server_ids: list[ServerId] = Field(min_length=1, max_length=5)

    @field_validator("server_ids")
    @classmethod
    def _unique(cls, server_ids: list[str]) -> list[str]:
        if len(set(server_ids)) != len(server_ids):
            raise ValueError("Server IDs must be unique")
        return server_ids
