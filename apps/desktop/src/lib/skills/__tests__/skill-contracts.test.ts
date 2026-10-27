import { createSkillAgentClient } from "@/lib/skills/agent-client";

test("accepts package-scoped skill IDs from the Agent status contract", async () => {
  const id = `package-${"a".repeat(16)}--${"x".repeat(64)}`;
  const status = {
    schemaVersion: 1,
    revision: 1,
    hostGeneration: "host",
    hostRevision: 1,
    skills: [
      { id, digest: `sha256:${"b".repeat(64)}`, synced: true, enabled: true },
    ],
  };
  const fetcher = jest
    .fn()
    .mockResolvedValue(new Response(JSON.stringify(status), { status: 200 }));
  const client = createSkillAgentClient(
    {
      agentServerUrl: "http://127.0.0.1:2024",
      uiAccessToken: "test",
      assistantId: "agent",
    },
    fetcher,
  );
  await expect(client.status()).resolves.toEqual(status);
});
