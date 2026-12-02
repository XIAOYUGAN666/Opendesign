import { createAssistantStream, type AssistantStream } from "assistant-stream";
import type {
  RemoteThreadListAdapter,
  ThreadMessage,
} from "@assistant-ui/react";
import { Client, type Thread } from "@langchain/langgraph-sdk";
import { getAgentServerFetch } from "@/lib/backend/transport/http-transport";

import type {
  WorkspaceDraftSelection,
  WorkspaceSelectionPort,
} from "@/features/workspaces/workspace-selection-store";

import {
  NEW_THREAD_TITLE,
  createThreadTitle,
  hasThreadTitle,
} from "@/features/chat/threads/thread-title";

export { NEW_THREAD_TITLE, createThreadTitle, hasThreadTitle };

export const THREAD_LIST_PAGE_SIZE = 20;
export const THREAD_LIST_QUERY_SIZE = THREAD_LIST_PAGE_SIZE + 1;

export type ThreadListRequestStatus = "idle" | "loading" | "ready" | "error";

type LangGraphThreadsClient = Client["threads"];
type RemoteThreadMetadata = Awaited<
  ReturnType<RemoteThreadListAdapter["list"]>
>["threads"][number];

type CreateRemoteThreadListAdapterOptions = {
  apiUrl: string;
  assistantId: string;
  uiAccessToken: string;
  selection: WorkspaceSelectionPort;
  client?: Pick<Client, "threads">;
  onListStatusChange?: (status: ThreadListRequestStatus) => void;
  initializePermissionSelection?: (
    localId: string,
    remoteId: string,
  ) => Promise<void>;
};

export type ThreadAdapterErrorCategory =
  | "WORKSPACE_REQUIRED"
  | "THREAD_WORKSPACE_MISMATCH"
  | "WORKSPACE_BINDING_CHANGED"
  | "UNAUTHORIZED"
  | "CONTRACT_VIOLATION";

export class ThreadAdapterError extends Error {
  readonly category: ThreadAdapterErrorCategory;

  constructor(category: ThreadAdapterErrorCategory) {
    super(category);
    this.name = "ThreadAdapterError";
    this.category = category;
  }
}

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu;

function createRemoteThreadId(localThreadId: string): string {
  if (UUID_PATTERN.test(localThreadId)) return localThreadId;

  const randomUUID = globalThis.crypto?.randomUUID;
  if (!randomUUID) {
    throw new Error("Secure UUID generation is unavailable.");
  }

  return randomUUID.call(globalThis.crypto);
}

function getMetadataValue(thread: Thread, key: string): unknown {
  return thread.metadata?.[key];
}

function isWorkspaceId(value: unknown): value is string {
  return typeof value === "string" && UUID_PATTERN.test(value);
}

function isBindingVersion(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value > 0;
}

function getWorkspaceBinding(thread: Thread): WorkspaceDraftSelection | null {
  const workspaceId = getMetadataValue(thread, "workspace_id");
  const workspaceBindingVersion = getMetadataValue(
    thread,
    "workspace_binding_version",
  );

  if (workspaceId === undefined && workspaceBindingVersion === undefined) {
    return null;
  }

  if (
    !isWorkspaceId(workspaceId) ||
    !isBindingVersion(workspaceBindingVersion)
  ) {
    throw new ThreadAdapterError("CONTRACT_VIOLATION");
  }

  return { workspaceId, workspaceBindingVersion };
}

function sameWorkspaceBinding(
  left: WorkspaceDraftSelection | null,
  right: WorkspaceDraftSelection,
): boolean {
  return (
    left?.workspaceId === right.workspaceId &&
    left.workspaceBindingVersion === right.workspaceBindingVersion
  );
}

function assertWorkspaceBinding(
  thread: Thread,
  expected: WorkspaceDraftSelection,
): void {
  if (!sameWorkspaceBinding(getWorkspaceBinding(thread), expected)) {
    throw new ThreadAdapterError("THREAD_WORKSPACE_MISMATCH");
  }
}

