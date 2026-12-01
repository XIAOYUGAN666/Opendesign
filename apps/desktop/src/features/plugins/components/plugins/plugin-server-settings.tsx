"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "@/components/ui/toast";
import { ChevronRight, Plug } from "lucide-react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectSeparator,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type {
  ApprovalMode,
  ServerSettings,
} from "@/features/plugins/management-client";

const modeLabels = {
  auto: "自动",
  prompt: "每次询问",
  writes: "写入询问",
} satisfies Record<ApprovalMode, string>;

const modeDescriptions: Record<ApprovalMode, string> = {
  auto: "根据当前权限模式处理",
  prompt: "每次调用工具前询问",
  writes: "跳过只读操作，写入操作前询问",
};

function ApprovalSelect({
  label,
  value,
  disabled,
  connector,
  change,
}: {
  label: string;
  value: ApprovalMode | "mixed";
  disabled?: boolean;
  connector?: boolean;
  change: (value: ApprovalMode) => void;
}) {
  return (
    <Select
      disabled={disabled}
      value={value}
      onValueChange={(next, details) => {
        // Base UI can reset its selection when the read-only mixed item disappears.
        if (
          details.reason === "item-press" &&
          next !== null &&
          next !== "mixed"
        )
          change(next);
      }}
    >
      <SelectTrigger aria-label={label} size="sm" className="w-32">
        <SelectValue>
          {value === "mixed" ? "混合" : modeLabels[value]}
        </SelectValue>
      </SelectTrigger>
      <SelectContent className={connector ? "min-w-52" : undefined}>
        {value === "mixed" ? (
          <>
            <SelectItem value="mixed" disabled>
              混合
            </SelectItem>
            <SelectSeparator />
          </>
        ) : null}
        {(Object.keys(modeLabels) as ApprovalMode[])
          .filter((mode) => connector || mode !== "writes")
          .map((mode) => (
            <SelectItem key={mode} value={mode} label={modeLabels[mode]}>
              <span className="flex flex-col items-start gap-0.5">
                <span>{modeLabels[mode]}</span>
                {connector ? (
                  <span className="text-xs font-normal text-muted-foreground">
                    {modeDescriptions[mode]}
                  </span>
                ) : null}
              </span>
            </SelectItem>
          ))}
      </SelectContent>
    </Select>
  );
}

