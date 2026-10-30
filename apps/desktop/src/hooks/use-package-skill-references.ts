"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import { createLocalPackagesClient } from "@/lib/plugins/local-packages";
import { createPackageE2EClient } from "@/lib/plugins/package-e2e-client";
import { createSkillAgentClient } from "@/lib/skills/agent-client";
import type { PackageSkillReferenceV1 } from "@/lib/plugins/generated/host-contract.v3";

const host =
  process.env.NODE_ENV !== "production" &&
  process.env.NEXT_PUBLIC_SKILL_E2E_FIXTURE === "1"
    ? createPackageE2EClient()
    : createLocalPackagesClient();
type Entry = PackageSkillReferenceV1 & {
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
      const references = await host.references();
      if (current !== epoch.current) return;
      setPhase("ready");
      if (!connection) return;
      try {
        const status = await createSkillAgentClient(connection).status();
        if (current !== epoch.current) return;
        setSnapshot({
          connection,
          entries: references.map((reference) => {
            const item = status.skills.find(
              (skill) =>
                skill.id === reference.id && skill.digest === reference.digest,
            );
            const synced =
              !!status.hostGeneration &&
              status.hostRevision != null &&
              !!item?.synced;
            return {
              ...reference,
              synced,
              enabled: synced && !!item?.enabled,
            };
          }),
        });
        setAgentPhase("ready");
      } catch {
        if (current === epoch.current) setAgentPhase("failed");
      }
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
