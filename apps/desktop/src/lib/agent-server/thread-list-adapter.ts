import { createAssistantStream, type AssistantStream } from "assistant-stream";
import type {
  RemoteThreadListAdapter,
  ThreadMessage,
} from "@assistant-ui/react";
import { Client, type Thread } from "@langchain/langgraph-sdk";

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
  client?: Pick<Client, "threads">;
  onListStatusChange?: (status: ThreadListRequestStatus) => void;
};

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

export function createThreadTitle(messages: readonly ThreadMessage[]): string {
  const firstUserMessage = messages.find((message) => message.role === "user");
  const text = firstUserMessage
    ? getThreadText(firstUserMessage).replace(/\s+/gu, " ").trim()
    : "";

  if (!text) return NEW_THREAD_TITLE;
  return `${takeFirstGraphemes(text, 12)}…`;
}

function getMetadataValue(thread: Thread, key: string): unknown {
  return thread.metadata?.[key];
}

function getTitle(thread: Thread): string {
  const title = getMetadataValue(thread, "opendesign_title");
  return typeof title === "string" && title.length > 0
    ? title
    : NEW_THREAD_TITLE;
}

function getLastMessageAt(thread: Thread): Date | undefined {
  const date = new Date(thread.updated_at);
  return Number.isNaN(date.getTime()) ? undefined : date;
}

function toRemoteThreadMetadata(thread: Thread): RemoteThreadMetadata {
  return {
    remoteId: thread.thread_id,
    externalId: thread.thread_id,
    status:
      getMetadataValue(thread, "opendesign_archived") === true
        ? "archived"
        : "regular",
    title: getTitle(thread),
    lastMessageAt: getLastMessageAt(thread),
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
  client = new Client({ apiUrl }),
  onListStatusChange,
}: CreateRemoteThreadListAdapterOptions): RemoteThreadListAdapter {
  const threads = client.threads;
  const initializations = new Map<
    string,
    Promise<{ remoteId: string; externalId: string }>
  >();
  const remoteThreadIds = new Map<string, string>();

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
            opendesign_title: NEW_THREAD_TITLE,
            opendesign_archived: false,
          },
        })
        .then((thread) => {
          remoteThreadIds.set(threadId, thread.thread_id);
          return {
            remoteId: thread.thread_id,
            externalId: thread.thread_id,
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
      return toRemoteThreadMetadata(await threads.get(threadId));
    },

    async rename(remoteId, newTitle) {
      await threads.update(remoteId, {
        metadata: { opendesign_title: newTitle },
      });
    },

    async archive(remoteId) {
      await threads.update(remoteId, {
        metadata: { opendesign_archived: true },
      });
    },

    async unarchive(remoteId) {
      await threads.update(remoteId, {
        metadata: { opendesign_archived: false },
      });
    },

    async delete(remoteId) {
      await threads.delete(remoteId);
    },

    async generateTitle(remoteId, messages): Promise<AssistantStream> {
      const title = createThreadTitle(messages);
      return createAssistantStream(async (controller) => {
        controller.appendText(title);
        // Publish the local title immediately. LangGraph may serialize a
        // metadata update behind an active run, but it must not delay the
        // assistant-ui title stream.
        controller.close();
        await threads.update(remoteId, {
          metadata: { opendesign_title: title },
        });
      });
    },
  };
}
