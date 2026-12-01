"use client";

import { useCallback } from "react";
import { useWorkspaceRuntime } from "@/features/workspaces/runtime";
import { WorkspacesClientError } from "@/features/workspaces/workspaces-client";

export function useWorkspaceActions() {
  const { client, catalog } = useWorkspaceRuntime();
  const rename = useCallback(
    async (id: string, name: string) => {
      if (!client) throw new WorkspacesClientError("apiUnavailable");
      const workspace = await client.renameWorkspace(id, name);
      await catalog.reload(true);
      return workspace;
    },
    [client, catalog],
  );
  const setListed = useCallback(
    async (id: string, isListed: boolean) => {
      if (!client) throw new WorkspacesClientError("apiUnavailable");
      const workspace = await client.setWorkspaceListed(id, isListed);
      await catalog.reload(true);
      return workspace;
    },
    [client, catalog],
  );
  return { rename, setListed };
}
