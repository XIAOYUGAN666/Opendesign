export type ToolCallHistoryRecord = {
  id: string;
  providerId: string;
  toolName: string;
  status: "complete" | "error" | "running";
  startedAt: string;
  durationMs: number;
  risk: string;
  error?: string;
};
