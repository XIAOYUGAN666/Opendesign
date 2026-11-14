"use client";

import Link from "next/link";
import { Boxes, PlugIcon, SettingsIcon } from "lucide-react";
import type { ReactNode } from "react";
import { isPluginNativeRuntime } from "plugin-client";
import { SidebarTitle } from "@/components/chat/sidebar-title";
import {
  DropdownMenuCheckboxItem,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
} from "@/components/ui/dropdown-menu";
import { toast } from "@/components/ui/toast";
import { newRequestId } from "@/lib/plugins/client";
import { bundledSkillCatalogKey } from "@/lib/plugins/catalog-cache";
import type { PluginViewV3 } from "@/lib/plugins/view-types";
import { PluginIcon } from "./plugins/plugin-icon";
import { useOptionalPluginRuntime } from "./plugins/plugin-runtime-provider";

type Runtime = NonNullable<ReturnType<typeof useOptionalPluginRuntime>>;

function packageBusy(runtime: Runtime, packageId: string) {
  const operation = runtime.operations[packageId];
  return (
    !!runtime.quickActions[packageId] ||
    operation?.state === "queued" ||
    operation?.state === "running" ||
    (operation?.kind === "uninstall" && operation.state === "failed")
  );
}

function PackageToggle({
  name,
  icon = <Boxes aria-hidden="true" />,
  checked,
  disabled,
  onChange,
}: {
  name: string;
  icon?: ReactNode;
  checked: boolean;
  disabled: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <DropdownMenuCheckboxItem
      indicator="switch"
      className="h-8 data-disabled:pointer-events-auto"
      label={name}
      checked={checked}
      disabled={disabled}
      onCheckedChange={onChange}
      closeOnClick={false}
    >
      {icon}
      <SidebarTitle rowSelector='[role="menuitemcheckbox"]'>
        {name}
      </SidebarTitle>
    </DropdownMenuCheckboxItem>
  );
}

function MenuStatus({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="px-1.5 py-1 text-xs text-muted-foreground">
      {children}
    </p>
  );
}

function BundledSkills({
  runtime,
  plugin,
}: {
  runtime: Runtime;
  plugin: PluginViewV3;
}) {
  const { client, scope } = runtime;
  const { packageId, revision, displayName } = plugin;
  const { digest } = bundledSkillCatalogKey(scope, plugin);
  const snapshot = runtime.bundledSkills?.get(packageId);
  const catalog = snapshot?.catalog;
  const current = snapshot?.revision === revision && snapshot.digest === digest;
  if (current && snapshot.failed)
    return <MenuStatus>无法更新 {displayName} 的技能</MenuStatus>;
  if (!catalog) return <MenuStatus>正在读取 {displayName} 的技能…</MenuStatus>;
  return catalog.skills.map((skill) => (
    <PackageToggle
      key={skill.skillId}
      name={skill.description || skill.skillId}
      checked={skill.enabled}
      disabled={
        !current ||
        !plugin.enabled ||
        !isPluginNativeRuntime() ||
        packageBusy(runtime, packageId)
      }
      onChange={(enabled) => {
        void runtime
          .feedback("保存技能设置", () =>
            runtime.runQuickAction(
              packageId,
              async () => {
                const result = await client.setSkillEnabled({
                  packageId,
                  expectedRevision: catalog.revision,
                  skillId: skill.skillId,
                  requestId: newRequestId(),
                  enabled,
                });
                window.dispatchEvent(new Event("package-skills-changed"));
                return result;
              },
              (value) => ({ kind: "skillToggle", value }),
            ),
          )
          .catch(() => undefined);
      }}
    />
  ));
}

function PackageSubmenu({
  name,
  manage,
  href,
  icon,
  children,
}: {
  name: string;
  manage: string;
  href: string;
  icon: ReactNode;
  children: ReactNode;
}) {
  return (
    <DropdownMenuSub>
      <DropdownMenuSubTrigger>
        {icon}
        {name}
      </DropdownMenuSubTrigger>
      <DropdownMenuSubContent
        aria-label={name}
        className="flex w-64 min-w-0 max-w-[min(16rem,var(--available-width))] flex-col overflow-hidden"
      >
        <DropdownMenuGroup className="shrink-0">
          <DropdownMenuItem render={<Link href={href} />}>
            <SettingsIcon />
            {manage}
          </DropdownMenuItem>
        </DropdownMenuGroup>
        <DropdownMenuSeparator className="shrink-0" />
        <DropdownMenuGroup className="max-h-40 min-h-0 overflow-y-auto overscroll-contain">
          {children}
        </DropdownMenuGroup>
      </DropdownMenuSubContent>
    </DropdownMenuSub>
  );
}

export function ComposerPackageMenus() {
  const runtime = useOptionalPluginRuntime();
  const plugins =
    runtime?.state.phase === "ready"
      ? runtime.state.plugins.filter(
          (plugin) => plugin.installationState !== "notInstalled",
        )
      : [];

  return (
    <>
      <PackageSubmenu
        name="Skills"
        manage="管理 Skills"
        href="/plugins/skills"
        icon={<Boxes aria-hidden="true" />}
      >
        {runtime &&
          plugins.map((plugin) => (
            <BundledSkills
              key={`${runtime.scope}:${plugin.packageId}`}
              runtime={runtime}
              plugin={plugin}
            />
          ))}
        {runtime?.state.phase === "loading" ? (
          <MenuStatus>正在读取技能…</MenuStatus>
        ) : runtime?.state.phase === "failed" ? (
          <MenuStatus>部分技能无法读取</MenuStatus>
        ) : !plugins.length ? (
          <MenuStatus>暂无已安装的技能</MenuStatus>
        ) : null}
      </PackageSubmenu>
      <PackageSubmenu
        name="连接器"
        manage="管理连接器"
        href="/plugins"
        icon={<PlugIcon />}
      >
        {runtime &&
          plugins
            .filter((plugin) => runtime.client.hasServers(plugin.packageId))
            .map((plugin) => (
              <PackageToggle
                key={plugin.packageId}
                name={plugin.displayName}
                icon={<PluginIcon plugin={plugin} className="size-4" />}
                checked={plugin.enabled}
                disabled={
                  !isPluginNativeRuntime() ||
                  packageBusy(runtime, plugin.packageId)
                }
                onChange={(enabled) => {
                  void runtime
                    .feedback("保存连接器设置", () =>
                      runtime.runQuickAction(
                        plugin.packageId,
                        async () => {
                          const result = await runtime.client.setEnabled({
                            packageId: plugin.packageId,
                            expectedRevision: plugin.revision,
                            requestId: newRequestId(),
                            enabled,
                          });
                          window.dispatchEvent(
                            new Event("package-skills-changed"),
                          );
                          return result;
                        },
                        (value) => ({ kind: "pluginToggle", value }),
                      ),
                    )
                    .catch(() => undefined);
                }}
              />
            ))}
        {runtime?.state.phase === "loading" ? (
          <MenuStatus>正在读取连接器…</MenuStatus>
        ) : runtime?.state.phase === "failed" ? (
          <MenuStatus>无法读取连接器</MenuStatus>
        ) : !plugins.length ? (
          <MenuStatus>暂无已安装的连接器</MenuStatus>
        ) : null}
      </PackageSubmenu>
    </>
  );
}
