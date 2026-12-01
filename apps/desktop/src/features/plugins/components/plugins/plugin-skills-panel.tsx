"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useOptionalPluginRuntime } from "./plugin-runtime-provider";
import { Skeleton } from "@/components/ui/skeleton";
import { toast } from "@/components/ui/toast";
import { FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SkillPreviewDialog } from "@/features/plugins/components/skills/skill-preview-dialog";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { newRequestId, type PluginClient } from "@/features/plugins/client";
import type {
  PluginSkillsV1,
  PluginViewV3,
} from "@/features/plugins/view-types";

export function PluginSkillsPanel({
  plugin,
  client,
  nativeRuntime,
  onRefresh,
}: {
  readonly plugin: PluginViewV3;
  readonly client: PluginClient;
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
        client: PluginClient;
        value: PluginSkillsV1;
        digest: string | null;
      }
    | undefined
  >(() =>
    cachedCatalog
      ? { client, value: cachedCatalog, digest: catalogKey.digest }
      : undefined,
  );
  const catalog =
    loaded?.client === client &&
    loaded.digest === catalogKey.digest &&
    loaded.value.packageId === plugin.packageId
      ? loaded.value
      : cachedCatalog;
  const [error, setError] = useState(false);
  const pending = useRef(new Set<string>());
  const [saving, setSaving] = useState<ReadonlySet<string>>(() => new Set());
  const [preview, setPreview] = useState<{
    id: string;
    packageId: string;
    digest: string | null;
    markdown?: string;
    error?: boolean;
  }>();
  const generation = useRef(0);
  const previewRequest = useRef(0);
  useEffect(() => {
    const current = ++generation.current;
    if (plugin.installationState !== "notInstalled") {
      const load = () => client.listSkills(plugin.packageId);
      void (sharedCache ? sharedCache.read(catalogKey, load) : load())
        .then((value) => {
          if (generation.current === current) {
            setLoaded((previous) =>
              previous?.client === client &&
              previous.digest === catalogKey.digest &&
              previous.value.revision > value.revision
                ? previous
                : { client, value, digest: catalogKey.digest },
            );
            setError(false);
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
    preview?.digest === catalogKey.digest &&
    preview.packageId === plugin.packageId
      ? preview
      : undefined;
  const open = (id: string) => {
    if (!catalog) return;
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
      digest: catalogKey.digest,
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
        if (previewRequest.current === request)
          setPreview((previous) =>
            previous?.id === id
              ? {
                  id,
                  packageId: plugin.packageId,
                  digest: catalogKey.digest,
                  markdown: result,
                }
              : previous,
          );
      })
      .catch(() => {
        if (previewRequest.current === request)
          setPreview((previous) =>
            previous?.id === id
              ? {
                  id,
                  packageId: plugin.packageId,
                  digest: catalogKey.digest,
                  error: true,
                }
              : previous,
          );
      });
  };
  const change = async (id: string, enabled: boolean) => {
    if (!catalog || pending.current.has(id)) return;
    pending.current.add(id);
    setSaving(new Set(pending.current));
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
      setLoaded((previous) =>
        previous && previous.value.revision > updated.revision
          ? previous
          : { client, value: updated, digest: catalogKey.digest },
      );
      await onRefresh?.();
      toast.add({
        title: enabled ? "技能已启用" : "技能已停用",
        type: "success",
        timeout: undefined,
      });
    } catch {
      toast.add({
        title: "技能操作未完成，请重试",
        type: "error",
        timeout: 0,
      });
      await onRefresh?.().catch(() => undefined);
    } finally {
      pending.current.delete(id);
      setSaving(new Set(pending.current));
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
  const previewSkill = catalog.skills.find(
    (skill) => skill.skillId === activePreview?.id,
  );
  const previewName = previewSkill?.title || previewSkill?.skillId || "";
  return (
    <section aria-label="技能" className="flex flex-col gap-3">
      <h3 className="font-medium">技能 ({catalog.skills.length})</h3>
      <Separator />
      <ul
        className="divide-y"
        aria-label={
          !plugin.enabled ? "插件已关闭，原有开关状态会保留" : undefined
        }
      >
        {catalog.skills.map((skill) => (
          <li key={skill.skillId} className="flex items-center gap-4 py-3">
            <Button
              aria-label={`查看技能 ${skill.title || skill.skillId}`}
              variant="ghost"
              className="h-auto min-w-0 flex-1 shrink justify-start whitespace-normal text-left"
              onClick={() => open(skill.skillId)}
            >
              <FileText
                aria-hidden="true"
                className="mr-3 size-9 shrink-0 rounded-[var(--ds-radius-small)] bg-muted p-2"
              />
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="truncate">{skill.title || skill.skillId}</span>
                {skill.description ? (
                  <span className="truncate text-body text-muted-foreground">
                    {skill.description}
                  </span>
                ) : null}
              </span>
            </Button>
            <Switch
              aria-label={`启用技能 ${skill.title || skill.skillId}`}
              checked={skill.enabled}
              disabled={
                !nativeRuntime || !plugin.enabled || saving.has(skill.skillId)
              }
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
        title={previewName}
        name={previewName}
        description={previewSkill?.description}
        markdown={activePreview?.markdown}
        error={activePreview?.error}
        controlError={error}
        control={
          previewSkill ? (
            <Switch
              aria-label={`启用技能 ${previewName}`}
              checked={previewSkill.enabled}
              disabled={
                !nativeRuntime ||
                !plugin.enabled ||
                saving.has(previewSkill.skillId)
              }
              onCheckedChange={(enabled) =>
                void change(previewSkill.skillId, enabled)
              }
            />
          ) : undefined
        }
      />
    </section>
  );
}
