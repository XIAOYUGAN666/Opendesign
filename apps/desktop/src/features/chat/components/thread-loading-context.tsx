"use client";

import { createContext, useContext } from "react";
import type {
  ThreadLoadPhase,
  ThreadLoadSnapshot,
} from "@/features/chat/threads/thread-load-state";
import type { EndTaskState } from "@/features/plugins/agent-client";

export type EndTaskRecovery = {
  readonly state: null | "loading" | "failed" | EndTaskState;
  readonly confirmEnded: (requestId: string) => void;
};
export type ThreadLoadingContextValue = {
  readonly state: ThreadLoadSnapshot;
  readonly attempt: number;
  readonly requiresRecovery: boolean;
  readonly reportApproval: (threadId: string, phase: ThreadLoadPhase) => void;
  readonly recovery: EndTaskRecovery;
  readonly selectThread: (id: string) => Promise<void>;
  readonly newThread: () => Promise<void>;
  readonly retry: () => void;
};
export const ThreadLoadingContext =
  createContext<ThreadLoadingContextValue | null>(null);
export const useThreadLoading = () => useContext(ThreadLoadingContext);
