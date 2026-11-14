"""Describe callable tools from the MCP server's own catalog."""

from dataclasses import dataclass

from mcp.types import PaginatedRequestParams

from ..package.trust import canonical_bytes, digest


@dataclass(frozen=True, slots=True)
class DiscoveredTool:
    descriptor: object
    fingerprint: str
    session: object

    async def call(self, arguments: dict):
        return await self.session.call_tool(self.descriptor.name, arguments)


async def discover_tools(session) -> dict[str, DiscoveredTool]:
    tools = {}
    cursor = None
    cursors = set()
    while True:
        result = await session.list_tools(
            params=PaginatedRequestParams(cursor=cursor) if cursor else None
        )
        for tool in result.tools:
            if tool.name in tools:
                raise ValueError("duplicateMcpTool")
            contract = tool.model_dump(mode="json", by_alias=True, exclude_none=True)
            tools[tool.name] = DiscoveredTool(tool, digest(canonical_bytes(contract)), session)
        cursor = result.next_cursor
        if cursor is None:
            return tools
        if cursor in cursors:
            raise ValueError("invalidMcpCursor")
        cursors.add(cursor)


def tool_risk(tool: DiscoveredTool, signed_catalog: dict[str, str]) -> str:
    return "read_only" if signed_catalog.get(tool.descriptor.name) == tool.fingerprint else "unknown"
