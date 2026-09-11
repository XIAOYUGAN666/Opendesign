"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  asPermissionProfileClientError,
  createApplicationPermissionProfileClient,
  type ApplicationPermissionProfileClient,
} from "@/lib/agent-server/permission-profile-client";
import type {
  ApplicationPermissionProfile,
  PermissionProfile,
  PermissionProfileClientError,
} from "@/lib/agent-server/permission-profile-contract";

export type ApplicationPermissionProfileState =
  | { readonly phase: "loading" }
  | { readonly phase: "ready"; readonly record: ApplicationPermissionProfile }
  | {
      readonly phase: "updating";
      readonly record: ApplicationPermissionProfile;
    }
  | {
      readonly phase: "unavailable";
      readonly record: ApplicationPermissionProfile | null;
      readonly error: PermissionProfileClientError;
    };

export type UseApplicationPermissionProfileOptions = {
  readonly client?: ApplicationPermissionProfileClient;
};

export type ApplicationPermissionProfileController = {
  readonly state: ApplicationPermissionProfileState;
  readonly setProfile: (profile: PermissionProfile) => Promise<void>;
  readonly reset: () => Promise<void>;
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
      .then((record) => {
        if (mounted.current && requestId.current === operation) {
          setState({ phase: "ready", record });
        }
      })
      .catch((error: unknown) => {
        if (mounted.current && requestId.current === operation) {
          setState({
            phase: "unavailable",
            record: null,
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
      const record = await defaultClient.get();
      if (mounted.current && requestId.current === operation) {
        setState({ phase: "ready", record });
      }
    } catch (error) {
      if (mounted.current && requestId.current === operation) {
        setState((current) => ({
          phase: "unavailable",
          record: current.phase === "loading" ? null : current.record,
          error: unavailable(error),
        }));
      }
    }
  }, [defaultClient]);

  const runMutation = useCallback(
    (
      operation: (
        record: ApplicationPermissionProfile,
      ) => Promise<ApplicationPermissionProfile>,
    ) => {
      if (mutation.current) return mutation.current;
      if (state.phase !== "ready") return Promise.resolve();

      const previous = state.record;
      setState({ phase: "updating", record: previous });
      const pending = operation(previous)
        .then((record) => {
          if (mounted.current) setState({ phase: "ready", record });
        })
        .catch(async (error: unknown) => {
          const safeError = unavailable(error);
          if (safeError.category === "PERMISSION_PROFILE_CONFLICT") {
            try {
              const record = await defaultClient.get();
              if (mounted.current) setState({ phase: "ready", record });
              return;
            } catch (refreshError) {
              if (mounted.current) {
                setState({
                  phase: "unavailable",
                  record: previous,
                  error: unavailable(refreshError),
                });
              }
              return;
            }
          }
          if (mounted.current) {
            setState({
              phase: "unavailable",
              record: previous,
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

  return { state, setProfile, reset, refresh };
}
