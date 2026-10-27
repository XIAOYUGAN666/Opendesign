"use client";

import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { newRequestId, type PluginHostClient } from "@/lib/plugins/client";
import type {
  PluginSkillsV1,
  PluginViewV2,
} from "@/lib/plugins/generated/host-contract.v3";

export function PluginSkillsPanel({
  plugin,
  client,
  nativeRuntime,
  onRefresh,
}: {
  readonly plugin: PluginViewV2;
  readonly client: PluginHostClient;
  readonly nativeRuntime: boolean;
  readonly onRefresh?: () => Promise<void>;
}) {
  const [loaded, setLoaded] = useState<{
    client: PluginHostClient;
    value: PluginSkillsV1;
  }>();
  const catalog = loaded?.client === client ? loaded.value : undefined;
  const [error, setError] = useState(false);
  const [pending, setPending] = useState(false);
  const [preview, setPreview] = useState<{
    id: string;
    markdown?: string;
    error?: boolean;
  }>();
  const generation = useRef(0);
  const previewRequest = useRef(0);
  useEffect(() => {
    const current = ++generation.current;
    previewRequest.current += 1;
    if (plugin.installationState !== "notInstalled") {
      void client
        .listSkills(plugin.packageId)
        .then((value) => {
          if (generation.current === current) {
            setLoaded({ client, value });
            setError(false);
            setPending(false);
            setPreview(undefined);
          }
        })
        .catch(() => {
          if (generation.current === current) setError(true);
        });
    }
    return () => {
      generation.current += 1;
    };
  }, [client, plugin.packageId, plugin.revision, plugin.installationState]);
  const open = (id: string) => {
    if (!catalog) return;
    const current = generation.current;
    const request = ++previewRequest.current;
    setPreview({ id });
    void client
      .readSkill({
        packageId: plugin.packageId,
        skillId: id,
        expectedRevision: catalog.revision,
      })
      .then((result) => {
        if (
          generation.current === current &&
          previewRequest.current === request
        )
          setPreview((previous) =>
            previous?.id === id ? { id, markdown: result.markdown } : previous,
          );
      })
      .catch(() => {
        if (
          generation.current === current &&
          previewRequest.current === request
        )
          setPreview((previous) =>
            previous?.id === id ? { id, error: true } : previous,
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
      if (generation.current === current) setLoaded({ client, value: updated });
      await onRefresh?.();
    } catch {
      if (generation.current === current) setError(true);
      await onRefresh?.().catch(() => undefined);
    } finally {
      if (generation.current === current) setPending(false);
    }
  };
  if (plugin.installationState === "notInstalled") return null;
  if (error && !catalog) return <p role="alert">无法读取插件技能。</p>;
  if (!catalog || catalog.skills.length === 0) return null;
  return (
    <section aria-label="技能" className="flex flex-col gap-3">
      <h3 className="font-medium">技能 ({catalog.skills.length})</h3>
      <Separator />
      {!plugin.enabled ? (
        <p className="text-sm text-muted-foreground">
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
              className="h-auto min-w-0 flex-1 justify-between whitespace-normal text-left"
              onClick={() => open(skill.skillId)}
            >
              <span className="flex min-w-0 flex-col">
                <span>{skill.skillId}</span>
                <span className="text-sm text-muted-foreground">
                  {skill.description}
                </span>
              </span>
              <ChevronRight aria-hidden="true" />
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
      <Dialog
        open={!!preview}
        onOpenChange={(open) => {
          if (!open) {
            previewRequest.current += 1;
            setPreview(undefined);
          }
        }}
      >
        <DialogContent className="max-h-[85vh] overflow-y-auto">
          <DialogTitle>{preview?.id}</DialogTitle>
          {preview?.error ? (
            <p role="alert">无法读取技能内容。</p>
          ) : preview?.markdown === undefined ? (
            <p role="status">正在读取技能内容…</p>
          ) : (
            <article className="prose prose-sm dark:prose-invert max-w-none break-words">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                skipHtml
                urlTransform={() => ""}
                components={{
                  img: () => null,
                  a: ({ children }) => <span>{children}</span>,
                }}
              >
                {preview.markdown.replace(
                  /^---\r?\n[\s\S]*?\r?\n---\r?\n/u,
                  "",
                )}
              </ReactMarkdown>
            </article>
          )}
        </DialogContent>
      </Dialog>
    </section>
  );
}
