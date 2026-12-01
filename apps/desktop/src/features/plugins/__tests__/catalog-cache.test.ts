import {
  createCatalogCache,
  type CatalogResourceKey,
} from "@/features/plugins/catalog-cache";
const key: CatalogResourceKey = {
  scope: "host-1",
  source: "official",
  packageId: "one",
  revision: 1,
  digest: "one",
  resource: "detail",
  identity: "one",
};
it("deduplicates_concurrent_reads", async () => {
  const cache = createCatalogCache();
  let finish!: (value: string) => void;
  const load = jest.fn(
    () =>
      new Promise<string>((resolve) => {
        finish = resolve;
      }),
  );
  const a = cache.read(key, load),
    b = cache.read(key, load);
  await Promise.resolve();
  expect(load).toHaveBeenCalledTimes(1);
  finish("verified");
  await expect(a).resolves.toBe("verified");
  await expect(b).resolves.toBe("verified");
  expect(cache.peek(key)).toBe("verified");
});
it("invalidated_pending_reads_cannot_restore_removed_data", async () => {
  const cache = createCatalogCache();
  let finish!: (value: string) => void;
  const pending = cache.read(
    key,
    () =>
      new Promise<string>((r) => {
        finish = r;
      }),
  );
  await Promise.resolve();
  cache.invalidate((item) => item.packageId === "one");
  finish("stale");
  await pending;
  expect(cache.peek(key)).toBeUndefined();
});
it("new_scope_does_not_reuse_previous_generation", async () => {
  const cache = createCatalogCache();
  await cache.read(key, async () => "old");
  expect(cache.peek({ ...key, scope: "host-2" })).toBeUndefined();
  cache.clear();
  expect(cache.peek(key)).toBeUndefined();
});
it("failed_first_load_is_not_successfully_cached_and_can_retry", async () => {
  const cache = createCatalogCache();
  await expect(
    cache.read(key, async () => {
      throw Error("offline");
    }),
  ).rejects.toThrow("offline");
  expect(cache.peek(key)).toBeUndefined();
  await cache.read(key, async () => "retry");
  expect(cache.peek(key)).toBe("retry");
});
it("cached_snapshot_remains_available_during_background_validation", async () => {
  const cache = createCatalogCache();
  await cache.read(key, async () => "cached");
  let finish!: (value: string) => void;
  const next = cache.read(
    key,
    () =>
      new Promise<string>((r) => {
        finish = r;
      }),
  );
  await Promise.resolve();
  expect(cache.peek(key)).toBe("cached");
  finish("fresh");
  await next;
  expect(cache.peek(key)).toBe("fresh");
});

it("evicts_old_snapshots_at_the_memory_bound", async () => {
  const cache = createCatalogCache();
  for (let index = 0; index < 65; index++)
    await cache.read({ ...key, identity: String(index) }, async () =>
      String(index),
    );
  expect(cache.peek({ ...key, identity: "0" })).toBeUndefined();
  expect(cache.peek({ ...key, identity: "64" })).toBe("64");
});
