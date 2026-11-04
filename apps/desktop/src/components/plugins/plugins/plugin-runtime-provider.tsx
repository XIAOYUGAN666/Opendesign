"use client";
import {
  createContext,
  useContext,
  useMemo,
  useCallback,
  useRef,
  useEffect,
  type ReactNode,
} from "react";
import { usePluginLifecycle } from "@/hooks/use-plugin-lifecycle";
import { createLocalPackagesClient } from "@/lib/plugins/local-packages";
import { createPackageE2EClient } from "@/lib/plugins/package-e2e-client";
import { createCatalogCache } from "@/lib/plugins/catalog-cache";
import { newRequestId } from "@/lib/plugins/client";
import { toast } from "@/components/ui/toast";

function useCatalogRuntime() {
  const localClient = useMemo(
    () =>
      process.env.NODE_ENV !== "production" &&
      process.env.NEXT_PUBLIC_SKILL_E2E_FIXTURE === "1"
        ? createPackageE2EClient()
        : createLocalPackagesClient(),
    [],
  );
  const runtime = usePluginLifecycle(undefined, localClient);
  const uploadIntent = useRef(false);
  const requestSkillUpload = useCallback(() => {
    uploadIntent.current = true;
  }, []);
  const takeSkillUpload = useCallback(() => {
    const pending = uploadIntent.current;
    uploadIntent.current = false;
    return pending;
  }, []);
  // Cache identity must reset when either owning client changes.
  const cache = useMemo(
    () => createCatalogCache(),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [runtime.client, localClient],
  );
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const scope = useMemo(() => newRequestId(), [runtime.client, localClient]);
  const observed = useRef(
    new Map<string, { revision: number; state: string }>(),
  );
  const revisions = useRef(new Map<string, number>());
  useEffect(() => {
    const views = [
      ...(runtime.state.phase === "ready" ? runtime.state.plugins : []),
      ...runtime.skillPackages,
    ];
    for (const view of views) {
      if (
        revisions.current.has(view.packageId) &&
        revisions.current.get(view.packageId) !== view.revision
      )
        cache.invalidate(
          (key) =>
            key.packageId === view.packageId || key.resource === "catalog",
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
        operation.kind === "update"
          ? "更新"
          : operation.kind === "uninstall"
            ? "卸载"
            : "安装";
      if (pending && !previous)
        toast.add({
          id: operation.operationId,
          title: `${label}中…`,
          type: "loading",
          timeout: 0,
        });
      else if (!pending && previous) {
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
          timeout: 0,
          data: { autoDismiss: operation.state === "succeeded" },
        });
        cache.invalidate(
          (key) =>
            key.packageId === operation.packageId || key.resource === "catalog",
        );
      }
    }
  }, [runtime.state, runtime.skillPackages, runtime.operations, cache]);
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
            timeout: 0,
            data: { autoDismiss: true },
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
    localClient,
    cache,
    scope,
    feedback,
    requestSkillUpload,
    takeSkillUpload,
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
