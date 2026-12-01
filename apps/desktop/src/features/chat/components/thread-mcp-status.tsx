"use client";

import { useEffect, useState } from "react";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import { createPluginSessionClient } from "@/features/plugins/agent-client";
import { Skeleton } from "@/components/ui/skeleton";

type Server = Awaited<
  ReturnType<ReturnType<typeof createPluginSessionClient>["mcpStatus"]>
>[number];

const reasons: Record<string, string> = {
  mcpAuthorizationRequired: "需要在插件详情授权",
  installationUnavailable: "插件安装已变更",
  mcpConnectionFailed: "未能建立 MCP 会话",
  mcpStartupTimeout: "MCP Server 启动或工具发现超时",
};

export function ThreadMcpStatus({
  connection,
  threadId,
}: {
  connection: AgentServerConnection;
  threadId: string;
}) {
  const [view, setView] = useState<{
    connection: AgentServerConnection;
    threadId: string;
    servers?: Server[];
  }>();
  useEffect(() => {
    const abort = new AbortController();
    void createPluginSessionClient(connection)
      .mcpStatus(threadId, abort.signal)
      .then(
        (servers) => {
          if (!abort.signal.aborted) setView({ connection, threadId, servers });
        },
        () => {
          if (!abort.signal.aborted) setView({ connection, threadId });
        },
      );
    return () => abort.abort();
  }, [connection, threadId]);

  const current =
    view?.connection === connection && view.threadId === threadId
      ? view
      : undefined;
  if (!current)
    return (
      <div
        role="status"
        aria-label="正在读取会话状态"
        aria-busy="true"
        className="space-y-2 px-3 py-2"
      >
        <Skeleton className="h-4 w-32" />
        <Skeleton className="h-3 w-24" />
      </div>
    );
  if (!current.servers)
    return (
      <p className="px-3 py-2 text-sm text-muted-foreground">
        会话状态暂不可用
      </p>
    );
  if (!current.servers.length)
    return (
      <p className="px-3 py-2 text-sm text-muted-foreground">
        当前会话暂无 MCP Server
      </p>
    );
  return (
    <ul className="min-h-0 overflow-y-auto p-1" aria-label="MCP 会话状态">
      {current.servers.map((server) => (
        <li
          key={`${server.pluginId}/${server.id}`}
          className="px-2 py-1.5 text-sm"
        >
          <span>{server.id}</span>
          <span className="ml-2 text-muted-foreground">
            {server.pluginId.split("@")[0]}
          </span>
          <span className="ml-2 text-muted-foreground">
            {server.ready ? "已就绪" : server.reason ? "不可用" : "正在准备"}
          </span>
          {server.reason ? (
            <p className="text-xs text-muted-foreground">
              {reasons[server.reason] ?? "MCP Server 暂不可用"}
            </p>
          ) : null}
          {server.tools?.length ? (
            <p className="break-words text-xs text-muted-foreground">
              {server.tools.join("、")}
            </p>
          ) : null}
        </li>
      ))}
    </ul>
  );
}
