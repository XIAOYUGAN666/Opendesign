import { createAssistantStream, type AssistantStream } from "assistant-stream";
import type {
  RemoteThreadListAdapter,
  ThreadMessage,
} from "@assistant-ui/react";
import { Client, type Thread } from "@langchain/langgraph-sdk";

import type {
  ProjectDraftSelection,
  ProjectSelectionPort,
} from "@/lib/projects/project-selection-store";

export const THREAD_LIST_PAGE_SIZE = 20;
export const THREAD_LIST_QUERY_SIZE = THREAD_LIST_PAGE_SIZE + 1;
export const NEW_THREAD_TITLE = "新对话…";

export type ThreadListRequestStatus = "idle" | "loading" | "ready" | "error";

type LangGraphThreadsClient = Client["threads"];
type RemoteThreadMetadata = Awaited<
  ReturnType<RemoteThreadListAdapter["list"]>
>["threads"][number];

type CreateRemoteThreadListAdapterOptions = {
  apiUrl: string;
  assistantId: string;
  uiAccessToken: string;
  selection: ProjectSelectionPort;
  client?: Pick<Client, "threads">;
  onListStatusChange?: (status: ThreadListRequestStatus) => void;
};

export type ThreadAdapterErrorCategory =
  | "PROJECT_REQUIRED"
  | "THREAD_PROJECT_MISMATCH"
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

type GraphemeSegmenter = new (
  locales?: string | string[],
  options?: { granularity: "grapheme" },
) => {
  segment(input: string): Iterable<{ segment: string }>;
};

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

function getThreadText(message: ThreadMessage): string {
  return message.content
    .filter(
      (
        part,
      ): part is Extract<ThreadMessage["content"][number], { type: "text" }> =>
        part.type === "text" && typeof part.text === "string",
    )
    .map((part) => part.text)
    .join("");
}

function takeFirstGraphemes(value: string, limit: number): string {
  const intlWithSegmenter = Intl as typeof Intl & {
    Segmenter?: GraphemeSegmenter;
  };
  const Segmenter = intlWithSegmenter.Segmenter;

  if (Segmenter) {
    return Array.from(
      new Segmenter("zh-CN", { granularity: "grapheme" }).segment(value),
      (part) => part.segment,
    )
      .slice(0, limit)
      .join("");
  }

  return Array.from(value).slice(0, limit).join("");
}

export function createThreadTitle(
  messages: readonly ThreadMessage[],
): string | undefined {
  const firstUserMessage = messages.find((message) => message.role === "user");
  const text = firstUserMessage
    ? getThreadText(firstUserMessage).replace(/\s+/gu, " ").trim()
    : "";

  if (!text) return undefined;
  return `${takeFirstGraphemes(text, 12)}…`;
}

function getMetadataValue(thread: Thread, key: string): unknown {
  return thread.metadata?.[key];
}

function isProjectId(value: unknown): value is string {
  return typeof value === "string" && UUID_PATTERN.test(value);
}

function isBindingVersion(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value > 0;
}

function getProjectBinding(thread: Thread): ProjectDraftSelection | null {
  const projectId = getMetadataValue(thread, "project_id");
  const workspaceBindingVersion = getMetadataValue(
    thread,
    "workspace_binding_version",
  );

  if (projectId === undefined && workspaceBindingVersion === undefined) {
    return null;
  }

  if (!isProjectId(projectId) || !isBindingVersion(workspaceBindingVersion)) {
    throw new ThreadAdapterError("CONTRACT_VIOLATION");
  }

  return { projectId, workspaceBindingVersion };
}

function sameProjectBinding(
  left: ProjectDraftSelection | null,
  right: ProjectDraftSelection,
): boolean {
  return (
    left?.projectId === right.projectId &&
    left.workspaceBindingVersion === right.workspaceBindingVersion
  );
}

function assertProjectBinding(
  thread: Thread,
  expected: ProjectDraftSelection,
): void {
  if (!sameProjectBinding(getProjectBinding(thread), expected)) {
    throw new ThreadAdapterError("THREAD_PROJECT_MISMATCH");
  }
}

export function hasThreadTitle(title: unknown): title is string {
  const normalizedTitle = typeof title === "string" ? title.trim() : "";
  return (
    typeof title === "string" &&
    normalizedTitle.length > 0 &&
    normalizedTitle !== NEW_THREAD_TITLE
  );
}

function getTitle(thread: Thread): string | undefined {
  const title = getMetadataValue(thread, "title");
  return hasThreadTitle(title) ? title : undefined;
}

function getLastMessageAt(thread: Thread): Date | undefined {
  const date = new Date(thread.updated_at);
  return Number.isNaN(date.getTime()) ? undefined : date;
}

function toRemoteThreadMetadata(thread: Thread): RemoteThreadMetadata {
  const binding = getProjectBinding(thread);
  const custom: Record<string, unknown> = {};
  if (binding) {
    custom.projectId = binding.projectId;
    custom.workspaceBindingVersion = binding.workspaceBindingVersion;
  } else {
    custom.migrationState = "pending";
  }

  if (getMetadataValue(thread, "migration_state") === "pending") {
    custom.migrationState = "pending";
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
    sortBy: "updated_at",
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
  }),
  onListStatusChange,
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
      reportListStatus("loading");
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

        reportListStatus("ready");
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
        throw new ThreadAdapterError("PROJECT_REQUIRED");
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
            project_id: binding.projectId,
            workspace_binding_version: binding.workspaceBindingVersion,
            archived: false,
          },
        })
        .then(async (thread) => {
          let validatedThread = thread;
          try {
            assertProjectBinding(validatedThread, binding);
          } catch (error) {
            if (
              !(error instanceof ThreadAdapterError) ||
              error.category !== "THREAD_PROJECT_MISMATCH"
            ) {
              throw error;
            }
            // `ifExists: do_nothing` may return an older row. Re-read the
            // authoritative row before deciding whether this local thread can
            // be bound to it.
            validatedThread = await threads.get(thread.thread_id);
            assertProjectBinding(validatedThread, binding);
          }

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
