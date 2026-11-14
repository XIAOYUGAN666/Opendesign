import type { PluginViewV3 } from "./view-types";

export type CatalogResourceKey = {
  scope: string;
  source: string;
  packageId: string | null;
  revision: number | null;
  digest: string | null;
  resource: "catalog" | "detail" | "skillContent" | "tools";
  identity: string;
};

export function bundledSkillCatalogKey(
  scope: string,
  plugin: Pick<
    PluginViewV3,
    "packageId" | "revision" | "presentation" | "pluginVersion"
  >,
): CatalogResourceKey {
  return {
    scope,
    source: "official",
    packageId: plugin.packageId,
    revision: plugin.revision,
    digest:
      plugin.presentation.interface?.presentationDigest ??
      plugin.pluginVersion ??
      null,
    resource: "detail",
    identity: "bundled-skills",
  };
}

type Snapshot = {
  key: CatalogResourceKey;
  value?: unknown;
  pending?: Promise<unknown>;
};
const identity = (key: CatalogResourceKey) =>
  JSON.stringify([
    key.scope,
    key.source,
    key.packageId,
    key.revision,
    key.digest,
    key.resource,
    key.identity,
  ]);

/** Validated, memory-only presentation snapshots. Never store credentials or commands. */
export function createCatalogCache() {
  const snapshots = new Map<string, Snapshot>();
  const capacity = 64;
  return {
    peek<T>(key: CatalogResourceKey): T | undefined {
      const id = identity(key);
      const entry = snapshots.get(id);
      if (entry) {
        snapshots.delete(id);
        snapshots.set(id, entry);
      }
      return entry?.value as T | undefined;
    },
    read<T>(key: CatalogResourceKey, load: () => Promise<T>): Promise<T> {
      const id = identity(key);
      let entry = snapshots.get(id);
      if (entry?.pending) return entry.pending as Promise<T>;
      entry ??= { key: { ...key } };
      snapshots.delete(id);
      snapshots.set(id, entry);
      while (snapshots.size > capacity)
        snapshots.delete(snapshots.keys().next().value!);
      const current = entry;
      const pending = Promise.resolve()
        .then(load)
        .then(
          (value) => {
            if (snapshots.get(id) === current) {
              current.value = value;
              current.pending = undefined;
            }
            return value;
          },
          (error: unknown) => {
            if (snapshots.get(id) === current) {
              current.pending = undefined;
              if (current.value === undefined) snapshots.delete(id);
            }
            throw error;
          },
        );
      current.pending = pending;
      return pending;
    },
    invalidate(predicate: (key: CatalogResourceKey) => boolean): void {
      for (const [id, entry] of snapshots)
        if (predicate(entry.key)) snapshots.delete(id);
    },
    clear(): void {
      snapshots.clear();
    },
  };
}
