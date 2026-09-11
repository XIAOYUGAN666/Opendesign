import { act, renderHook, waitFor } from "@testing-library/react";

import { useApplicationPermissionProfile } from "@/hooks/use-application-permission-profile";
import type { ApplicationPermissionProfileClient } from "@/lib/agent-server/permission-profile-client";

const ask = {
  profile: "ask_user" as const,
  revision: 1,
  schemaVersion: 1 as const,
  updatedAt: "2026-09-11T00:00:00Z",
};

describe("useApplicationPermissionProfile", () => {
  test("starts loading without a synthetic Ask record and reads the authority", async () => {
    let resolve!: (value: typeof ask) => void;
    const client = {
      get: jest.fn(() => new Promise<typeof ask>((done) => (resolve = done))),
    } as unknown as ApplicationPermissionProfileClient;
    const { result } = renderHook(() =>
      useApplicationPermissionProfile({ client }),
    );

    expect(result.current.state).toEqual({ phase: "loading" });
    await act(async () => resolve(ask));
    await waitFor(() =>
      expect(result.current.state).toEqual({ phase: "ready", record: ask }),
    );
  });

  test("serializes profile updates and refreshes after a revision conflict", async () => {
    const refreshed = { ...ask, revision: 2, profile: "auto_review" as const };
    const client = {
      get: jest
        .fn()
        .mockResolvedValueOnce(ask)
        .mockResolvedValueOnce(refreshed),
      set: jest.fn().mockRejectedValue({
        category: "PERMISSION_PROFILE_CONFLICT",
        retryable: true,
      }),
    } as unknown as ApplicationPermissionProfileClient;
    const { result } = renderHook(() =>
      useApplicationPermissionProfile({ client }),
    );
    await waitFor(() =>
      expect(result.current.state).toEqual({ phase: "ready", record: ask }),
    );

    await act(async () => result.current.setProfile("auto_review"));

    await waitFor(() =>
      expect(result.current.state).toEqual({
        phase: "ready",
        record: refreshed,
      }),
    );
    expect(client.set).toHaveBeenCalledWith("auto_review", 1);
    expect(client.get).toHaveBeenCalledTimes(2);
  });
});