function getTitle(thread: Thread): string | undefined {
  const title = getMetadataValue(thread, "title");
  if (!hasThreadTitle(title)) return undefined;
  const cleaned = title
    .replace(/[…]+$/u, "")
    .replace(/\.{3,}$/u, "")
    .trim();
  return hasThreadTitle(cleaned) ? cleaned : undefined;
}

function getCreatedAt(thread: Thread): Date | undefined {
  const date = new Date(thread.created_at);
  return Number.isNaN(date.getTime()) ? undefined : date;
}

function getLastMessageAt(thread: Thread): Date | undefined {
  const date = new Date(thread.updated_at);
  return Number.isNaN(date.getTime()) ? undefined : date;
}

function toRemoteThreadMetadata(thread: Thread): RemoteThreadMetadata {
  const binding = getWorkspaceBinding(thread);
  const custom: Record<string, unknown> = {};
  if (binding) {
    custom.workspaceId = binding.workspaceId;
    custom.workspaceBindingVersion = binding.workspaceBindingVersion;
  }
  const createdAt = getCreatedAt(thread);
  if (createdAt) {
    custom.createdAt = createdAt.toISOString();
  }

  return {
    remoteId: thread.thread_id,
    externalId: thread.thread_id,
    status:
      getMetadataValue(thread, "archived") === true ? "archived" : "regular",
    title: getTitle(thread),
    lastMessageAt: getLastMessageAt(thread),
    custom,
  };
}

function parseOffsetCursor(cursor: string | undefined): number {
  if (cursor === undefined) return 0;

  const offset = Number(cursor);
  if (!Number.isSafeInteger(offset) || offset < 0) {
    throw new Error("Invalid thread list cursor.");
  }

  return offset;
}

function makeThreadListQuery(
  assistantId: string,
  offset: number,
): Parameters<LangGraphThreadsClient["search"]>[0] {
  return {
    metadata: { graph_id: assistantId },
    limit: THREAD_LIST_QUERY_SIZE,
    offset,
    sortBy: "created_at",
    sortOrder: "desc",
    select: [
      "thread_id",
      "created_at",
      "updated_at",
      "state_updated_at",
      "metadata",
      "status",
    ],
  };
}

