import { createLocalPackagesClient } from "@/lib/plugins/local-packages";

const token = "9af13617-15fa-4ab8-8e3c-a261372c70cd";
const candidate = {
  token,
  digest: `sha256:${"a".repeat(64)}`,
  skills: [
    { skillId: "example", name: "Example", description: "Test", enabled: true },
  ],
};

it("exposes only validated candidate metadata and binds previews to the token", async () => {
  const invokeImpl = jest.fn().mockResolvedValue(candidate);
  const client = createLocalPackagesClient({
    invokeImpl,
    isTauriRuntime: () => true,
  });
  await expect(client.pick(null)).resolves.toEqual(candidate);
  expect(invokeImpl).toHaveBeenCalledWith("pick_local_package", {
    request: { targetPackageId: null },
  });
  invokeImpl.mockResolvedValue({ ...candidate, root: "C:\\private" });
  await expect(client.pick(null)).rejects.toEqual({
    category: "contractViolation",
  });
  invokeImpl.mockResolvedValue("# Example");
  await expect(client.preview(token, "example")).resolves.toEqual("# Example");
  expect(invokeImpl).toHaveBeenLastCalledWith("preview_local_candidate", {
    request: { token, skillId: "example" },
  });
});

it("reads official skill packages and binds installation results to the requested package", async () => {
  const official = {
    packageId: "example-pack",
    name: "Example",
    description: "Test",
    version: "1.0.0",
    digest: candidate.digest,
    installed: false,
    installable: true,
    skills: candidate.skills,
  };
  const invokeImpl = jest.fn().mockResolvedValue([official]);
  const client = createLocalPackagesClient({
    invokeImpl,
    isTauriRuntime: () => true,
  });
  await expect(client.listAvailable()).resolves.toEqual([official]);
  invokeImpl.mockResolvedValue({
    package: {
      packageId: "other-pack",
      revision: 1,
      digest: candidate.digest,
      enabled: true,
      uninstallPending: false,
      revoked: false,
      source: "official",
      version: "1.0.0",
      skills: candidate.skills,
    },
    synced: false,
  });
  await expect(client.installOfficial("example-pack")).rejects.toEqual({
    category: "contractViolation",
  });
});

it("validates the exact package skill references used by the Agent", async () => {
  const item = {
    id: `package-${"a".repeat(16)}--example`,
    name: "Example",
    description: "Test",
    digest: candidate.digest,
  };
  const invokeImpl = jest.fn().mockResolvedValue([item]);
  const client = createLocalPackagesClient({
    invokeImpl,
    isTauriRuntime: () => true,
  });
  await expect(client.references()).resolves.toEqual([item]);
  invokeImpl.mockResolvedValue([item, item]);
  await expect(client.references()).rejects.toEqual({
    category: "contractViolation",
  });
});

it("reads back an uncertain import using its exact token and digest", async () => {
  const invokeImpl = jest.fn().mockResolvedValue(null);
  const client = createLocalPackagesClient({
    invokeImpl,
    isTauriRuntime: () => true,
  });
  await expect(
    client.reconcileConfirmation(token, candidate.digest),
  ).resolves.toBeNull();
  expect(invokeImpl).toHaveBeenCalledWith("reconcile_local_confirmation", {
    request: { token, digest: candidate.digest },
  });
  await expect(client.reconcileConfirmation(token, "wrong")).rejects.toEqual({
    category: "contractViolation",
  });
});

it("returns the authoritative skill operation and can rediscover it after a lost response", async () => {
  const operation = {
    schemaVersion: 3,
    operationId: token,
    packageId: "example-pack",
    kind: "install",
    state: "queued",
    stage: "queued",
    revision: 1,
    bytesCompleted: null,
    bytesTotal: null,
    cancelRequested: false,
    canCancel: true,
    startedAtMs: 1,
    updatedAtMs: 1,
    error: null,
  };
  const invokeImpl = jest.fn().mockResolvedValue(operation);
  const client = createLocalPackagesClient({
    invokeImpl,
    isTauriRuntime: () => true,
  });
  await expect(client.installOfficial("example-pack")).resolves.toEqual(
    operation,
  );
  invokeImpl.mockResolvedValue([operation]);
  await expect(client.listOperations()).resolves.toEqual([operation]);
  expect(invokeImpl).toHaveBeenLastCalledWith(
    "list_official_skill_operations",
    {},
  );
  invokeImpl.mockResolvedValue([{ ...operation, root: "private" }]);
  await expect(client.listOperations()).rejects.toEqual({
    category: "contractViolation",
  });
});
