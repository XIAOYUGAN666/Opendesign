import type { SubagentDiscoverySnapshot } from "@langchain/react";

/** Find the child spawned by this root task part without assuming namespace keys. */
export function findKnowledgeSubagent(
  discovered: ReadonlyMap<string, SubagentDiscoverySnapshot>,
  toolCallId: string,
): SubagentDiscoverySnapshot | undefined {
  let match: SubagentDiscoverySnapshot | undefined;
  for (const snapshot of discovered.values()) {
    if (
      snapshot.id !== toolCallId ||
      snapshot.name !== "knowledge-researcher" ||
      snapshot.parentId !== null
    ) {
      continue;
    }
    if (match) return undefined;
    match = snapshot;
  }
  return match;
}
