import { createPluginHostClient } from "@/lib/plugins/client";

it("validates the live plugin catalog with the strict generated Host schema", async () => {
  const { browserPluginCatalog } =
    await import("@/lib/plugins/browser-fixture");
  const invokeImpl = jest.fn().mockResolvedValue(browserPluginCatalog);
  const client = createPluginHostClient({
    isTauriRuntime: () => true,
    invokeImpl,
  });

  await expect(client.list()).resolves.toEqual(browserPluginCatalog);
});

it("validates a skill switch request before invoking the plugin owner", async () => {
  const { browserPluginCatalog } =
    await import("@/lib/plugins/browser-fixture");
  const view = browserPluginCatalog[0];
  const invokeImpl = jest.fn().mockResolvedValue(view);
  const client = createPluginHostClient({
    isTauriRuntime: () => true,
    invokeImpl,
  });
  const request = {
    packageId: view.packageId,
    skillId: "rfem-workflow",
    expectedRevision: view.revision,
    requestId: crypto.randomUUID(),
    enabled: false,
  };
  await expect(client.setSkillEnabled(request)).resolves.toEqual(view);
  expect(invokeImpl).toHaveBeenCalledWith("set_plugin_skill_enabled", {
    request,
  });
  invokeImpl.mockClear();
  await expect(
    client.setSkillEnabled({ ...request, skillId: "../private" }),
  ).rejects.toEqual({
    category: "contractViolation",
  });
  expect(invokeImpl).not.toHaveBeenCalled();
});

it("binds skill metadata and markdown to the requested package and revision", async () => {
  const invokeImpl = jest.fn().mockResolvedValue({
    packageId: "sample",
    revision: 4,
    skills: [{ skillId: "workflow", description: "Fixture", enabled: true }],
  });
  const client = createPluginHostClient({
    isTauriRuntime: () => true,
    invokeImpl,
  });
  const list = await client.listSkills("sample");
  expect(list.skills[0].skillId).toBe("workflow");
  invokeImpl.mockResolvedValue({
    packageId: "sample",
    skillId: "workflow",
    revision: 4,
    markdown: "# Workflow",
  });
  await expect(
    client.readSkill({
      packageId: "sample",
      skillId: "workflow",
      expectedRevision: 4,
    }),
  ).resolves.toMatchObject({ markdown: "# Workflow" });
  invokeImpl.mockResolvedValue({
    packageId: "other",
    skillId: "workflow",
    revision: 4,
    markdown: "# Wrong",
  });
  await expect(
    client.readSkill({
      packageId: "sample",
      skillId: "workflow",
      expectedRevision: 4,
    }),
  ).rejects.toEqual({ category: "contractViolation" });
});

it("binds image responses to the requested version and rejects remote image URLs", async () => {
  const request = {
    packageId: "sample",
    presentationDigest: `sha256:${"a".repeat(64)}`,
    assetId: `sha256:${"b".repeat(64)}`,
  };
  const invokeImpl = jest
    .fn()
    .mockResolvedValue({ ...request, dataUri: "data:image/png;base64,YQ==" });
  const client = createPluginHostClient({
    isTauriRuntime: () => true,
    invokeImpl,
  });
  await expect(client.readAsset(request)).resolves.toMatchObject(request);
  invokeImpl.mockResolvedValue({
    ...request,
    presentationDigest: "old",
    dataUri: "data:image/png;base64,YQ==",
  });
  await expect(client.readAsset(request)).rejects.toEqual({
    category: "contractViolation",
  });
  invokeImpl.mockResolvedValue({
    ...request,
    dataUri: "https://example.com/image.png",
  });
  await expect(client.readAsset(request)).rejects.toEqual({
    category: "contractViolation",
  });
  await expect(
    client.readAsset({ ...request, path: "C:/private" } as never),
  ).rejects.toEqual({ category: "contractViolation" });
});