export function PluginServerSettings({
  client,
  packageId,
  packageEnabled,
  revision,
  onRefresh,
  toolIds,
}: {
  client: import("@/features/plugins/client").PluginClient;
  packageId: string;
  packageEnabled: boolean;
  revision: number;
  onRefresh: () => Promise<void>;
  toolIds?: readonly string[];
}) {
  const [snapshot, setSnapshot] = useState<{
    packageId: string;
    servers: ServerSettings[];
  }>();
  const showSettings = useCallback(
    (servers: readonly ServerSettings[]) => {
      setSnapshot((previous) => ({
        packageId,
        servers: servers.map((server) => {
          if (server.toolsDiscovered || previous?.packageId !== packageId)
            return server;
          const last = previous.servers.find(({ id }) => id === server.id);
          // A reconnect can return a different manifest preview while the
          // previously discovered list is still the one displayed.
          if (!last || (!last.toolsDiscovered && server.tools.length))
            return server;
          const refreshed = new Map(
            server.tools.map((tool) => [tool.id, tool]),
          );
          return {
            ...server,
            toolsDiscovered: last.toolsDiscovered,
            tools: last.tools.map((tool) => {
              const next = refreshed.get(tool.id);
              return next ? { ...tool, enabled: next.enabled } : tool;
            }),
          };
        }),
      }));
    },
    [packageId],
  );
  const nextRead = useRef(0);
  const appliedRead = useRef(0);
  const [failed, setFailed] = useState(false);
  const pending = useRef(new Set<string>());
  const [saving, setSaving] = useState<ReadonlySet<string>>(() => new Set());
  const savingTarget = (target: string[]) => saving.has(JSON.stringify(target));
  useEffect(() => {
    let active = true;
    const read = ++nextRead.current;
    void client.serverSettings(packageId).then(
      (servers) => {
        if (active && read > appliedRead.current) {
          appliedRead.current = read;
          showSettings(servers);
          setFailed(false);
        }
      },
      () => {
        if (active && appliedRead.current === 0) setFailed(true);
      },
    );
    return () => {
      active = false;
    };
  }, [client, packageId, revision, showSettings]);
  const save = (target: string[], value: boolean | ApprovalMode | null) => {
    const key = JSON.stringify(target);
    if (!packageEnabled || pending.current.has(key)) return;
    pending.current.add(key);
    setSaving(new Set(pending.current));
    void client
      .saveServerSetting(packageId, target, value)
      .then(async () => {
        const read = ++nextRead.current;
        const servers = await client.serverSettings(packageId);
        if (read > appliedRead.current) {
          appliedRead.current = read;
          showSettings(servers);
          setFailed(false);
        }
        await onRefresh();
      })
      .catch(() =>
        toast.add({ title: "连接器设置保存失败，请重试", type: "error" }),
      )
      .finally(() => {
        pending.current.delete(key);
        setSaving(new Set(pending.current));
      });
  };
  const found = snapshot?.packageId === packageId ? snapshot.servers : [];
  const servers = toolIds
    ? found
        .map((server) => ({
          ...server,
          tools: server.tools.filter((item) => toolIds.includes(item.id)),
        }))
        .filter((server) => server.tools.length > 0)
    : found;
  if (!servers.length && !failed) return null;
  return (
    <section
      aria-label={toolIds ? "工具与审批" : "连接器"}
      className="space-y-3"
    >
      <h3 className="font-medium">{toolIds ? "工具与审批" : "连接器"}</h3>
      {failed ? (
        <p role="alert" className="text-sm text-muted-foreground">
          配置暂不可用，请重试。
        </p>
      ) : null}
      {servers.map((server) => {
        const target = ["server", `${packageId}@official`, server.id];
        const approvalTarget = [...target, "approval"];
        const savingApproval = savingTarget(approvalTarget);
        const serverEnabled = packageEnabled && server.enabled;
        const overrides = new Map(Object.entries(server.toolApprovals));
        const mixed = [...overrides.values()].some(
          (mode) => mode !== server.approval,
        );
        return (
          <div key={server.id} className="rounded-md border">
            <div className="flex flex-wrap items-center justify-between gap-2 p-3">
              <span className="flex min-w-0 items-center gap-2 break-all text-sm font-medium">
                <Plug
                  className="size-4 shrink-0 text-muted-foreground"
                  aria-hidden="true"
                />
                {server.displayName ?? server.id}
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <ApprovalSelect
                  connector
                  label={`${server.id} 审批`}
                  value={mixed ? "mixed" : server.approval}
                  disabled={!packageEnabled || savingApproval}
                  change={(value) => save(approvalTarget, value)}
                />
                <Switch
                  aria-label={`启用 ${server.id}`}
                  checked={server.enabled}
                  disabled={!packageEnabled || savingTarget(target)}
                  onCheckedChange={(enabled) => save(target, enabled)}
                />
                {server.oauth ? (
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!packageEnabled}
                    onClick={() => {
                      void client
                        .authorizeServer(packageId, server.id)
                        .catch(() =>
                          toast.add({
                            title: "连接器授权未完成，请重试",
                            type: "error",
                          }),
                        );
                    }}
                  >
                    {server.authorization === "authorized"
                      ? "重新授权"
                      : "授权"}
                  </Button>
                ) : null}
              </div>
            </div>
            <div className="divide-y border-t bg-muted/25 pl-4 pr-3 sm:pl-8">
              {!server.tools.length ? (
                <p className="py-2 text-sm text-muted-foreground">
                  尚未发现工具
                </p>
              ) : null}
              {[true, false].map((readOnly) => {
                const tools = server.tools.filter(
                  (tool) => tool.readOnly === readOnly,
                );
                if (!tools.length) return null;
                const label = readOnly ? "只读工具" : "写入工具";
                return (
                  <Collapsible key={label}>
                    <CollapsibleTrigger className="group flex w-full items-center gap-1.5 rounded-sm py-2 text-left text-sm font-medium focus-visible:outline-2 focus-visible:outline-ring">
                      <ChevronRight
                        className="size-3.5 text-muted-foreground transition-transform group-data-[panel-open]:rotate-90"
                        aria-hidden="true"
                      />
                      {label}
                      <span className="text-xs font-normal text-muted-foreground">
                        （{tools.length}）
                      </span>
                    </CollapsibleTrigger>
                    <CollapsibleContent className="pb-2 pl-5">
                      <fieldset
                        aria-label={label}
                        disabled={!serverEnabled}
                        className="min-w-0 disabled:opacity-60"
                      >
                        <ul className="divide-y">
                          {tools.map((tool) => {
                            const toolTarget = [
                              "tool",
                              `${packageId}@official`,
                              server.id,
                              tool.id,
                            ];
                            return (
                              <li
                                key={tool.id}
                                className="flex flex-wrap items-center gap-x-2 gap-y-1 py-1.5"
                              >
                                <span
                                  className="min-w-0 flex-1 basis-40 break-all text-sm"
                                  title={tool.description}
                                >
                                  {tool.id}
                                </span>
                                <ApprovalSelect
                                  disabled={
                                    !serverEnabled ||
                                    savingApproval ||
                                    savingTarget([...toolTarget, "approval"])
                                  }
                                  label={`${tool.id} 审批`}
                                  value={(() => {
                                    const mode =
                                      overrides.get(tool.id) ?? server.approval;
                                    return mode === "writes"
                                      ? tool.readOnly
                                        ? "auto"
                                        : "prompt"
                                      : mode;
                                  })()}
                                  change={(value) =>
                                    save([...toolTarget, "approval"], value)
                                  }
                                />
                                <Switch
                                  aria-label={`启用 ${tool.id}`}
                                  checked={tool.enabled}
                                  disabled={
                                    !serverEnabled || savingTarget(toolTarget)
                                  }
                                  onCheckedChange={(enabled) =>
                                    save(toolTarget, enabled)
                                  }
                                />
                              </li>
                            );
                          })}
                        </ul>
                      </fieldset>
                    </CollapsibleContent>
                  </Collapsible>
                );
              })}
            </div>
          </div>
        );
      })}
    </section>
  );
}
