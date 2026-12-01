"use client";

import Link from "next/link";
import { Boxes, PlugIcon, SettingsIcon } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import { isPluginNativeRuntime } from "plugin-client";
import { SidebarTitle } from "@/features/chat/components/sidebar-title";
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
import { newRequestId } from "@/features/plugins/client";
import { bundledSkillCatalogKey } from "@/features/plugins/catalog-cache";
import type { PluginViewV3 } from "@/features/plugins/view-types";
import { PluginIcon } from "./plugins/plugin-icon";
import { useOptionalPluginRuntime } from "./plugins/plugin-runtime-provider";

type Runtime = NonNullable<ReturnType<typeof useOptionalPluginRuntime>>;

function packageBusy(runtime: Runtime, packageId: string) {
  const operation = runtime.operations[packageId];
  return (
    (operation?.kind !== "update" &&
      (operation?.state === "queued" || operation?.state === "running")) ||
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
  onChange: (checked: boolean) => Promise<void>;
}) {
  const saving = useRef(false);
  const [pending, setPending] = useState(false);
  return (
    <DropdownMenuCheckboxItem
      indicator="switch"
      className="h-8 data-disabled:pointer-events-auto"
      label={name}
      checked={checked}
      disabled={disabled || pending}
      onCheckedChange={(enabled) => {
        if (saving.current) return;
        saving.current = true;
        setPending(true);
        void onChange(enabled).finally(() => {
          saving.current = false;
          setPending(false);
        });
      }}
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
  const catalog = snapshot?.digest === digest ? snapshot?.catalog : undefined;
  const current = snapshot?.revision === revision && snapshot.digest === digest;
  if (!catalog && current && snapshot.failed)
    return <MenuStatus>无法更新 {displayName} 的技能</MenuStatus>;
  if (!catalog) return <MenuStatus>正在读取 {displayName} 的技能…</MenuStatus>;
  return catalog.skills.map((skill) => (
    <PackageToggle
      key={skill.skillId}
      name={skill.title || skill.description || skill.skillId}
      checked={skill.enabled}
      disabled={
        !plugin.enabled ||
        !isPluginNativeRuntime() ||
        packageBusy(runtime, packageId)
      }
      onChange={async (enabled) => {
        try {
          await client.setSkillEnabled({
            packageId,
            expectedRevision: catalog.revision,
            skillId: skill.skillId,
            requestId: newRequestId(),
            enabled,
          });
          window.dispatchEvent(new Event("package-skills-changed"));
          await runtime.refresh(packageId);
        } catch {
          toast.add({ title: "技能设置保存失败，请重试", type: "error" });
        }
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
  const connectors = plugins.flatMap((plugin) =>
    (plugin.servers ?? []).map((server) => ({ plugin, server })),
  );
  const skillPackages = plugins.filter((plugin) => plugin.hasSkills !== false);

  return (
    <>
      <PackageSubmenu
        name="技能"
        manage="管理技能"
        href="/plugins/skills"
        icon={<Boxes aria-hidden="true" />}
      >
        {runtime &&
          skillPackages.map((plugin) => (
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
        ) : !skillPackages.length ? (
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
          connectors.map(({ plugin, server }) => (
            <PackageToggle
              key={JSON.stringify([plugin.packageId, server.id])}
              name={
                plugin.servers?.length === 1
                  ? plugin.displayName
                  : `${plugin.displayName} · ${server.id}`
              }
              icon={
                <PluginIcon
                  plugin={plugin}
                  role="composerIcon"
                  className="size-4"
                />
              }
              checked={server.enabled}
              disabled={
                !isPluginNativeRuntime() ||
                !plugin.enabled ||
                packageBusy(runtime, plugin.packageId)
              }
              onChange={async (enabled) => {
                try {
                  await runtime.client.saveServerSetting(
                    plugin.packageId,
                    ["server", `${plugin.packageId}@official`, server.id],
                    enabled,
                  );
                  await runtime.refresh(plugin.packageId);
                } catch {
                  toast.add({
                    title: "连接器设置保存失败，请重试",
                    type: "error",
                  });
                }
              }}
            />
          ))}
        {runtime?.state.phase === "loading" ? (
          <MenuStatus>正在读取连接器…</MenuStatus>
        ) : runtime?.state.phase === "failed" ? (
          <MenuStatus>无法读取连接器</MenuStatus>
        ) : !connectors.length ? (
          <MenuStatus>暂无已安装的连接器</MenuStatus>
        ) : null}
      </PackageSubmenu>
    </>
  );
}