export function createRemoteThreadListAdapter({
  apiUrl,
  assistantId,
  uiAccessToken,
  selection,
  client = new Client({
    apiUrl,
    defaultHeaders: { Authorization: `Bearer ${uiAccessToken}` },
    callerOptions: {
      fetch: getAgentServerFetch({
        agentServerUrl: apiUrl,
        assistantId: "agent",
        uiAccessToken,
      }),
    },
  }),
  onListStatusChange,
  initializePermissionSelection,
}: CreateRemoteThreadListAdapterOptions): RemoteThreadListAdapter {
  const threads = client.threads;
  const initializations = new Map<
    string,
    Promise<{ remoteId: string; externalId: string }>
  >();
  const remoteThreadIds = new Map<string, string>();
  const knownTitles = new Map<string, string | undefined>();
  const titleGenerations = new Map<string, Promise<string | undefined>>();

  const rememberTitle = (thread: Thread) => {
    const title = getTitle(thread);
    knownTitles.set(thread.thread_id, title);
    return title;
  };

  const reportListStatus = (status: ThreadListRequestStatus) => {
    onListStatusChange?.(status);
  };

  return {
    async list(params) {
      const firstPage = params?.after === undefined;
      if (firstPage) reportListStatus("loading");
      try {
        const offset = parseOffsetCursor(params?.after);
        const response = await threads.search(
          makeThreadListQuery(assistantId, offset),
        );
        const graphThreads = response.filter(
          (thread) => thread.metadata?.graph_id === assistantId,
        );
        const page = graphThreads.slice(0, THREAD_LIST_PAGE_SIZE);
        page.forEach(rememberTitle);

        if (firstPage) reportListStatus("ready");
        return {
          threads: page.map(toRemoteThreadMetadata),
          ...(graphThreads.length > THREAD_LIST_PAGE_SIZE
            ? { nextCursor: String(offset + THREAD_LIST_PAGE_SIZE) }
            : {}),
        };
      } catch (error) {
        reportListStatus("error");
        throw error;
      }
    },

    async initialize(threadId) {
      const existingInitialization = initializations.get(threadId);
      if (existingInitialization) return existingInitialization;

      const binding = selection.getForInitialize(threadId);
      if (!binding) {
        throw new ThreadAdapterError("WORKSPACE_REQUIRED");
      }

      // assistant-ui local IDs are intentionally not sent to LangGraph because
      // LangGraph validates thread_id as a UUID. Keep the generated ID stable
      // so a retry can safely reuse `ifExists: "do_nothing"`.
      const remoteThreadId =
        remoteThreadIds.get(threadId) ?? createRemoteThreadId(threadId);
      remoteThreadIds.set(threadId, remoteThreadId);

      const initialization = threads
        .create({
          threadId: remoteThreadId,
          graphId: assistantId,
          ifExists: "do_nothing",
          metadata: {
            graph_id: assistantId,
            workspace_id: binding.workspaceId,
            workspace_binding_version: binding.workspaceBindingVersion,
            archived: false,
          },
        })
        .then(async (thread) => {
          let validatedThread = thread;
          try {
            assertWorkspaceBinding(validatedThread, binding);
          } catch (error) {
            if (
              !(error instanceof ThreadAdapterError) ||
              error.category !== "THREAD_WORKSPACE_MISMATCH"
            ) {
              throw error;
            }
            // `ifExists: do_nothing` may return an older row. Re-read the
            // authoritative row before deciding whether this local thread can
            // be bound to it.
            validatedThread = await threads.get(thread.thread_id);
            assertWorkspaceBinding(validatedThread, binding);
          }

          await initializePermissionSelection?.(
            threadId,
            validatedThread.thread_id,
          );
          remoteThreadIds.set(threadId, validatedThread.thread_id);
          rememberTitle(validatedThread);
          selection.bindRemote(threadId, validatedThread.thread_id, binding);
          return {
            remoteId: validatedThread.thread_id,
            externalId: validatedThread.thread_id,
          };
        })
        .catch((error) => {
          initializations.delete(threadId);
          throw error;
        });

      initializations.set(threadId, initialization);
      return initialization;
    },

    async fetch(threadId) {
      const thread = await threads.get(threadId);
      rememberTitle(thread);
      return toRemoteThreadMetadata(thread);
    },

    async rename(remoteId, newTitle) {
      await threads.update(remoteId, {
        metadata: { title: newTitle },
      });
      knownTitles.set(
        remoteId,
        hasThreadTitle(newTitle) ? newTitle : undefined,
      );
    },

    async archive(remoteId) {
      await threads.update(remoteId, {
        metadata: { archived: true },
      });
    },

    async unarchive(remoteId) {
      await threads.update(remoteId, {
        metadata: { archived: false },
      });
    },

    async delete(remoteId) {
      await threads.delete(remoteId);
    },

    async generateTitle(remoteId, messages): Promise<AssistantStream> {
      const proposedTitle = createThreadTitle(messages);
      if (!proposedTitle) {
        return createAssistantStream(async () => undefined);
      }

      const titleGeneration =
        titleGenerations.get(remoteId) ??
        (() => {
          const generation = (async () => {
            let existingTitle = knownTitles.get(remoteId);
            if (!knownTitles.has(remoteId)) {
              existingTitle = rememberTitle(await threads.get(remoteId));
            }

            if (hasThreadTitle(existingTitle)) return undefined;

            await threads.update(remoteId, {
              metadata: { title: proposedTitle },
            });
            knownTitles.set(remoteId, proposedTitle);
            return proposedTitle;
          })().finally(() => titleGenerations.delete(remoteId));
          titleGenerations.set(remoteId, generation);
          return generation;
        })();

      return createAssistantStream(async (controller) => {
        const title = await titleGeneration;
        if (title) controller.appendText(title);
      });
    },
  };
}
