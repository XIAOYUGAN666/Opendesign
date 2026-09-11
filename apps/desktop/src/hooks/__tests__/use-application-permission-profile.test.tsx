import { act, renderHook, waitFor } from "@testing-library/react";

import { useApplicationPermissionProfile } from "@/hooks/use-application-permission-profile";
import type { ApplicationPermissionProfileClient } from "@/lib/agent-server/permission-profile-client";
import type { ApplicationPermissionProfile } from "@/lib/agent-server/permission-profile-contract";

const ask: ApplicationPermissionProfile = {
  profile: "ask_user" as const,
  revision: 1,
  schemaVersion: 1 as const,
  updatedAt: "2026-09-11T00:00:00Z",
};
const snapshot = (record: ApplicationPermissionProfile = ask) => ({
  record,
  transition: {
    schemaVersion: 1 as const,
    state: "ready" as const,
    targetProfile: null,
    errorCategory: null,
  },
});

describe("useApplicationPermissionProfile", () => {
  test("starts loading without a synthetic Ask record and reads the authority", async () => {
    let resolve!: (value: ReturnType<typeof snapshot>) => void;
    const client = {
      get: jest.fn(
        () =>
          new Promise<ReturnType<typeof snapshot>>((done) => (resolve = done)),
      ),
    } as unknown as ApplicationPermissionProfileClient;
    const { result } = renderHook(() =>
      useApplicationPermissionProfile({ client }),
    );

    expect(result.current.state).toEqual({ phase: "loading" });
    await act(async () => resolve(snapshot()));
    await waitFor(() =>
      expect(result.current.state).toEqual({
        phase: "ready",
        record: ask,
        snapshot: snapshot(),
      }),
    );
  });

  test("serializes profile updates and refreshes after a revision conflict", async () => {
    const refreshed = { ...ask, revision: 2, profile: "auto_review" as const };
    const client = {
      get: jest
        .fn()
        .mockResolvedValueOnce(snapshot())
        .mockResolvedValueOnce(snapshot(refreshed)),
      set: jest.fn().mockRejectedValue({
        category: "PERMISSION_PROFILE_CONFLICT",
        retryable: true,
      }),
    } as unknown as ApplicationPermissionProfileClient;
    const { result } = renderHook(() =>
      useApplicationPermissionProfile({ client }),
    );
    await waitFor(() =>
      expect(result.current.state).toEqual({
        phase: "ready",
        record: ask,
        snapshot: snapshot(),
      }),
    );

    await act(async () => result.current.setProfile("auto_review"));

    await waitFor(() =>
      expect(result.current.state).toEqual({
        phase: "ready",
        record: refreshed,
        snapshot: snapshot(refreshed),
      }),
    );
    expect(client.set).toHaveBeenCalledWith("auto_review", 1);
    expect(client.get).toHaveBeenCalledTimes(2);
  });

  test("uses the server recovery target, not a locally inferred profile, for retry", async () => {
    const full = { ...ask, profile: "full_access" as const, revision: 4 };
    const recovery = {
      record: full,
      transition: {
        schemaVersion: 1 as const,
        state: "recovery_required" as const,
        targetProfile: "ask_user" as const,
        errorCategory: "SANDBOX_CLEANUP_REQUIRED" as const,
      },
    };
    const client = {
      get: jest
        .fn()
        .mockResolvedValueOnce(snapshot(full))
        .mockResolvedValueOnce(recovery),
      reset: jest.fn().mockRejectedValue({
        category: "SANDBOX_CLEANUP_REQUIRED",
        retryable: true,
      }),
      set: jest.fn().mockResolvedValueOnce(snapshot({ ...ask, revision: 5 })),
    } as unknown as ApplicationPermissionProfileClient;
    const { result } = renderHook(() =>
      useApplicationPermissionProfile({ client }),
    );
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));

    await act(async () => result.current.reset());

    await waitFor(() =>
      expect(result.current.state).toMatchObject({
        phase: "recovery-blocked",
        record: full,
        snapshot: recovery,
      }),
    );
    await act(async () => result.current.retry());

    expect(client.set).toHaveBeenLastCalledWith("ask_user", 4);
  });
});
