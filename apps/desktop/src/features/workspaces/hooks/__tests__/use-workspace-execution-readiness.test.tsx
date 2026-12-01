import { act, renderHook, waitFor } from "@testing-library/react";

import { useWorkspaceExecutionReadiness } from "@/features/workspaces/hooks/use-workspace-execution-readiness";
import type { WorkspaceRuntimeClient } from "@/features/workspaces/workspace-runtime-client";

const connection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent" as const,
  uiAccessToken: "agent-ui-access-token",
};
const workspaceId = "11111111-1111-4111-8111-111111111111";

const readiness = {
  schemaVersion: 1 as const,
  workspaceId,
  workspaceBindingVersion: 1,
  ready: true,
  reason: null,
  occupiedThreadId: null,
  changeSetId: null,
  expiresAt: null,
};

describe("useWorkspaceExecutionReadiness", () => {
  test("does not request without a selected Workspace", () => {
    const client = {
      getReadiness: jest.fn(),
    } as unknown as WorkspaceRuntimeClient;
    const { result } = renderHook(() =>
      useWorkspaceExecutionReadiness({
        connection,
        workspaceId: null,
        workspaceBindingVersion: null,
        client,
      }),
    );

    expect(result.current.state).toEqual({ phase: "idle", readiness: null });
    expect(client.getReadiness).not.toHaveBeenCalled();
  });

  test("checks only the Workspace binding before a Thread has a remote identity", async () => {
    const client = {
      getReadiness: jest.fn().mockResolvedValue(readiness),
    } as unknown as WorkspaceRuntimeClient;
    renderHook(() =>
      useWorkspaceExecutionReadiness({
        connection,
        workspaceId,
        workspaceBindingVersion: 1,
        threadId: null,
        client,
      }),
    );

    await waitFor(() => expect(client.getReadiness).toHaveBeenCalledTimes(1));
    expect(client.getReadiness).toHaveBeenCalledWith(
      workspaceId,
      1,
      undefined,
      expect.any(AbortSignal),
    );
  });

  test("aborts stale selection requests and refreshes the active binding", async () => {
    let resolveFirst!: (value: typeof readiness) => void;
    const first = new Promise<typeof readiness>((resolve) => {
      resolveFirst = resolve;
    });
    const client = {
      getReadiness: jest
        .fn()
        .mockReturnValueOnce(first)
        .mockResolvedValue(readiness),
    } as unknown as WorkspaceRuntimeClient;
    const { result, rerender } = renderHook(
      ({ bindingVersion }) =>
        useWorkspaceExecutionReadiness({
          connection,
          workspaceId,
          workspaceBindingVersion: bindingVersion,
          client,
        }),
      { initialProps: { bindingVersion: 1 } },
    );

    rerender({ bindingVersion: 2 });
    await waitFor(() => expect(client.getReadiness).toHaveBeenCalledTimes(2));
    await act(async () => resolveFirst(readiness));
    await waitFor(() =>
      expect(result.current.state).toMatchObject({ phase: "ready" }),
    );
    expect(client.getReadiness).toHaveBeenLastCalledWith(
      workspaceId,
      2,
      undefined,
      expect.any(AbortSignal),
    );
  });

  test("requests readiness for the selected remote Thread and aborts the old Thread", async () => {
    const client = {
      getReadiness: jest.fn().mockResolvedValue(readiness),
    } as unknown as WorkspaceRuntimeClient;
    const { rerender } = renderHook(
      ({ threadId }) =>
        useWorkspaceExecutionReadiness({
          connection,
          workspaceId,
          workspaceBindingVersion: 1,
          threadId,
          client,
        }),
      { initialProps: { threadId: "33333333-3333-4333-8333-333333333333" } },
    );

    rerender({ threadId: "44444444-4444-4444-8444-444444444444" });

    await waitFor(() => expect(client.getReadiness).toHaveBeenCalledTimes(2));
    expect(client.getReadiness).toHaveBeenLastCalledWith(
      workspaceId,
      1,
      "44444444-4444-4444-8444-444444444444",
      expect.any(AbortSignal),
    );
  });
});
