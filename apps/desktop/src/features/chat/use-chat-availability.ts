"use client";

import { useAgentServerRuntime } from "@/lib/backend/lifecycle/agent-runtime";
import { getConnectionAvailability } from "@/lib/backend/lifecycle/connection-availability";

export function useChatAvailability() {
  const availability = getConnectionAvailability(useAgentServerRuntime());
  return availability.phase === "ready"
    ? { phase: "ready" as const }
    : availability;
}
