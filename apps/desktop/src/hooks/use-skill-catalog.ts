"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import {
  createSkillAgentClient,
  projectSkillStatus,
  type SkillAgentStatus,
} from "@/lib/skills/agent-client";
import { createSkillHostClient } from "@/lib/skills/host-client";
import type {
  PendingSkillImportV1,
  SkillCatalogEntryV1,
} from "@/lib/skills/generated/host-contract";

const host = createSkillHostClient();
type Phase = "loading" | "ready" | "failed";
function category(error: unknown): string {
  return typeof error === "object" && error !== null && "category" in error
    ? String((error as { category: unknown }).category)
    : "unavailable";
}

export function useSkillCatalog(agentConnection?: AgentServerConnection) {
  const [entries, setEntries] = useState<SkillCatalogEntryV1[]>([]);
  const [phase, setPhase] = useState<Phase>("loading");
  const [error, setError] = useState<string>();
  const [agentSnapshot, setAgentSnapshot] = useState<{
    connection: AgentServerConnection;
    status: SkillAgentStatus;
  }>();
  const requestVersion = useRef(0);
  const [pendingImport, setPendingImport] = useState<PendingSkillImportV1>();
  const [busy, setBusy] = useState(false);
  const agentStatus =
    agentSnapshot?.connection === agentConnection
      ? agentSnapshot?.status
      : undefined;

  const refresh = useCallback(async () => {
    const version = ++requestVersion.current;
    setPhase("loading");
    setAgentSnapshot(undefined);
    try {
      const nextEntries = await host.list();
      if (version !== requestVersion.current) return;
      setEntries(nextEntries);
      setError(undefined);
    } catch (caught) {
      if (version !== requestVersion.current) return;
      setPhase("failed");
      setError(category(caught));
      return;
    }
    if (agentConnection) {
      try {
        const status = await createSkillAgentClient(agentConnection).status();
        if (version !== requestVersion.current) return;
        setAgentSnapshot({ connection: agentConnection, status });
      } catch {
        if (version === requestVersion.current) setAgentSnapshot(undefined);
      }
    }
    if (version === requestVersion.current) setPhase("ready");
  }, [agentConnection]);
  useEffect(() => {
    const version = requestVersion;
    let active = true;
    void Promise.resolve().then(() => {
      if (active) return refresh();
    });
    return () => {
      active = false;
      version.current++;
    };
  }, [refresh]);
  const projected = useMemo(
    () => projectSkillStatus(entries, agentStatus),
    [entries, agentStatus],
  );
  const mutate = async (action: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await action();
      await refresh();
    } finally {
      setBusy(false);
    }
  };
  return {
    entries: projected,
    phase,
    error,
    agentPhase: agentConnection
      ? phase === "loading"
        ? "loading"
        : agentStatus
          ? "ready"
          : "failed"
      : "unavailable",
    agentStatus,
    pendingImport,
    busy,
    refresh,
    actions: {
      async reconcile() {
        await host.reconcile();
        await refresh();
      },
      readFile: host.read,
      async pickFolder() {
        const result = await host.pickFolder();
        setPendingImport(result ?? undefined);
        return result;
      },
      clearPendingImport() {
        setPendingImport(undefined);
      },
      install: (entry: SkillCatalogEntryV1, token?: string) =>
        mutate(() => host.install(entry.id, entry.digest, token)),
      trust: (entry: SkillCatalogEntryV1) =>
        mutate(() => host.trust(entry.id, entry.digest, entry.revision)),
      uninstall: (entry: SkillCatalogEntryV1) =>
        mutate(() => host.uninstall(entry.id, entry.revision)),
      async activate(entry: SkillCatalogEntryV1, enabled: boolean) {
        if (
          !agentConnection ||
          !agentStatus ||
          !projected.find((value) => value.id === entry.id)?.synced
        ) {
          throw Object.freeze({ category: "agentUnavailable" });
        }
        setBusy(true);
        const version = requestVersion.current;
        try {
          const status = await createSkillAgentClient(agentConnection).activate(
            entry.id,
            agentStatus.revision,
            enabled,
          );
          if (version === requestVersion.current) {
            setAgentSnapshot({ connection: agentConnection, status });
          }
        } catch (error) {
          await refresh();
          throw error;
        } finally {
          setBusy(false);
        }
      },
    },
  };
}
