export type CatalogResourceKey = {
  scope: string;
  source: string;
  packageId: string | null;
  revision: number | null;
  digest: string | null;
  resource: "catalog" | "detail" | "skillContent" | "tools";
  identity: string;
};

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
  return {
    peek<T>(key: CatalogResourceKey): T | undefined {
      return snapshots.get(identity(key))?.value as T | undefined;
    },
    read<T>(key: CatalogResourceKey, load: () => Promise<T>): Promise<T> {
      const id = identity(key);
      let entry = snapshots.get(id);
      if (entry?.pending) return entry.pending as Promise<T>;
      entry ??= { key: { ...key } };
      snapshots.set(id, entry);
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
