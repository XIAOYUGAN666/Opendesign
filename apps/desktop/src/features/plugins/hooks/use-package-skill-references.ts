"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import { readInstalledPluginSkills } from "@/features/plugins/management-client";

type Entry = {
  id: string;
  name: string;
  description: string;
  synced: boolean;
  enabled: boolean;
};

export function usePackageSkillReferences(connection?: AgentServerConnection) {
  const [snapshot, setSnapshot] = useState<{
    connection: AgentServerConnection;
    entries: Entry[];
  }>();
  const [phase, setPhase] = useState<"loading" | "ready" | "failed">("loading");
  const [agentPhase, setAgentPhase] = useState<
    "loading" | "ready" | "failed" | "unavailable"
  >("unavailable");
  const epoch = useRef(0);
  const refresh = useCallback(async () => {
    const current = ++epoch.current;
    setPhase("loading");
    setAgentPhase(connection ? "loading" : "unavailable");
    setSnapshot(undefined);
    try {
      if (!connection) {
        setPhase("ready");
        return;
      }
      const entries = await readInstalledPluginSkills(connection);
      if (current !== epoch.current) return;
      setSnapshot({
        connection,
        entries: entries.map((entry) => ({
          id: entry.id,
          description: entry.description ?? "",
          name: entry.title,
          synced: true,
          enabled: entry.enabled && entry.packageEnabled,
        })),
      });
      setPhase("ready");
      setAgentPhase("ready");
    } catch {
      if (current === epoch.current) setPhase("failed");
    }
  }, [connection]);
  useEffect(() => {
    let active = true;
    const requestEpoch = epoch;
    void Promise.resolve().then(() => {
      if (active) return refresh();
    });
    const changed = () => void refresh();
    window.addEventListener("package-skills-changed", changed);
    return () => {
      active = false;
      requestEpoch.current++;
      window.removeEventListener("package-skills-changed", changed);
    };
  }, [refresh]);
  return {
    entries:
      snapshot && snapshot.connection === connection ? snapshot.entries : [],
    phase,
    agentPhase,
    refresh,
  };
}
