import type { ToolRegistrySnapshot } from "../lib/toolRegistry";

type McpServerListProps = {
  registry: ToolRegistrySnapshot | null;
  onStartRfem: () => void;
};

export function McpServerList({ registry, onStartRfem }: McpServerListProps) {
  return (
    <aside aria-label="MCP 服务">
      <button type="button" onClick={onStartRfem}>启动 RFEM MCP</button>
      <div>Revision: {registry?.revision ?? "-"}</div>
      <ul>
        {(registry?.providers ?? []).map((provider) => (
          <li key={provider.id}>
            {provider.id} / {provider.status}
          </li>
        ))}
      </ul>
    </aside>
  );
}
