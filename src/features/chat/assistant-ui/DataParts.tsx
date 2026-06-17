import { McpSnapshotDataPart } from "../features/data-parts/mcp-snapshot";
import { SubagentsDataPart } from "../features/data-parts/subagents";
import { TodosDataPart } from "../features/data-parts/todos";

export function DataParts({ part }: { part: { type: string; data: unknown } }) {
  if (part.type === "todos") return <TodosDataPart data={part.data} />;
  if (part.type === "mcp_snapshot") return <McpSnapshotDataPart data={part.data} />;
  if (part.type === "subagents") return <SubagentsDataPart data={part.data} />;
  return null;
}
