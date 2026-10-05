import { act, renderHook, waitFor } from "@testing-library/react";
import { useSkillCatalog } from "@/hooks/use-skill-catalog";

const mockList = jest.fn();
const mockStatus = jest.fn();
let mockConnection = {
  agentServerUrl: "http://a",
  assistantId: "agent" as const,
  uiAccessToken: "a",
};
jest.mock("@/lib/skills/host-client", () => ({
  createSkillHostClient: () => ({ list: () => mockList() }),
}));
jest.mock("@/lib/skills/agent-client", () => ({
  ...jest.requireActual("@/lib/skills/agent-client"),
  createSkillAgentClient: (connection: typeof mockConnection) => ({
    status: () => mockStatus(connection),
  }),
}));
const entry = {
  id: "review",
  digest: "digest",
  revision: 1,
  installState: "installed",
};
const status = (enabled: boolean) => ({
  revision: 1,
  hostGeneration: "host",
  hostRevision: 1,
  skills: [{ id: "review", digest: "digest", synced: true, enabled }],
});

beforeEach(() => {
  jest.clearAllMocks();
  mockList.mockResolvedValue([entry]);
});

test("late old connection response cannot enable a skill", async () => {
  let finishOld!: (value: ReturnType<typeof status>) => void;
  mockStatus
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          finishOld = resolve;
        }),
    )
    .mockResolvedValueOnce(status(false));
  const { result, rerender } = renderHook(() =>
    useSkillCatalog(mockConnection),
  );
  await waitFor(() => expect(mockStatus).toHaveBeenCalledTimes(1));
  mockConnection = { ...mockConnection, agentServerUrl: "http://b" };
  rerender();
  await waitFor(() => expect(mockStatus).toHaveBeenCalledTimes(2));
  await act(async () => finishOld(status(true)));
  expect(result.current.entries[0].enabled).toBe(false);
});

test("connection change immediately invalidates the old enabled projection", async () => {
  mockStatus
    .mockResolvedValueOnce(status(true))
    .mockImplementationOnce(() => new Promise(() => {}));
  const { result, rerender } = renderHook(() =>
    useSkillCatalog(mockConnection),
  );
  await waitFor(() => expect(result.current.entries[0]?.enabled).toBe(true));
  mockConnection = { ...mockConnection, agentServerUrl: "http://c" };
  rerender();
  expect(result.current.entries.some((item) => item.enabled)).toBe(false);
});