it("accepts generic package identities and validates V3 responses", async () => {
  const view = {
    schemaVersion: 3,
    packageId: "analysis-tools",
    displayName: "Analysis",
    enabled: true,
    engineeringReady: false,
    mcpReady: false,
    installationState: "installed",
    revision: 3,
    presentation: {
      name: "Analysis",
      category: "engineering",
      iconKey: "generic",
    },
    secretSlots: [],
    softwareConnection: {
      state: "disconnected",
      reason: "credentialMissing",
      retryDisposition: "userAction",
    },
  };
  const invokeImpl = jest.fn().mockResolvedValue(view);
  const client = createPluginHostClient({
    isTauriRuntime: () => true,
    invokeImpl,
  });
  await expect(client.get("analysis-tools")).resolves.toEqual(view);
  invokeImpl.mockResolvedValue({ ...view, value: "secret" });
  await expect(client.get("analysis-tools")).rejects.toEqual({
    category: "contractViolation",
  });
});

it("validates mutation inputs before invoking native commands", async () => {
  const invokeImpl = jest.fn();
  const client = createPluginHostClient({
    isTauriRuntime: () => true,
    invokeImpl,
  });
  await expect(
    client.install({
      packageId: "analysis-tools",
      expectedRevision: 2,
      requestId: crypto.randomUUID(),
      command: "unsafe",
    } as never),
  ).rejects.toEqual({ category: "contractViolation" });
  expect(invokeImpl).not.toHaveBeenCalled();
});

