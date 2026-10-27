import { renderHook, waitFor } from "@testing-library/react";
import { usePackageSkillReferences } from "@/hooks/use-package-skill-references";

const list = jest.fn();
const status = jest.fn();
jest.mock("@/lib/plugins/local-packages", () => ({
  createLocalPackagesClient: () => ({ references: () => list() }),
}));
jest.mock("@/lib/skills/agent-client", () => ({
  createSkillAgentClient: () => ({ status: () => status() }),
}));

it("only marks a reference synchronized when its exact digest is acknowledged", async () => {
  const id = `package-${"a".repeat(16)}--one`;
  const digest = `sha256:${"b".repeat(64)}`;
  list.mockResolvedValue([{ id, digest, name: "One", description: "Example" }]);
  status.mockResolvedValue({
    hostGeneration: "host",
    hostRevision: 1,
    skills: [
      { id, digest: `sha256:${"c".repeat(64)}`, synced: true, enabled: true },
    ],
  });
  const connection = {
    agentServerUrl: "http://127.0.0.1:1234",
    uiAccessToken: "token",
  } as never;
  const { result } = renderHook(() => usePackageSkillReferences(connection));
  await waitFor(() => expect(result.current.agentPhase).toBe("ready"));
  expect(result.current.entries[0].synced).toBe(false);
  status.mockResolvedValue({
    hostGeneration: "host",
    hostRevision: 2,
    skills: [{ id, digest, synced: true, enabled: true }],
  });
  await result.current.refresh();
  await waitFor(() => expect(result.current.entries[0].enabled).toBe(true));
});

it("drops the previous connection immediately and ignores its late response", async () => {
  const id = `package-${"a".repeat(16)}--one`;
  const digest = `sha256:${"b".repeat(64)}`;
  let resolveOld!: (value: unknown) => void;
  list.mockResolvedValue([{ id, digest, name: "One", description: "Example" }]);
  status
    .mockReset()
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveOld = resolve;
        }),
    )
    .mockResolvedValue({ hostGeneration: "new", hostRevision: 1, skills: [] });
  const first = {
    agentServerUrl: "http://127.0.0.1:1234",
    uiAccessToken: "one",
  } as never;
  const second = {
    agentServerUrl: "http://127.0.0.1:1235",
    uiAccessToken: "two",
  } as never;
  const { result, rerender } = renderHook(
    ({ connection }) => usePackageSkillReferences(connection),
    { initialProps: { connection: first } },
  );
  await waitFor(() => expect(status).toHaveBeenCalledTimes(1));
  rerender({ connection: second });
  expect(result.current.entries).toEqual([]);
  await waitFor(() => expect(result.current.agentPhase).toBe("ready"));
  resolveOld({
    hostGeneration: "old",
    hostRevision: 1,
    skills: [{ id, digest, synced: true, enabled: true }],
  });
  await waitFor(() => expect(result.current.entries[0]?.enabled).toBe(false));
});
