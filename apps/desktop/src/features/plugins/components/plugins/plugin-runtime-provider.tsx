"use client";
import {
  createContext,
  useContext,
  useMemo,
  useRef,
  useEffect,
  useEffectEvent,
  useState,
  type ReactNode,
} from "react";
import { usePluginLifecycle } from "@/features/plugins/hooks/use-plugin-lifecycle";
import {
  bundledSkillCatalogKey,
  createCatalogCache,
} from "@/features/plugins/catalog-cache";
import { newRequestId } from "@/features/plugins/client";
import type { PluginSkillsV1 } from "@/features/plugins/view-types";
import { toast } from "@/components/ui/toast";

type SkillCatalogSnapshot = {
  revision: number;
  digest: string | null;
  catalog?: PluginSkillsV1;
  failed?: boolean;
};

function useCatalogRuntime() {
  const runtime = usePluginLifecycle();
  const cache = useMemo(
    () => createCatalogCache(),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [runtime.client],
  );
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const scope = useMemo(() => newRequestId(), [runtime.client]);
  const observed = useRef(
    new Map<string, { revision: number; state: string }>(),
  );
  const revisions = useRef(new Map<string, number>());
  const [bundledSkills, setBundledSkills] = useState<{
    scope: string;
    byPackage: ReadonlyMap<string, SkillCatalogSnapshot>;
  }>();
  const currentBundledSkills =
    bundledSkills?.scope === scope ? bundledSkills.byPackage : undefined;
  const readBundledSkills = useEffectEvent(() => currentBundledSkills);
  useEffect(() => {
    const views = [
      ...(runtime.state.phase === "ready" ? runtime.state.plugins : []),
    ];
    for (const view of views) {
      if (
        revisions.current.has(view.packageId) &&
        revisions.current.get(view.packageId) !== view.revision
      )
        cache.invalidate(
          (key) =>
            (key.packageId === view.packageId &&
              key.revision !== view.revision) ||
            key.resource === "catalog",
        );
      revisions.current.set(view.packageId, view.revision);
    }
    for (const operation of Object.values(runtime.operations)) {
      if (!operation) continue;
      const previous = observed.current.get(operation.operationId);
      if (previous && previous.revision >= operation.revision) continue;
      observed.current.set(operation.operationId, {
        revision: operation.revision,
        state: operation.state,
      });
      const pending =
        operation.state === "queued" || operation.state === "running";
      const label =
        operation.kind === "update" && !operation.versionSelected
          ? "更新"
          : operation.kind === "uninstall"
            ? "卸载"
            : operation.kind === "purge"
              ? "清理"
              : "安装";
      if (operation.kind === "uninstall" && pending && !previous)
        toast.add({
          id: operation.operationId,
          title: `${label}中…`,
          type: "loading",
          timeout: 0,
        });
      else if (!pending && previous) {
        if (operation.kind === "uninstall")
          toast.update(operation.operationId, {
            title:
              operation.state === "succeeded"
                ? `${label}完成`
                : operation.state === "cancelled"
                  ? `已取消${label}`
                  : `${label}未完成，请重试或检查状态`,
            type:
              operation.state === "failed"
                ? "error"
                : operation.state === "cancelled"
                  ? "info"
                  : "success",
            timeout: operation.state === "succeeded" ? undefined : 0,
          });
        else if (
          (previous.state === "queued" || previous.state === "running") &&
          (operation.state === "succeeded" || operation.discarded)
        )
          toast.add({
            id: `plugin-result-${operation.operationId}`,
            title: operation.discarded ? "已退出安装" : `${label}完成`,
            type: operation.discarded ? "info" : "success",
          });
        cache.invalidate(
          (key) =>
            (key.packageId === operation.packageId &&
              key.identity !== "bundled-skills") ||
            key.resource === "catalog",
        );
      }
    }
  }, [runtime.state, runtime.operations, cache]);
  const { client, state } = runtime;
  useEffect(() => {
    if (state.phase !== "ready") return;
    let active = true;
    const installed = state.plugins.filter(
      (plugin) =>
        plugin.installationState !== "notInstalled" &&
        plugin.hasSkills !== false,
    );
    const installedIds = new Set(installed.map((plugin) => plugin.packageId));
    const previous = readBundledSkills();
    if (previous && [...previous.keys()].some((id) => !installedIds.has(id)))
      queueMicrotask(() => {
        if (active)
          setBundledSkills((current) =>
            current?.scope === scope
              ? {
                  scope,
                  byPackage: new Map(
                    [...current.byPackage].filter(([id]) =>
                      installedIds.has(id),
                    ),
                  ),
                }
              : current,
          );
      });
    for (const plugin of installed) {
      const { packageId, revision } = plugin;
      const key = bundledSkillCatalogKey(scope, plugin);
      const snapshot = previous?.get(packageId);
      if (snapshot?.revision === revision && snapshot.digest === key.digest)
        continue;
      const publish = (result: SkillCatalogSnapshot) => {
        if (!active) return;
        setBundledSkills((current) => {
          const next = new Map(
            current?.scope === scope ? current.byPackage : undefined,
          );
          next.set(packageId, result);
          return { scope, byPackage: next };
        });
      };
      const cached = cache.peek<PluginSkillsV1>(key);
      const request = cached
        ? Promise.resolve(cached)
        : cache.read(key, () => client.listSkills(packageId));
      void request.then(
        (catalog) => publish({ revision, digest: key.digest, catalog }),
        () =>
          publish({
            revision,
            digest: key.digest,
            catalog:
              snapshot?.digest === key.digest ? snapshot?.catalog : undefined,
            failed: true,
          }),
      );
    }
    return () => {
      active = false;
    };
  }, [cache, client, scope, state]);
  const feedback = useMemo(
    () =>
      async <T,>(label: string, action: () => Promise<T>): Promise<T> => {
        const id = `catalog-${newRequestId()}`;
        toast.add({ id, title: `${label}中…`, type: "loading", timeout: 0 });
        try {
          const result = await action();
          toast.update(id, {
            title: `${label}成功`,
            type: "success",
            timeout: undefined,
          });
          return result;
        } catch (error) {
          toast.update(id, {
            title: `${label}未完成，请检查状态`,
            type: "error",
            timeout: 0,
          });
          throw error;
        }
      },
    [],
  );
  return {
    ...runtime,
    cache,
    scope,
    bundledSkills: currentBundledSkills,
    feedback,
  };
}
type PluginRuntimeValue = ReturnType<typeof useCatalogRuntime>;
const PluginRuntimeContext = createContext<PluginRuntimeValue | null>(null);
export function useOptionalPluginRuntime() {
  return useContext(PluginRuntimeContext);
}
export function PluginRuntimeProvider({ children }: { children: ReactNode }) {
  const runtime = useCatalogRuntime();
  return (
    <PluginRuntimeContext.Provider value={runtime}>
      {children}
    </PluginRuntimeContext.Provider>
  );
}
export function usePluginRuntime() {
  const runtime = useOptionalPluginRuntime();
  if (!runtime)
    throw new Error(
      "usePluginRuntime must be used inside PluginRuntimeProvider",
    );
  return runtime;
}