it("keeps browser mutations closed and generic catalog metadata immutable", async () => {
  const { browserPluginCatalog } =
    await import("@/lib/plugins/browser-fixture");
  const client = createPluginHostClient({ isTauriRuntime: () => false });
  expect(Object.isFrozen(browserPluginCatalog)).toBe(true);
  expect(Object.isFrozen(browserPluginCatalog[0])).toBe(true);
  await expect(client.list()).resolves.toEqual(browserPluginCatalog);
  await expect(
    client.setEnabled({
      packageId: "rhino",
      expectedRevision: 1,
      requestId: crypto.randomUUID(),
      enabled: true,
    }),
  ).rejects.toEqual({ category: "nativeUnavailable" });
});
it("uses every narrow mutation command with generated package requests", async () => {
  const { browserPluginCatalog } =
    await import("@/lib/plugins/browser-fixture");
  const view = browserPluginCatalog[0];
  const base = {
    packageId: view.packageId,
    expectedRevision: view.revision,
    requestId: crypto.randomUUID(),
  };
  const operation = {
    schemaVersion: 3,
    operationId: base.requestId,
    packageId: base.packageId,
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
  const invokeImpl = jest.fn().mockResolvedValue(view);
  const client = createPluginHostClient({
    isTauriRuntime: () => true,
    invokeImpl,
  });
  for (const [method, command, fields] of [
    ["setEnabled", "set_plugin_enabled", { enabled: true }],
    ["setConfiguration", "set_plugin_config", { values: {} }],
    [
      "setSecret",
      "set_plugin_secret",
      { fieldId: "api-key", value: "test-secret" },
    ],
    ["deleteSecret", "delete_plugin_secret", { fieldId: "api-key" }],
    ["connect", "connect_plugin", {}],
    ["retry", "retry_plugin", {}],
  ] as const) {
    const request = { ...base, ...fields };
    await (client[method] as (r: unknown) => Promise<unknown>)(request);
    expect(invokeImpl).toHaveBeenLastCalledWith(command, { request });
  }
  invokeImpl.mockImplementation(async (command) =>
    command === "refresh_plugin_marketplace" ? [view] : operation,
  );
  for (const [method, command] of [
    ["install", "install_plugin"],
    ["update", "update_plugin_generic"],
    ["uninstall", "uninstall_plugin"],
    ["purge", "purge_plugin"],
  ] as const) {
    await client[method](base);
    expect(invokeImpl).toHaveBeenLastCalledWith(command, { request: base });
  }
});
it("returns safe secret status and never verifies during save", async () => {
  const { browserPluginCatalog } =
    await import("@/lib/plugins/browser-fixture");
  const saved = {
    ...browserPluginCatalog[0],
    secretSlots: [
      {
        componentId: "provider",
        fieldId: "api-key",
        configured: true,
        revision: 2,
        requiredForEngineering: true,
      },
    ],
  };
  const invokeImpl = jest.fn().mockResolvedValue(saved);
  const client = createPluginHostClient({
    isTauriRuntime: () => true,
    invokeImpl,
  });
  const value = "sentinel-plaintext-key";
  const output = await client.setSecret({
    packageId: saved.packageId,
    expectedRevision: 1,
    requestId: crypto.randomUUID(),
    fieldId: "api-key",
    value,
  });
  expect(JSON.stringify(output)).not.toContain(value);
  expect(output.engineeringReady).toBe(false);
  expect(invokeImpl).toHaveBeenCalledTimes(1);
  expect(invokeImpl).toHaveBeenCalledTimes(1);
  await client.connect({
    packageId: saved.packageId,
    expectedRevision: 1,
    requestId: crypto.randomUUID(),
  });
  expect(invokeImpl).toHaveBeenLastCalledWith(
    "connect_plugin",
    expect.anything(),
  );
  invokeImpl.mockRejectedValueOnce(new Error(value));
  await expect(client.get(saved.packageId)).rejects.toEqual({
    category: "hostUnavailable",
  });
});
it("rejects wrong operation identity and invalid event payloads", async () => {
  const invokeImpl = jest.fn().mockResolvedValue({ operationId: "other" });
  let event: ((value: { payload: unknown }) => void) | undefined;
  const listenImpl = jest.fn(async (_name, listener) => {
    event = listener;
    return () => undefined;
  });
  const client = createPluginHostClient({
    isTauriRuntime: () => true,
    invokeImpl,
    listenImpl: listenImpl as never,
  });
  await expect(client.getOperation("expected")).rejects.toEqual({
    category: "contractViolation",
  });
  const listener = jest.fn();
  await client.subscribe(listener);
  event?.({
    payload: { packageId: "third-plugin", revision: 2, operationId: null },
  });
  expect(listener).toHaveBeenCalledTimes(1);
  event?.({
    payload: { packageId: "third-plugin", revision: 3, secret: "unsafe" },
  });
  expect(listener).toHaveBeenCalledTimes(1);
});

it("refreshes only the fixed Host market command and reuses list response validation", async () => {
  const { browserPluginCatalog } =
    await import("@/lib/plugins/browser-fixture");
  const invokeImpl = jest.fn().mockResolvedValue(browserPluginCatalog);
  const client = createPluginHostClient({
    isTauriRuntime: () => true,
    invokeImpl,
  });
  await expect(client.refreshMarketplace()).resolves.toEqual(
    browserPluginCatalog,
  );
  expect(invokeImpl).toHaveBeenCalledWith("refresh_plugin_marketplace", {});
  invokeImpl.mockResolvedValue([
    browserPluginCatalog[0],
    browserPluginCatalog[0],
  ]);
  await expect(client.refreshMarketplace()).rejects.toEqual({
    category: "contractViolation",
  });
  invokeImpl.mockResolvedValue([
    { ...browserPluginCatalog[0], bearerToken: "must-not-project" },
  ]);
  await expect(client.refreshMarketplace()).rejects.toEqual({
    category: "contractViolation",
  });
  invokeImpl.mockResolvedValue({ plugins: browserPluginCatalog });
  await expect(client.refreshMarketplace()).rejects.toEqual({
    category: "contractViolation",
  });
  invokeImpl.mockRejectedValue("downloadFailed");
  await expect(client.refreshMarketplace()).rejects.toEqual({
    category: "downloadFailed",
  });
});

it("keeps browser market refresh on the existing immutable synthetic catalog", async () => {
  const { browserPluginCatalog } =
    await import("@/lib/plugins/browser-fixture");
  const invokeImpl = jest.fn();
  const client = createPluginHostClient({
    isTauriRuntime: () => false,
    invokeImpl,
  });
  await expect(client.refreshMarketplace()).resolves.toBe(browserPluginCatalog);
  expect(invokeImpl).not.toHaveBeenCalled();
});
