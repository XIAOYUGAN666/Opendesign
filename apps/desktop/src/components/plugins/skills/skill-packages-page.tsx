"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Boxes } from "lucide-react";
import { useAgentServerRuntime } from "@/components/MyAssistant";
import { CatalogHeader } from "@/components/plugins/catalog-header";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import {
  readInstalledPluginSkills,
  type InstalledSkill,
} from "@/lib/plugins/management-client";
import { SkillPreviewDialog } from "./skill-preview-dialog";
import { usePluginRuntime } from "../plugins/plugin-runtime-provider";

export function SkillPackagesPage() {
  const router = useRouter();
  const runtime = usePluginRuntime();
  const { state } = useAgentServerRuntime();
  const connection = state.phase === "ready" ? state.connection : undefined;
  const [search, setSearch] = useState("");
  const [items, setItems] = useState<InstalledSkill[]>([]);
  const [failed, setFailed] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [preview, setPreview] = useState<{
    skill: InstalledSkill;
    markdown?: string;
    error?: boolean;
  }>();
  useEffect(() => {
    if (!connection) return;
    let active = true;
    const load = () =>
      void readInstalledPluginSkills(connection).then(
        (skills) => {
          if (active) {
            setItems(skills);
            setFailed(false);
          }
        },
        () => {
          if (active) setFailed(true);
        },
      );
    load();
    window.addEventListener("package-skills-changed", load);
    return () => {
      active = false;
      window.removeEventListener("package-skills-changed", load);
    };
  }, [connection, runtime.state]);
  const visible = items.filter((item) =>
    `${item.title} ${item.description ?? ""}`
      .toLocaleLowerCase()
      .includes(search.trim().toLocaleLowerCase()),
  );
  return (
    <main className="h-full overflow-y-auto p-6 lg:p-8">
      <div className="mx-auto max-w-6xl space-y-6">
        <CatalogHeader
          kind="skill"
          view="installed"
          search={search}
          category={null}
          onSearch={setSearch}
          onCategoryChange={() => undefined}
          onViewChange={(view) => {
            if (view === "discover") router.push("/plugins?view=discover");
          }}
          onKindChange={(kind) => {
            if (kind === "plugin") router.push("/plugins");
          }}
          refreshing={refreshing}
          onRefresh={() => {
            if (!connection) return;
            setRefreshing(true);
            void readInstalledPluginSkills(connection)
              .then(
                (skills) => {
                  setItems(skills);
                  setFailed(false);
                },
                () => setFailed(true),
              )
              .finally(() => setRefreshing(false));
          }}
        />
        {failed ? <p role="alert">技能目录暂不可用。</p> : null}
        <ul aria-label="已安装技能" className="space-y-1">
          {visible.map((skill) => (
            <li
              key={skill.id}
              className="flex items-center gap-2 rounded-md border px-3 py-2"
            >
              <Boxes className="size-4 shrink-0" aria-hidden="true" />
              <Button
                variant="ghost"
                className="min-w-0 flex-1 justify-start truncate"
                onClick={() => {
                  setPreview({ skill });
                  void runtime.client
                    .readSkill({
                      packageId: skill.pluginId.split("@")[0],
                      skillId: skill.id,
                      expectedRevision: 0,
                    })
                    .then(
                      (result) =>
                        setPreview((current) =>
                          current?.skill.id === skill.id
                            ? { skill, markdown: result.markdown }
                            : current,
                        ),
                      () =>
                        setPreview((current) =>
                          current?.skill.id === skill.id
                            ? { skill, error: true }
                            : current,
                        ),
                    );
                }}
              >
                {skill.title}
              </Button>
              <Switch
                aria-label={`启用 ${skill.title}`}
                checked={skill.enabled}
                disabled={!skill.packageEnabled}
                onCheckedChange={(enabled) => {
                  const packageId = skill.pluginId.split("@")[0];
                  void runtime.client
                    .setSkillEnabled({
                      packageId,
                      skillId: skill.id,
                      enabled,
                      expectedRevision: 0,
                      requestId: crypto.randomUUID(),
                    })
                    .then(() => {
                      setItems((current) =>
                        current.map((item) =>
                          item.id === skill.id ? { ...item, enabled } : item,
                        ),
                      );
                      window.dispatchEvent(new Event("package-skills-changed"));
                    })
                    .catch(() => setFailed(true));
                }}
              />
            </li>
          ))}
        </ul>
        {preview ? (
          <SkillPreviewDialog
            open
            onOpenChange={(open) => {
              if (!open) setPreview(undefined);
            }}
            title={preview.skill.title}
            name={preview.skill.title}
            description={preview.skill.description}
            markdown={preview.markdown}
            error={preview.error}
          />
        ) : null}
      </div>
    </main>
  );
}
