"use client";

import { useEffect, useRef, useState } from "react";
import { useTheme } from "next-themes";
import { Box, Boxes } from "lucide-react";
import { cn } from "@/lib/utils";
import type { PluginClient } from "@/features/plugins/client";
import type { PluginViewV3 } from "@/features/plugins/view-types";
import { useOptionalPluginRuntime } from "./plugin-runtime-provider";

// Per-client cache: a new native connection cannot reuse a previous client's bytes.
const caches = new WeakMap<PluginClient, Map<string, Promise<string>>>();
export function PluginIcon({
  plugin,
  role = "logo",
  className,
}: {
  plugin?: PluginViewV3 | undefined;
  role?: "logo" | "composerIcon";
  className?: string | undefined;
}) {
  const runtime = useOptionalPluginRuntime();
  const { resolvedTheme } = useTheme();
  const root = useRef<HTMLSpanElement>(null);
  const [visible, setVisible] = useState(
    () =>
      typeof window !== "undefined" &&
      typeof IntersectionObserver === "undefined",
  );
  const [loaded, setLoaded] = useState<{ key: string; uri: string }>();
  const [failed, setFailed] = useState<string>();
  const skill = plugin?.catalogKind === "skill";
  const ui = skill ? undefined : plugin?.presentation.interface;
  const asset =
    (resolvedTheme === "dark" ? ui?.assets[`${role}Dark`] : undefined) ??
    ui?.assets[role] ??
    (role === "composerIcon"
      ? ((resolvedTheme === "dark" ? ui?.assets.logoDark : undefined) ??
        ui?.assets.logo)
      : undefined);
  const key =
    plugin && ui && asset
      ? `${plugin.packageId}:${ui.presentationDigest}:${asset.assetId}:${asset.sha256}`
      : "";
  const client = runtime?.client;
  useEffect(() => {
    const element = root.current;
    if (!element) return;
    if (typeof IntersectionObserver === "undefined") {
      return;
    }
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        setVisible(true);
        observer.disconnect();
      }
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    if (!visible || !client || !plugin || !ui || !asset) return;
    let current = true;
    let cache = caches.get(client);
    if (!cache) {
      cache = new Map();
      caches.set(client, cache);
    }
    let pending = cache.get(key);
    if (!pending) {
      pending = client
        .readAsset({
          packageId: plugin.packageId,
          presentationDigest: ui.presentationDigest,
          assetId: asset.assetId,
        })
        .then((result) => result.dataUri);
      if (cache.size >= 64) cache.delete(cache.keys().next().value!);
      cache.set(key, pending);
    }
    void pending.then(
      (uri) => {
        if (current) setLoaded({ key, uri });
      },
      (error: unknown) => {
        cache?.delete(key);
        if (
          current &&
          error &&
          typeof error === "object" &&
          "category" in error &&
          error.category === "revisionConflict"
        )
          void runtime?.refresh(plugin.packageId);
      },
    );
    return () => {
      current = false;
    };
  }, [visible, client, plugin, ui, asset, key, runtime]);
  return (
    <span
      ref={root}
      className={cn(
        "inline-flex size-5 shrink-0 items-center justify-center",
        className,
      )}
      aria-hidden="true"
    >
      {loaded?.key === key && failed !== key ? (
        // The only source accepted here is validated native PNG data, never a file or network URL.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={loaded.uri}
          alt=""
          className="size-full object-contain"
          onError={() => setFailed(key)}
        />
      ) : skill ? (
        <Boxes className="size-full" />
      ) : (
        <Box className="size-full" />
      )}
    </span>
  );
}

export function PluginReferenceIcon({
  id,
  className,
}: {
  id?: string;
  className?: string;
}) {
  const runtime = useOptionalPluginRuntime();
  const plugin =
    runtime?.state.phase === "ready"
      ? runtime.state.plugins.find((p) => p.packageId === id)
      : undefined;
  return (
    <PluginIcon plugin={plugin} role="composerIcon" className={className} />
  );
}
