"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useOptionalPluginRuntime } from "./plugin-runtime-provider";
import { Skeleton } from "@/components/ui/skeleton";
import { toast } from "@/components/ui/toast";
import { FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SkillPreviewDialog } from "@/components/plugins/skills/skill-preview-dialog";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { newRequestId, type PluginHostClient } from "@/lib/plugins/client";
import type {
  PluginSkillsV1,
  PluginViewV3,
} from "@/lib/plugins/generated/host-contract.v3";

export function PluginSkillsPanel({
  plugin,
  client,
  nativeRuntime,
  onRefresh,
}: {
  readonly plugin: PluginViewV3;
  readonly client: PluginHostClient;
  readonly nativeRuntime: boolean;
  readonly onRefresh?: () => Promise<void>;
}) {
  const runtimeValue = useOptionalPluginRuntime();
  const runtime = runtimeValue?.client === client ? runtimeValue : null;
  const sharedCache = runtime?.cache;
  const catalogKey = useMemo(
    () => ({
      scope: runtime?.scope ?? "standalone",
      source: "official",
      packageId: plugin.packageId,
      revision: plugin.revision,
      digest:
        plugin.presentation.interface?.presentationDigest ??
        plugin.pluginVersion ??
        null,
      resource: "detail" as const,
      identity: "bundled-skills",
    }),
    [
      runtime?.scope,
      plugin.packageId,
      plugin.revision,
      plugin.presentation.interface?.presentationDigest,
      plugin.pluginVersion,
    ],
  );
  const cachedCatalog = sharedCache?.peek<PluginSkillsV1>(catalogKey);
  const [loaded, setLoaded] = useState<
    | {
        client: PluginHostClient;
        value: PluginSkillsV1;
        viewRevision: number;
      }
    | undefined
  >(() =>
    cachedCatalog
      ? { client, value: cachedCatalog, viewRevision: plugin.revision }
      : undefined,
  );
  const catalog =
    loaded?.client === client &&
    loaded.viewRevision === plugin.revision &&
    loaded.value.packageId === plugin.packageId
      ? loaded.value
      : cachedCatalog;
  const [error, setError] = useState(false);
  const [pending, setPending] = useState(false);
  const [preview, setPreview] = useState<{
    id: string;
    packageId: string;
    viewRevision: number;
    markdown?: string;
    error?: boolean;
  }>();
  const generation = useRef(0);
  const previewRequest = useRef(0);
  useEffect(() => {
    const current = ++generation.current;
    previewRequest.current += 1;
    if (plugin.installationState !== "notInstalled") {
      const load = () => client.listSkills(plugin.packageId);
      void (sharedCache ? sharedCache.read(catalogKey, load) : load())
        .then((value) => {
          if (generation.current === current) {
            setLoaded({ client, value, viewRevision: plugin.revision });
            setError(false);
            setPending(false);
          }
        })
        .catch(() => {
          if (generation.current === current) setError(true);
        });
    }
    return () => {
      generation.current += 1;
    };
  }, [
    client,
    sharedCache,
    catalogKey,
    plugin.packageId,
    plugin.revision,
    plugin.installationState,
  ]);
  const activePreview =
    preview?.viewRevision === plugin.revision &&
    preview.packageId === plugin.packageId
      ? preview
      : undefined;
  const open = (id: string) => {
    if (!catalog) return;
    const current = generation.current;
    const request = ++previewRequest.current;
    const key = {
      scope: runtime?.scope ?? "standalone",
      source: "official",
      packageId: plugin.packageId,
      revision: catalog.revision,
      digest:
        plugin.presentation.interface?.presentationDigest ??
        plugin.pluginVersion ??
        null,
      resource: "skillContent" as const,
      identity: id,
    };
    setPreview({
      packageId: plugin.packageId,
      id,
      viewRevision: plugin.revision,
      markdown: runtime?.cache.peek<string>(key),
    });
    const load = async () =>
      (
        await client.readSkill({
          packageId: plugin.packageId,
          skillId: id,
          expectedRevision: catalog.revision,
        })
      ).markdown;
    void (runtime ? runtime.cache.read(key, load) : load())
      .then((result) => {
        if (
          generation.current === current &&
          previewRequest.current === request
        )
          setPreview((previous) =>
            previous?.id === id
              ? {
                  id,
                  packageId: plugin.packageId,
                  viewRevision: plugin.revision,
                  markdown: result,
                }
              : previous,
          );
      })
      .catch(() => {
        if (
          generation.current === current &&
          previewRequest.current === request
        )
          setPreview((previous) =>
            previous?.id === id
              ? {
                  id,
                  packageId: plugin.packageId,
                  viewRevision: plugin.revision,
                  error: true,
                }
              : previous,
          );
      });
  };
  const change = async (id: string, enabled: boolean) => {
    if (!catalog || pending) return;
    const current = generation.current;
    setPending(true);
    setError(false);
    try {
      await client.setSkillEnabled({
        packageId: plugin.packageId,
        skillId: id,
        expectedRevision: catalog.revision,
        requestId: newRequestId(),
        enabled,
      });
      const updated = await client.listSkills(plugin.packageId);
      if (generation.current === current)
        setLoaded({ client, value: updated, viewRevision: plugin.revision });
      await onRefresh?.();
      if (generation.current === current)
        toast.add({
          title: enabled ? "技能已启用" : "技能已停用",
          type: "success",
          timeout: 0,
          data: { autoDismiss: true },
        });
    } catch {
      if (generation.current === current) {
        setError(true);
        toast.add({
          title: "技能操作未完成，请重试",
          type: "error",
          timeout: 0,
        });
      }
      await onRefresh?.().catch(() => undefined);
    } finally {
      if (generation.current === current) setPending(false);
    }
  };
  if (plugin.installationState === "notInstalled") return null;
  if (error && !catalog) return <p role="alert">无法读取插件技能。</p>;
  if (!catalog)
    return (
      <section aria-label="技能" className="space-y-3">
        <h3>技能</h3>
        <Skeleton className="h-12 w-full" />
      </section>
    );
  if (catalog.skills.length === 0) return null;
  return (
    <section aria-label="技能" className="flex flex-col gap-3">
      <h3 className="font-medium">技能 ({catalog.skills.length})</h3>
      <Separator />
      {!plugin.enabled ? (
        <p className="text-body text-muted-foreground">
          插件已关闭，技能当前不可用；原有开关状态会保留。
        </p>
      ) : null}
      {error ? <p role="alert">技能操作失败，请刷新后重试。</p> : null}
      <ul className="divide-y">
        {catalog.skills.map((skill) => (
          <li key={skill.skillId} className="flex items-center gap-4 py-3">
            <Button
              aria-label={`查看技能 ${skill.skillId}`}
              variant="ghost"
              className="h-auto min-w-0 flex-1 shrink justify-start whitespace-normal text-left"
              onClick={() => open(skill.skillId)}
            >
              <FileText
                aria-hidden="true"
                className="mr-3 size-9 shrink-0 rounded-[var(--ds-radius-small)] bg-muted p-2"
              />
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="truncate">{skill.skillId}</span>
                <span className="truncate text-body text-muted-foreground">
                  {skill.description}
                </span>
              </span>
            </Button>
            <Switch
              aria-label={`启用技能 ${skill.skillId}`}
              checked={skill.enabled}
              disabled={!nativeRuntime || !plugin.enabled || pending}
              onCheckedChange={(enabled) => void change(skill.skillId, enabled)}
            />
          </li>
        ))}
      </ul>
      <SkillPreviewDialog
        open={!!activePreview}
        onOpenChange={(open) => {
          if (!open) {
            previewRequest.current += 1;
            setPreview(undefined);
          }
        }}
        title={activePreview?.id ?? ""}
        name={activePreview?.id ?? ""}
        description={
          catalog.skills.find((skill) => skill.skillId === activePreview?.id)
            ?.description
        }
        markdown={activePreview?.markdown}
        error={activePreview?.error}
        controlError={error}
        control={
          activePreview &&
          catalog.skills.find((skill) => skill.skillId === activePreview.id) ? (
            <Switch
              aria-label={`启用技能 ${activePreview.id}`}
              checked={
                catalog.skills.find(
                  (skill) => skill.skillId === activePreview.id,
                )?.enabled ?? false
              }
              disabled={!nativeRuntime || !plugin.enabled || pending}
              onCheckedChange={(enabled) =>
                void change(activePreview.id, enabled)
              }
            />
          ) : undefined
        }
      />
    </section>
  );
}
