"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  asPermissionProfileClientError,
  createApplicationPermissionProfileClient,
  type ApplicationPermissionProfileClient,
} from "@/lib/agent-server/permission-profile-client";
import type {
  ApplicationPermissionProfile,
  ApplicationPermissionProfileSnapshot,
  PermissionProfile,
  PermissionProfileClientError,
} from "@/lib/agent-server/permission-profile-contract";

export type ApplicationPermissionProfileState =
  | { readonly phase: "loading" }
  | {
      readonly phase: "ready";
      readonly record: ApplicationPermissionProfile;
      readonly snapshot: ApplicationPermissionProfileSnapshot;
    }
  | {
      readonly phase: "updating";
      readonly record: ApplicationPermissionProfile;
      readonly snapshot: ApplicationPermissionProfileSnapshot;
    }
  | {
      readonly phase: "recovery-blocked";
      readonly record: ApplicationPermissionProfile;
      readonly snapshot: ApplicationPermissionProfileSnapshot;
      readonly error: PermissionProfileClientError;
    }
  | {
      readonly phase: "unavailable";
      readonly record: ApplicationPermissionProfile | null;
      readonly snapshot: ApplicationPermissionProfileSnapshot | null;
      readonly error: PermissionProfileClientError;
    };

export type UseApplicationPermissionProfileOptions = {
  readonly client?: ApplicationPermissionProfileClient;
};

export type ApplicationPermissionProfileController = {
  readonly state: ApplicationPermissionProfileState;
  readonly setProfile: (profile: PermissionProfile) => Promise<void>;
  readonly reset: () => Promise<void>;
  readonly retry: () => Promise<void>;
  readonly refresh: () => Promise<void>;
};

function unavailable(value: unknown): PermissionProfileClientError {
  return asPermissionProfileClientError(value);
}

export function useApplicationPermissionProfile({
  client: providedClient,
}: UseApplicationPermissionProfileOptions = {}): ApplicationPermissionProfileController {
  const defaultClient = useMemo(
    () => providedClient ?? createApplicationPermissionProfileClient(),
    [providedClient],
  );
  const [state, setState] = useState<ApplicationPermissionProfileState>({
    phase: "loading",
  });
  const requestId = useRef(0);
  const mounted = useRef(true);
  const mutation = useRef<Promise<void> | null>(null);

  useEffect(() => {
    mounted.current = true;
    const operation = ++requestId.current;
    setState({ phase: "loading" });
    void defaultClient
      .get()
      .then((snapshot) => {
        if (mounted.current && requestId.current === operation) {
          setState({ phase: "ready", record: snapshot.record, snapshot });
        }
      })
      .catch((error: unknown) => {
        if (mounted.current && requestId.current === operation) {
          setState({
            phase: "unavailable",
            record: null,
            snapshot: null,
            error: unavailable(error),
          });
        }
      });
    return () => {
      mounted.current = false;
      requestId.current += 1;
    };
  }, [defaultClient]);

  const refresh = useCallback(async () => {
    const operation = ++requestId.current;
    try {
      const snapshot = await defaultClient.get();
      if (mounted.current && requestId.current === operation) {
        setState({ phase: "ready", record: snapshot.record, snapshot });
      }
    } catch (error) {
      if (mounted.current && requestId.current === operation) {
        setState((current) => ({
          phase: "unavailable",
          record: current.phase === "loading" ? null : current.record,
          snapshot: current.phase === "loading" ? null : current.snapshot,
          error: unavailable(error),
        }));
      }
    }
  }, [defaultClient]);

  const runMutation = useCallback(
    (
      operation: (
        record: ApplicationPermissionProfile,
      ) => Promise<ApplicationPermissionProfileSnapshot>,
    ) => {
      if (mutation.current) return mutation.current;
      if (state.phase !== "ready" && state.phase !== "recovery-blocked") {
        return Promise.resolve();
      }

      const previous = state.record;
      const previousSnapshot = state.snapshot;
      setState({
        phase: "updating",
        record: previous,
        snapshot: previousSnapshot,
      });
      const pending = operation(previous)
        .then((snapshot) => {
          if (mounted.current) {
            setState({ phase: "ready", record: snapshot.record, snapshot });
          }
        })
        .catch(async (error: unknown) => {
          const safeError = unavailable(error);
          if (safeError.category === "PERMISSION_PROFILE_CONFLICT") {
            try {
              const snapshot = await defaultClient.get();
              if (mounted.current) {
                setState({ phase: "ready", record: snapshot.record, snapshot });
              }
              return;
            } catch (refreshError) {
              if (mounted.current) {
                setState({
                  phase: "unavailable",
                  record: previous,
                  snapshot: previousSnapshot,
                  error: unavailable(refreshError),
                });
              }
              return;
            }
          }
          if (
            mounted.current &&
            safeError.category === "SANDBOX_CLEANUP_REQUIRED"
          ) {
            try {
              const snapshot = await defaultClient.get();
              if (mounted.current) {
                setState({
                  phase: "recovery-blocked",
                  record: snapshot.record,
                  snapshot,
                  error: safeError,
                });
              }
            } catch {
              if (mounted.current) {
                setState({
                  phase: "recovery-blocked",
                  record: previous,
                  snapshot: previousSnapshot,
                  error: safeError,
                });
              }
            }
          } else if (mounted.current) {
            setState({
              phase: "unavailable",
              record: previous,
              snapshot: previousSnapshot,
              error: safeError,
            });
          }
        })
        .finally(() => {
          mutation.current = null;
        });
      mutation.current = pending;
      return pending;
    },
    [defaultClient, state],
  );

  const setProfile = useCallback(
    (profile: PermissionProfile) =>
      runMutation((record) => defaultClient.set(profile, record.revision)),
    [defaultClient, runMutation],
  );
  const reset = useCallback(
    () => runMutation((record) => defaultClient.reset(record.revision)),
    [defaultClient, runMutation],
  );
  const retry = useCallback(
    () =>
      runMutation((record) =>
        defaultClient.set(
          state.phase === "recovery-blocked"
            ? (state.snapshot.transition.targetProfile ?? record.profile)
            : record.profile,
          record.revision,
        ),
      ),
    [defaultClient, runMutation, state],
  );

  return { state, setProfile, reset, retry, refresh };
}
