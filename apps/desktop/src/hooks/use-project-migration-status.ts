"use client";

import { useEffect, useState } from "react";

import {
  getThreadProjectMigrationStatus,
  type MigrationStatusError,
  type ThreadProjectMigrationStatus,
} from "@/lib/agent-server/migration-status";
import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";

export type UseProjectMigrationStatusResult = {
  readonly status: ThreadProjectMigrationStatus["status"];
  readonly snapshot: ThreadProjectMigrationStatus | null;
  readonly error: MigrationStatusError | null;
};

const IDLE_STATUS: UseProjectMigrationStatusResult = {
  status: "idle",
  snapshot: null,
  error: null,
};

export function useProjectMigrationStatus(
  connection: AgentServerConnection | null,
): UseProjectMigrationStatusResult {
  const [state, setState] =
    useState<UseProjectMigrationStatusResult>(IDLE_STATUS);

  useEffect(() => {
    if (!connection) {
      return;
    }

    let active = true;
    const load = async () => {
      try {
        const snapshot = await getThreadProjectMigrationStatus({
          agentServerUrl: connection.agentServerUrl,
          uiAccessToken: connection.uiAccessToken,
        });
        if (active)
          setState({ status: snapshot.status, snapshot, error: null });
      } catch (error) {
        if (!active) return;
        setState({
          status: "idle",
          snapshot: null,
          error:
            error && typeof error === "object" && "category" in error
              ? (error as MigrationStatusError)
              : null,
        });
      }
    };

    void load();
    const interval = window.setInterval(() => void load(), 2_000);
    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, [connection]);

  return connection ? state : IDLE_STATUS;
}
