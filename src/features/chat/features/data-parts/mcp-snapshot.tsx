export function McpSnapshotDataPart({ data }: { data: unknown }) {
  const servers = typeof data === "object" && data !== null && "enabled_mcp_servers" in data
    ? (data as { enabled_mcp_servers?: string[] }).enabled_mcp_servers ?? []
    : [];
  return (
    <section className="opendesign-data-part" aria-label="MCP 状态">
      {servers.length === 0 ? "未连接 MCP" : servers.join(", ")}
    </section>
  );
}
