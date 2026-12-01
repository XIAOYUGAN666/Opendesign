"use client";

import { useCallback } from "react";
import type { AssistantRuntime } from "@assistant-ui/react";
import type { useLangChainStream } from "@assistant-ui/react-langchain";
import { STREAM_CONTROLLER } from "@langchain/react";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import { observeAgentServerResponses } from "@/lib/backend/transport/http-transport";

export type ThreadRefetchOptions = {
  readonly stream: ReturnType<typeof useLangChainStream>;
  readonly remoteId: string | undefined;
  readonly runtime: AssistantRuntime;
  readonly connection: AgentServerConnection;
};

type Stream = ReturnType<typeof useLangChainStream>;
type Controller = NonNullable<Stream>[typeof STREAM_CONTROLLER];
// The SDK's first-hydration promise is not reset by same-id hydrate(). Keep only
// a completion receipt for that controller cycle, never thread contents/state.
const completedRefetches = new WeakMap<
  Controller,
  {
    promise: Promise<void>;
    threadId: string;
    error: unknown;
  }
>();

export function hasSuccessfulThreadRefetch(stream: Stream): boolean {
  const controller = stream?.[STREAM_CONTROLLER];
  if (!controller) return false;
  const completed = completedRefetches.get(controller);
  const current = controller.rootStore.getSnapshot();
  return Boolean(
    completed &&
    completed.promise === controller.hydrationPromise &&
    completed.threadId === current.threadId &&
    completed.error === current.error,
  );
}

/** Refreshes the official stream in place, without stopping or submitting a run. */
export function useThreadRefetch({
  stream,
  remoteId,
  runtime,
  connection,
}: ThreadRefetchOptions): () => Promise<void> {
  const controller = stream?.[STREAM_CONTROLLER];
  return useCallback(async () => {
    if (!remoteId) throw new Error("Thread state refresh unavailable.");
    if (controller) {
      completedRefetches.delete(controller);
      const before = controller.rootStore.getSnapshot();
      const previousError = before.error;
      // Passing a different id to hydrate would switch/tear down its thread.
      if (before.threadId !== remoteId)
        throw new Error("Thread state refresh unavailable.");
      let receivedState = false;
      let failedState = false;
      const unsubscribe = observeAgentServerResponses(
        connection,
        (response) => {
          if (
            response.method !== "GET" ||
            response.path !== `/threads/${encodeURIComponent(remoteId)}/state`
          )
            return;
          if (response.status >= 200 && response.status < 300)
            receivedState = true;
          else failedState = true;
        },
      );
      try {
        await controller.hydrate(remoteId);
      } finally {
        unsubscribe();
      }
      const after = controller.rootStore.getSnapshot();
      if (after.threadId !== remoteId)
        throw new Error("Thread state refresh unavailable.");
      // SDK hydrate intentionally resolves a state 404 without changing error.
      // A concurrent matching failed read poisons this receipt conservatively;
      // another 2xx must never conceal it. The SDK still owns body decoding.
      if (
        !receivedState ||
        failedState ||
        (after.error != null && after.error !== previousError)
      )
        throw new Error("Thread state refresh failed.");
      completedRefetches.set(controller, {
        promise: controller.hydrationPromise,
        threadId: remoteId,
        error: after.error,
      });
      return;
    }
    const state = runtime.thread.getState();
    const composer = runtime.thread.composer.getState();
    const editing = state.messages.some(
      (message) =>
        runtime.thread.getMessageById(message.id).composer.getState().isEditing,
    );
    if (
      state.isRunning ||
      state.voice ||
      state.speech ||
      editing ||
      composer.text ||
      composer.attachments.length ||
      composer.dictation ||
      composer.quote ||
      composer.queue.length ||
      composer.submission ||
      composer.inTransit?.length
    ) {
      throw new Error("Thread state refresh requires an idle runtime.");
    }
    await runtime.threads.reloadMainThread();
  }, [controller, remoteId, runtime, connection]);
}
