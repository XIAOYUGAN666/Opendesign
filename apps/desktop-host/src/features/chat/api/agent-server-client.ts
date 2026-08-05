import { Client } from "@langchain/langgraph-sdk";

export type AgentServerThreads = Pick<
  Client["threads"],
  "create" | "delete" | "get" | "search" | "update"
>;

export function createAgentServerClient(apiUrl: string) {
  return new Client({ apiUrl });
}
