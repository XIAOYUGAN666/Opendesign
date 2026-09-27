import { createSkillHostClient } from "@/lib/skills/host-client";
import { projectSkillStatus } from "@/lib/skills/agent-client";
import type { invoke as invokeApi } from "@tauri-apps/api/core";

jest.mock("@tauri-apps/api/core", () => ({
  isTauri: () => true,
  invoke: jest.fn(),
}));

const entry = {
  id: "rfem-timber-engineering",
  name: "RFEM 木结构工程",
  description: "测试",
  source: "bundled" as const,
  digest: `sha256:${"a".repeat(64)}`,
  files: [
    {
      id: `sf_${"b".repeat(32)}`,
      displayName: "SKILL.md",
      kind: "markdown",
      sizeBytes: 10,
    },
  ],
  installState: "installed" as const,
  trustState: "notRequired" as const,
  revision: 1,
};

test("rejects raw paths and forged file IDs before IPC", async () => {
  const invoke = jest.fn(
    async <T>() =>
      ({
        kind: "markdown",
        sizeBytes: 10,
        text: "hello",
      }) as T,
  );
  const client = createSkillHostClient(invoke as unknown as typeof invokeApi);
  await expect(client.read(entry.id, "../../SKILL.md")).rejects.toEqual({
    category: "contractViolation",
  });
  await expect(client.read(entry.id, "SKILL.md")).rejects.toEqual({
    category: "contractViolation",
  });
  expect(invoke).not.toHaveBeenCalled();
});

test("installed does not imply enabled without same digest Agent acknowledgment", () => {
  expect(projectSkillStatus([entry])[0]).toMatchObject({
    synced: false,
    enabled: false,
  });
  expect(
    projectSkillStatus([entry], {
      schemaVersion: 1,
      revision: 2,
      hostGeneration: "gen",
      hostRevision: 1,
      skills: [
        {
          id: entry.id,
          digest: `sha256:${"c".repeat(64)}`,
          synced: true,
          enabled: true,
        },
      ],
    })[0],
  ).toMatchObject({ synced: false, enabled: false });
  expect(
    projectSkillStatus([entry], {
      schemaVersion: 1,
      revision: 2,
      hostGeneration: "gen",
      hostRevision: 1,
      skills: [
        { id: entry.id, digest: entry.digest, synced: true, enabled: true },
      ],
    })[0],
  ).toMatchObject({ synced: true, enabled: true });
});
