"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type {
  ApprovalMode,
  ServerSettings,
} from "@/lib/plugins/management-client";

const modes: { value: ApprovalMode; label: string }[] = [
  { value: "auto", label: "自动" },
  { value: "prompt", label: "每次询问" },
  { value: "writes", label: "写入时询问" },
  { value: "approve", label: "跳过工具询问" },
];

function ApprovalSelect({
  label,
  value,
  inherit,
  change,
}: {
  label: string;
  value: ApprovalMode | null;
  inherit?: boolean;
  change: (value: ApprovalMode | null) => void;
}) {
  return (
    <Select
      value={value ?? "inherit"}
      onValueChange={(next) =>
        change(next === "inherit" ? null : (next as ApprovalMode))
      }
    >
      <SelectTrigger aria-label={label} size="sm">
        <SelectValue>
          {value
            ? modes.find((mode) => mode.value === value)?.label
            : "继承 Server"}
        </SelectValue>
      </SelectTrigger>
      <SelectContent>
        {inherit ? <SelectItem value="inherit">继承 Server</SelectItem> : null}
        {modes.map((mode) => (
          <SelectItem key={mode.value} value={mode.value}>
            {mode.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

export function PluginServerSettings({
  client,
  packageId,
  revision,
}: {
  client: import("@/lib/plugins/client").PluginClient;
  packageId: string;
  revision: number;
}) {
  const [snapshot, setSnapshot] = useState<{
    packageId: string;
    servers: ServerSettings[];
  }>();
  const [failed, setFailed] = useState(false);
  const [pending, setPending] = useState(false);
  useEffect(() => {
    let active = true;
    void client.serverSettings(packageId).then(
      (servers) => {
        if (active) setSnapshot({ packageId, servers });
      },
      () => {
        if (active) setFailed(true);
      },
    );
    return () => {
      active = false;
    };
  }, [client, packageId, revision]);
  const save = (target: string[], value: boolean | ApprovalMode | null) => {
    if (pending) return;
    setPending(true);
    void client
      .saveServerSetting(packageId, target, value)
      .then(async () => {
        setSnapshot({
          packageId,
          servers: await client.serverSettings(packageId),
        });
        setFailed(false);
      })
      .catch(() => setFailed(true))
      .finally(() => setPending(false));
  };
  const servers = snapshot?.packageId === packageId ? snapshot.servers : [];
  if (!servers.length && !failed) return null;
  return (
    <section aria-label="MCP 配置与授权" className="space-y-3">
      <h3 className="font-medium">MCP 配置与授权</h3>
      {failed ? (
        <p role="alert" className="text-sm text-muted-foreground">
          配置暂不可用，请重试。
        </p>
      ) : null}
      {servers.map((server) => {
        const target = ["server", `${packageId}@official`, server.id];
        return (
          <div key={server.id} className="space-y-2 rounded-md border p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-sm font-medium">{server.id}</span>
              <div className="flex items-center gap-2">
                {server.oauth ? (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      void client
                        .authorizeServer(packageId, server.id)
                        .catch(() => setFailed(true));
                    }}
                  >
                    {server.authorization === "authorized"
                      ? "重新授权"
                      : "授权"}
                  </Button>
                ) : null}
                <ApprovalSelect
                  label={`${server.id} 默认审批`}
                  value={server.approval}
                  change={(value) => save([...target, "approval"], value)}
                />
                <Switch
                  aria-label={`启用 ${server.id}`}
                  checked={server.enabled}
                  disabled={pending}
                  onCheckedChange={(enabled) => save(target, enabled)}
                />
              </div>
            </div>
            {server.tools.map((tool) => {
              const toolTarget = [
                "tool",
                `${packageId}@official`,
                server.id,
                tool.id,
              ];
              return (
                <div
                  key={tool.id}
                  className="flex items-center gap-2 border-t pt-2"
                >
                  <span
                    className="min-w-0 flex-1 truncate text-sm"
                    title={tool.description}
                  >
                    {tool.id}
                  </span>
                  <ApprovalSelect
                    inherit
                    label={`${tool.id} 审批`}
                    value={tool.approval}
                    change={(value) => save([...toolTarget, "approval"], value)}
                  />
                  <Switch
                    aria-label={`启用 ${tool.id}`}
                    checked={tool.enabled}
                    disabled={pending}
                    onCheckedChange={(enabled) => save(toolTarget, enabled)}
                  />
                </div>
              );
            })}
          </div>
        );
      })}
    </section>
  );
}
