import type { DataMessagePartProps } from "@assistant-ui/react";

import { McpSnapshotDataPart } from "../features/data-parts/mcp-snapshot";
import { SubagentsDataPart } from "../features/data-parts/subagents";
import { TodosDataPart } from "../features/data-parts/todos";

export function DataParts({ name, data }: DataMessagePartProps) {
  if (name === "todos") return <TodosDataPart data={data} />;
  if (name === "mcp_snapshot") return <McpSnapshotDataPart data={data} />;
  if (name === "subagents") return <SubagentsDataPart data={data} />;
  return (
    <section className="opendesign-data-part" aria-label="运行数据">
      {JSON.stringify(data)}
    </section>
  );
}
