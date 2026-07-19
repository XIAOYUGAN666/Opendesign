import type { RemoteThreadListAdapter } from "@assistant-ui/react";
import { Client } from "@langchain/langgraph-sdk";
import type { Metadata } from "@langchain/langgraph-sdk";
import { THREAD_TITLE_MAX_LENGTH } from "@/assistant/threadCatalogMetadata";

export const OPENDESIGN_THREAD_METADATA_KEY = "opendesign_thread_list";

const DEFAULT_PAGE_SIZE = 50;
const THREAD_SELECT_FIELDS = [
  "thread_id",
  "created_at",
  "updated_at",
  "state_updated_at",
  "metadata",
] as const;

type LangGraphThreadListThread = {
  created_at?: string | null;
  metadata?: Metadata;
  state_updated_at?: string | null;
  thread_id: string;
  updated_at?: string | null;
};

type LangGraphThreadSearchQuery = {
  limit?: number;
  metadata?: Metadata;
  offset?: number;
  select?: readonly (typeof THREAD_SELECT_FIELDS)[number][];
  sortBy?: "state_updated_at";
  sortOrder?: "desc";
};

export type LangGraphThreadListClient = {
  threads: {
    create(payload?: {
      ifExists?: "raise" | "do_nothing";
      graphId?: string;
      metadata?: Metadata;
      threadId?: string;
    }): Promise<LangGraphThreadListThread>;
    delete(threadId: string): Promise<void>;
    get(threadId: string): Promise<LangGraphThreadListThread>;
    search(query?: LangGraphThreadSearchQuery): Promise<LangGraphThreadListThread[]>;
    update(
      threadId: string,
      payload: {
        metadata?: Metadata;
        returnMinimal: true;
      },
    ): Promise<unknown>;
  };
};

type LangGraphThreadListAdapterOptions = {
  apiUrl?: string;
  assistantId: string;
  client?: LangGraphThreadListClient;
  consumePendingLangGraphThreadId?: () => string | undefined;
  pageSize?: number;
};

type RemoteThreadMetadata = Awaited<ReturnType<RemoteThreadListAdapter["fetch"]>>;
type AssistantStream = Awaited<
  ReturnType<RemoteThreadListAdapter["generateTitle"]>
>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function metadataRecord(metadata: Metadata): Record<string, unknown> {
  return isRecord(metadata) ? { ...metadata } : {};
}

function parseDate(value: string | null | undefined): Date | undefined {
  if (!value) return undefined;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? undefined : date;
}

function parseOffset(cursor: string | undefined): number {
  if (!cursor) return 0;
  const offset = Number.parseInt(cursor, 10);
  return Number.isFinite(offset) && offset >= 0 ? offset : 0;
}

function toRemoteThreadMetadata(
  thread: LangGraphThreadListThread,
): RemoteThreadMetadata {
  const metadata = metadataRecord(thread.metadata);
  const title = typeof metadata.title === "string" ? metadata.title : undefined;
  const custom = isRecord(metadata.custom) ? metadata.custom : undefined;
  const lastMessageAt = parseDate(
    thread.state_updated_at ?? thread.updated_at ?? thread.created_at,
  );

  return {
    ...(custom ? { custom } : {}),
    externalId: thread.thread_id,
    ...(lastMessageAt ? { lastMessageAt } : {}),
    remoteId: thread.thread_id,
    status: metadata.archived === true ? "archived" : "regular",
    ...(title ? { title } : {}),
  };
}

function createInitialMetadata(assistantId: string): Record<string, unknown> {
  return {
    [OPENDESIGN_THREAD_METADATA_KEY]: true,
    assistant_id: assistantId,
  };
}

async function adoptExistingThread(
  client: LangGraphThreadListClient,
  threadId: string,
  assistantId: string,
) {
  await client.threads.create({
    graphId: assistantId,
    ifExists: "do_nothing",
    metadata: createInitialMetadata(assistantId),
    threadId,
  });
  await updateThreadMetadata(client, threadId, () => {});
  return {
    externalId: threadId,
    remoteId: threadId,
  };
}

