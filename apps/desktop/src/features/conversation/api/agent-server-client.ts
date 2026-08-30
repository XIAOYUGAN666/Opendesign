import { Client } from "@langchain/langgraph-sdk";

const LOOPBACK_AGENT_SERVER =
  /^http:\/\/(?:127\.0\.0\.1|localhost):([1-9]\d{0,4})$/u;

export type AgentServerClient = Client;
export type AgentServerThreads = Pick<
  Client["threads"],
  "create" | "delete" | "get" | "search" | "update"
>;

export function createAgentServerClient(apiUrl: string) {
  const match = LOOPBACK_AGENT_SERVER.exec(apiUrl);
  const port = match ? Number(match[1]) : Number.NaN;

  if (!Number.isInteger(port) || port < 1 || port > 65_535) {
    throw new Error("Conversation runtime configuration is invalid.");
  }

  return new Client({ apiUrl, apiKey: null });
}
