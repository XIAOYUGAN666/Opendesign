"""Describe callable tools from the MCP server's own catalog."""

from dataclasses import dataclass

from mcp.types import PaginatedRequestParams, Tool

from ..package.trust import canonical_bytes, digest


@dataclass(frozen=True, slots=True)
class CatalogTool:
    descriptor: Tool
    fingerprint: str


@dataclass(frozen=True, slots=True)
class DiscoveredTool(CatalogTool):
    session: object
    call_timeout: float | None = None

    async def call(self, arguments: dict):
        if self.call_timeout is None:
            return await self.session.call_tool(self.descriptor.name, arguments)
        return await self.session.call_tool(
            self.descriptor.name, arguments, read_timeout_seconds=self.call_timeout,
        )

    def catalog_definition(self) -> CatalogTool:
        # Approval and MCP invocation metadata must come from the live connection.
        descriptor = Tool(
            name=self.descriptor.name,
            title=self.descriptor.title,
            description=self.descriptor.description,
            input_schema=self.descriptor.input_schema,
            output_schema=self.descriptor.output_schema,
        )
        return CatalogTool(descriptor.model_copy(deep=True), self.fingerprint)


async def discover_tools(session, *, call_timeout: float | None = None) -> dict[str, DiscoveredTool]:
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
            tools[tool.name] = DiscoveredTool(tool, digest(canonical_bytes(contract)), session, call_timeout)
        cursor = result.next_cursor
        if cursor is None:
            return tools
        if cursor in cursors:
            raise ValueError("invalidMcpCursor")
        cursors.add(cursor)


def tool_risk(tool: DiscoveredTool, signed_catalog: dict[str, str]) -> str:
    return "read_only" if signed_catalog.get(tool.descriptor.name) == tool.fingerprint else "unknown"
