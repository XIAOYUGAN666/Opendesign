import { act, renderHook, waitFor } from "@testing-library/react";

import { useApplicationPermissionProfile } from "@/features/permissions/hooks/use-application-permission-profile";
import type { ApplicationPermissionProfileClient } from "@/features/permissions/permission-profile-client";
import type { ApplicationPermissionProfile } from "@/features/permissions/permission-profile-contract";

const ask: ApplicationPermissionProfile = {
  profile: "ask_user" as const,
  revision: 1,
  schemaVersion: 1 as const,
  updatedAt: "2026-09-11T00:00:00Z",
};
const snapshot = (record: ApplicationPermissionProfile = ask) => ({
  record,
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
        saveError: { category: "PERMISSION_PROFILE_CONFLICT", retryable: true },
      }),
    );
    expect(client.set).toHaveBeenCalledWith("auto_review", 1);
    expect(client.get).toHaveBeenCalledTimes(2);
  });

  test("reconciles an unknown write outcome and retry only reads", async () => {
    const full = { ...ask, profile: "full_access" as const, revision: 2 };
    const client = {
      get: jest
        .fn()
        .mockResolvedValueOnce(snapshot())
        .mockResolvedValue(snapshot(full)),
      set: jest.fn().mockRejectedValue({
        category: "PERMISSION_PROFILE_UNAVAILABLE",
        retryable: true,
      }),
      reset: jest.fn(),
    };
    const { result } = renderHook(() =>
      useApplicationPermissionProfile({ client }),
    );
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));
    await act(async () => result.current.setProfile("full_access"));
    expect(result.current.state).toMatchObject({
      phase: "ready",
      record: full,
      saveError: { category: "PERMISSION_PROFILE_UNAVAILABLE" },
    });
    await act(async () => result.current.retry());
    expect(client.set).toHaveBeenCalledTimes(1);
    expect(client.get).toHaveBeenCalledTimes(3);
  });

  test("refresh during save cannot overwrite the confirmed revision", async () => {
    let finish!: (value: ReturnType<typeof snapshot>) => void;
    const client = {
      get: jest.fn().mockResolvedValue(snapshot()),
      set: jest.fn(
        () =>
          new Promise<ReturnType<typeof snapshot>>((resolve) => {
            finish = resolve;
          }),
      ),
      reset: jest.fn(),
    };
    const { result } = renderHook(() =>
      useApplicationPermissionProfile({ client }),
    );
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));
    let saving!: Promise<void>;
    act(() => {
      saving = result.current.setProfile("full_access");
    });
    let refreshing!: Promise<void>;
    act(() => {
      refreshing = result.current.refresh();
    });
    await act(async () => {
      finish(snapshot({ ...ask, revision: 2, profile: "full_access" }));
      await saving;
      await refreshing;
    });
    expect(client.get).toHaveBeenCalledTimes(1);
    expect(result.current.state).toMatchObject({
      phase: "ready",
      record: { revision: 2, profile: "full_access" },
    });
  });
});
