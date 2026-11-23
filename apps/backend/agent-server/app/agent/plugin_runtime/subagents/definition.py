"""Read contained, signed role definitions without granting tool access."""

import re
from collections.abc import Callable, Mapping
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

MAX_ROLE_BYTES = 64 * 1024
RoleName = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")]
RolePath = Annotated[str, Field(pattern=r"^agents/[a-z][a-z0-9-]{0,63}\.md$")]
_TOOL = re.compile(r"mcp__([a-zA-Z0-9_-]+?)__([a-zA-Z0-9_-]+)")


class PluginAgents(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    schemaVersion: Literal[1]
    files: list[RolePath] = Field(min_length=1, max_length=64)


class RoleMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    name: RoleName
    description: str = Field(min_length=1, max_length=2000)
    tools: str = Field(max_length=12000)
    model: str = Field(default="inherit", min_length=1, max_length=120)
    reasoning_effort: str | None = Field(default=None, min_length=1, max_length=32)


class ToolReference(BaseModel):
    model_config = ConfigDict(frozen=True)

    server: str
    name: str


class PluginRole(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: RoleName
    description: str
    instructions: str
    model: str
    reasoning_effort: str | None
    tools: tuple[ToolReference, ...]


def _read_role(path: str, raw: bytes, servers: Mapping[str, object]) -> PluginRole:
    if len(raw) > MAX_ROLE_BYTES:
        raise ValueError("invalidPluginRole")
    lines = raw.decode("utf-8").splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("invalidPluginRole")
    end = lines.index("---", 1)
    try:
        frontmatter = yaml.compose("\n".join(lines[1:end]), Loader=yaml.BaseLoader)
    except yaml.YAMLError:
        raise ValueError("invalidPluginRole") from None
    if not isinstance(frontmatter, yaml.MappingNode):
        raise ValueError("invalidPluginRole")
    fields = {}
    for key, value in frontmatter.value:
        if not isinstance(key, yaml.ScalarNode) or not isinstance(value, yaml.ScalarNode) or key.value in fields:
            raise ValueError("invalidPluginRole")
        fields[key.value] = value.value
    metadata = RoleMetadata.model_validate(fields)
    instructions = "\n".join(lines[end + 1:]).strip()
    if not instructions or path != f"agents/{metadata.name}.md":
        raise ValueError("invalidPluginRole")
    tools = []
    for item in metadata.tools.split(",") if metadata.tools else ():
        tool = _TOOL.fullmatch(item.strip())
        if tool is None or tool[1] not in servers:
            raise ValueError("invalidPluginRoleTool")
        reference = ToolReference(server=tool[1], name=tool[2])
        if reference in tools:
            raise ValueError("invalidPluginRoleTool")
        tools.append(reference)
    return PluginRole(
        **metadata.model_dump(exclude={"tools"}), instructions=instructions, tools=tuple(tools)
    )


def load_roles(
    manifest: dict,
    servers: Mapping[str, object],
    read: Callable[[str], bytes],
) -> tuple[PluginRole, ...]:
    extension = manifest.get("extensions", {}).get("ai.opendesign.desktop", {})
    if "agents" not in extension:
        return ()
    declaration = PluginAgents.model_validate(extension["agents"])
    if len(set(declaration.files)) != len(declaration.files):
        raise ValueError("invalidPluginRoles")
    return tuple(_read_role(path, read(path), servers) for path in declaration.files)
