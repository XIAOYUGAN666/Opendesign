"use client";

import { Bot } from "lucide-react";
import { useEffect, useState } from "react";
import { SkillPreviewDialog } from "@/features/plugins/components/skills/skill-preview-dialog";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import type { PluginClient } from "@/features/plugins/client";
import type { components } from "@/features/plugins/generated/agent-contract";

type View = components["schemas"]["PluginSubagentsView"];
type Detail = components["schemas"]["PluginSubagentDetail"];
type Summary = View["roles"][number];

export function PluginSubagentsPanel({
  packageId,
  packageEnabled,
  client,
  revision,
  nativeRuntime,
}: {
  readonly packageId: string;
  readonly packageEnabled: boolean;
  readonly client: PluginClient;
  readonly revision: number;
  readonly nativeRuntime: boolean;
}) {
  const [view, setView] = useState<View>();
  const [selected, setSelected] = useState<string>();
  const [detail, setDetail] = useState<Detail>();
  const [listError, setListError] = useState(false);
  const [detailError, setDetailError] = useState(false);
  const [saveError, setSaveError] = useState(false);
  const [saving, setSaving] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const listSubagents = client.listSubagents;
  const readSubagent = client.readSubagent;
  const setSubagentEnabled = client.setSubagentEnabled;

  useEffect(() => {
    if (!listSubagents) return;
    const request = new AbortController();
    void listSubagents(packageId, request.signal).then(
      (value) => {
        if (request.signal.aborted) return;
        setListError(false);
        setView((old) =>
          old && old.configurationVersion > value.configurationVersion
            ? old
            : value,
        );
      },
      () => {
        if (!request.signal.aborted) setListError(true);
      },
    );
    return () => request.abort();
  }, [listSubagents, packageId, revision, refresh]);

  useEffect(() => {
    if (!selected || !readSubagent) return;
    const request = new AbortController();
    void readSubagent(packageId, selected, request.signal).then(
      (value) => {
        if (!request.signal.aborted && value.name === selected)
          setDetail(value);
      },
      () => {
        if (!request.signal.aborted) setDetailError(true);
      },
    );
    return () => request.abort();
  }, [packageId, readSubagent, selected]);

  async function change(name: string, enabled: boolean) {
    if (
      !setSubagentEnabled ||
      saving ||
      !packageEnabled ||
      !view?.packageEnabled
    )
      return;
    setSaving(true);
    setSaveError(false);
    try {
      const result = await setSubagentEnabled(packageId, name, enabled);
      setView((old) =>
        old && old.configurationVersion <= result.revision
          ? {
              ...old,
              configurationVersion: result.revision,
              roles: old.roles.map((role) =>
                role.name === name
                  ? { ...role, enabled: result.enabled }
                  : role,
              ),
            }
          : old,
      );
    } catch {
      setSaveError(true);
      setRefresh((value) => value + 1);
    } finally {
      setSaving(false);
    }
  }

  if (listError && !view) {
    return <p role="alert">无法读取子智能体。</p>;
  }
  if (!view?.roles.length) return null;
  const current = view.roles.find((role) => role.name === selected);
  const preview = detail?.name === current?.name ? detail : undefined;
  const toggle = (role: Summary) => (
    <Switch
      aria-label={`启用子智能体 ${role.name}`}
      checked={role.enabled}
      disabled={
        !nativeRuntime ||
        !packageEnabled ||
        !view.packageEnabled ||
        saving ||
        !setSubagentEnabled
      }
      onCheckedChange={(enabled) => void change(role.name, enabled)}
    />
  );
  return (
    <section aria-label="子智能体" className="flex flex-col gap-3">
      <h3 className="font-medium">子智能体 ({view.roles.length})</h3>
      <Separator />
      {saveError || listError ? (
        <p role="alert">子智能体操作未完成，请重试。</p>
      ) : null}
      <ul className="divide-y">
        {view.roles.map((role) => (
          <li key={role.name} className="flex items-center gap-4 py-3">
            <Button
              aria-label={`查看子智能体 ${role.name}`}
              variant="ghost"
              className="h-auto min-w-0 flex-1 shrink justify-start whitespace-normal text-left"
              onClick={() => {
                setDetailError(false);
                setSelected(role.name);
              }}
            >
              <Bot
                aria-hidden="true"
                className="mr-3 size-9 shrink-0 rounded-[var(--ds-radius-small)] bg-muted p-2"
              />
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="truncate">{role.name}</span>
                <span className="truncate text-body text-muted-foreground">
                  {role.description}
                </span>
              </span>
            </Button>
            {toggle(role)}
          </li>
        ))}
      </ul>
      <SkillPreviewDialog
        open={current !== undefined}
        onOpenChange={(open) => {
          if (!open) {
            setSelected(undefined);
            setDetail(undefined);
          }
        }}
        title={current?.name ?? ""}
        name={current?.name ?? ""}
        description={current?.description}
        icon={Bot}
        resourceName="子智能体"
        markdown={preview?.instructions}
        error={detailError}
        controlError={saveError}
        control={current && toggle(current)}
        additionalDetails={
          preview && (
            <>
              <dt className="text-muted-foreground">模型</dt>
              <dd>
                {preview.model === "inherit" ? "继承主智能体" : preview.model}
              </dd>
              {preview.reasoningEffort && (
                <>
                  <dt className="text-muted-foreground">推理强度</dt>
                  <dd>{preview.reasoningEffort}</dd>
                </>
              )}
              <dt className="text-muted-foreground">工具</dt>
              <dd className="min-w-0 break-words">
                {preview.tools
                  .map(({ server, name }) => `${server}/${name}`)
                  .join("、") || "无"}
              </dd>
            </>
          )
        }
      />
    </section>
  );
}
