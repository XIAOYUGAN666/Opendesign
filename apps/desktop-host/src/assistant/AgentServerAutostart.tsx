import { useEffect } from "react";
import { startAgentServer } from "@/lib/commands";

let agentServerAutostartRequested = false;

export function AgentServerAutostart() {
  useEffect(() => {
    if (agentServerAutostartRequested) return;
    agentServerAutostartRequested = true;
    void startAgentServer().catch(() => undefined);
  }, []);

  return null;
}