async function updateThreadMetadata(
  client: LangGraphThreadListClient,
  threadId: string,
  update: (metadata: Record<string, unknown>) => void,
) {
  const thread = await client.threads.get(threadId);
  const metadata = metadataRecord(thread.metadata);
  metadata[OPENDESIGN_THREAD_METADATA_KEY] = true;
  update(metadata);
  await client.threads.update(threadId, {
    metadata,
    returnMinimal: true,
  });
}

function textFromContent(content: unknown): string {
  if (typeof content === "string") return content;
  if (!Array.isArray(content)) return "";

  return content
    .map((part) => {
      if (typeof part === "string") return part;
      if (!isRecord(part)) return "";
      if (part.type === "text" && typeof part.text === "string") {
        return part.text;
      }
      return "";
    })
    .join(" ");
}

function titleFromMessages(messages: readonly unknown[]): string | undefined {
  for (const message of messages) {
    if (!isRecord(message)) continue;
    const text = textFromContent(message.content).replace(/\s+/g, " ").trim();
    if (!text) continue;
    return text.length > THREAD_TITLE_MAX_LENGTH
      ? `${text.slice(0, THREAD_TITLE_MAX_LENGTH - 3).trimEnd()}...`
      : text;
  }
  return undefined;
}

function createTitleStream(title: string | undefined): AssistantStream {
  return new ReadableStream({
    start(controller) {
      if (title) {
        controller.enqueue({
          path: [0],
          part: { type: "text" },
          type: "part-start",
        });
        controller.enqueue({
          path: [0],
          textDelta: title,
          type: "text-delta",
        });
        controller.enqueue({
          path: [0],
          type: "part-finish",
        });
      }
      controller.close();
    },
  }) as AssistantStream;
}

export function createLangGraphThreadListAdapter({
  apiUrl,
  assistantId,
  client,
  consumePendingLangGraphThreadId,
  pageSize = DEFAULT_PAGE_SIZE,
}: LangGraphThreadListAdapterOptions): RemoteThreadListAdapter {
  const langGraphClient =
    client ?? (new Client({ apiUrl }) as unknown as LangGraphThreadListClient);

  return {
    async list(params) {
      const offset = parseOffset(params?.after);
      const threads = await langGraphClient.threads.search({
        limit: pageSize,
        metadata: { graph_id: assistantId },
        offset,
        select: THREAD_SELECT_FIELDS,
        sortBy: "state_updated_at",
        sortOrder: "desc",
      });

      return {
        ...(threads.length === pageSize
          ? { nextCursor: String(offset + pageSize) }
          : {}),
        threads: threads.map(toRemoteThreadMetadata),
      };
    },
    async initialize() {
      const pendingLangGraphThreadId = consumePendingLangGraphThreadId?.();
      if (pendingLangGraphThreadId) {
        return adoptExistingThread(
          langGraphClient,
          pendingLangGraphThreadId,
          assistantId,
        );
      }

      const thread = await langGraphClient.threads.create({
        graphId: assistantId,
        metadata: createInitialMetadata(assistantId),
      });
      return {
        externalId: thread.thread_id,
        remoteId: thread.thread_id,
      };
    },
    async fetch(threadId) {
      return toRemoteThreadMetadata(await langGraphClient.threads.get(threadId));
    },
    async rename(remoteId, title) {
      await updateThreadMetadata(langGraphClient, remoteId, (metadata) => {
        metadata.title = title;
      });
    },
    async archive(remoteId) {
      await updateThreadMetadata(langGraphClient, remoteId, (metadata) => {
        metadata.archived = true;
      });
    },
    async unarchive(remoteId) {
      await updateThreadMetadata(langGraphClient, remoteId, (metadata) => {
        metadata.archived = false;
      });
    },
    async updateCustom(remoteId, custom) {
      await updateThreadMetadata(langGraphClient, remoteId, (metadata) => {
        if (custom === undefined) {
          delete metadata.custom;
        } else {
          metadata.custom = custom;
        }
      });
    },
    async delete(remoteId) {
      await langGraphClient.threads.delete(remoteId);
    },
    async generateTitle(remoteId, messages) {
      const title = titleFromMessages(messages);
      if (title) {
        await updateThreadMetadata(langGraphClient, remoteId, (metadata) => {
          metadata.title = title;
        });
      }
      return createTitleStream(title);
    },
  };
}
