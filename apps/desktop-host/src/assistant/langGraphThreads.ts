import type {
  RemoteThreadListAdapter,
  ThreadMessage,
} from "@assistant-ui/react";
import type {
  LangChainMessage,
  LangGraphInterruptState,
} from "@assistant-ui/react-langgraph";
import { createAssistantStream } from "assistant-stream";

const THREAD_PAGE_SIZE = 50;
const OWNERSHIP_METADATA_KEY = "opendesign_assistant";
const TITLE_FALLBACK_LIMIT = 40;

type RemoteThreadMetadata = Awaited<ReturnType<RemoteThreadListAdapter["fetch"]>>;
type RemoteThreadIdFactory = () => string;

type LangGraphThread = {
  created_at?: string;
  metadata?: unknown;
  state_updated_at?: string;
  thread_id: string;
  updated_at?: string;
};

type LangGraphThreadSelectField =
  | "thread_id"
  | "created_at"
  | "updated_at"
  | "state_updated_at"
  | "metadata";

type LangGraphThreadListClient = {
  threads: {
    create?: (payload: {
      ifExists: "do_nothing";
      metadata: Record<string, unknown>;
      threadId: string;
    }) => Promise<LangGraphThread>;
    delete?: (threadId: string) => Promise<void>;
    get?: (threadId: string) => Promise<LangGraphThread>;
    search?: (query: {
      limit: number;
      metadata: Record<string, unknown>;
      offset: number;
      select: LangGraphThreadSelectField[];
      sortBy: "updated_at";
      sortOrder: "desc";
    }) => Promise<LangGraphThread[]>;
    update?: (
      threadId: string,
      payload: { metadata: Record<string, unknown>; returnMinimal: true },
    ) => Promise<unknown>;
  };
  runs?: {
    wait?: (
      threadId: null,
      assistantId: string,
      payload: { input: { messages: LangChainTitleMessage[] } },
    ) => Promise<unknown>;
  };
};

type LangChainTitleMessage = {
  content: string;
  type: "ai" | "human" | "system";
};

const THREAD_SELECT_FIELDS: LangGraphThreadSelectField[] = [
  "thread_id",
  "created_at",
  "updated_at",
  "state_updated_at",
  "metadata",
];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function normalizeMetadata(metadata: unknown): Record<string, unknown> {
  return isRecord(metadata) ? { ...metadata } : {};
}

function optionalDate(value: string | undefined) {
  if (!value) return undefined;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? undefined : date;
}

function optionalString(value: unknown) {
  return typeof value === "string" && value.trim() ? value : undefined;
}

function optionalCustom(value: unknown) {
  return isRecord(value) ? value : undefined;
}

export function toRemoteThreadMetadata(thread: LangGraphThread): RemoteThreadMetadata {
  const metadata = normalizeMetadata(thread.metadata);

  return {
    custom: optionalCustom(metadata.custom),
    externalId: thread.thread_id,
    lastMessageAt: optionalDate(thread.state_updated_at ?? thread.updated_at),
    remoteId: thread.thread_id,
    status: metadata.archived === true ? "archived" : "regular",
    title: optionalString(metadata.title),
  };
}

function isLangChainMessage(value: unknown): value is LangChainMessage {
  return (
    isRecord(value) &&
    typeof value.type === "string" &&
    ["ai", "human", "system", "tool"].includes(value.type) &&
    "content" in value
  );
}

export function messagesFromThreadState(state: unknown): LangChainMessage[] {
  if (!isRecord(state) || !isRecord(state.values)) return [];
  const messages = state.values.messages;
  if (!Array.isArray(messages)) return [];
  return messages.filter(isLangChainMessage);
}

export function interruptsFromThreadState(state: unknown): LangGraphInterruptState[] {
  if (!isRecord(state)) return [];
  const tasks = state.tasks;
  if (!Array.isArray(tasks)) return [];
  const interrupts = tasks.flatMap((task) => {
    if (!isRecord(task) || !Array.isArray(task.interrupts)) return [];
    return task.interrupts.filter(isRecord);
  });
  return interrupts;
}

function textFromMessage(message: ThreadMessage) {
  return message.content
    .filter((part) => part.type === "text")
    .map((part) => part.text)
    .join("\n")
    .trim();
}

function toLangChainTitleMessages(
  messages: readonly ThreadMessage[],
): LangChainTitleMessage[] {
  return messages.flatMap((message): LangChainTitleMessage[] => {
    const content = textFromMessage(message);
    if (!content) return [];
    if (message.role === "user") return [{ content, type: "human" }];
    if (message.role === "assistant") return [{ content, type: "ai" }];
    if (message.role === "system") return [{ content, type: "system" }];
    return [];
  });
}

function fallbackTitle(messages: readonly ThreadMessage[]) {
  const firstUser = messages.find((message) => message.role === "user");
  const text = firstUser ? textFromMessage(firstUser) : "";
  return text ? text.slice(0, TITLE_FALLBACK_LIMIT) : "New Chat";
}

function titleFromRunResult(result: unknown) {
  if (!isRecord(result)) return undefined;
  return optionalString(result.title);
}

async function updateThreadMetadata(
  client: LangGraphThreadListClient,
  remoteId: string,
  patch: Record<string, unknown>,
) {
  if (!client.threads.get || !client.threads.update) {
    throw new Error("LangGraph thread client does not support metadata updates.");
  }

  const current = await client.threads.get(remoteId);
  const metadata = normalizeMetadata(current.metadata);
  const next = { ...metadata, ...patch };

  for (const [key, value] of Object.entries(next)) {
    if (value === undefined) delete next[key];
  }

  await client.threads.update(remoteId, {
    metadata: next,
    returnMinimal: true,
  });
}

export function createLangGraphThreadListAdapter({
  assistantId,
  client,
  createRemoteThreadId = () => crypto.randomUUID(),
  titleAssistantId = "title",
}: {
  assistantId: string;
  client: LangGraphThreadListClient;
  createRemoteThreadId?: RemoteThreadIdFactory;
  titleAssistantId?: string;
}): RemoteThreadListAdapter {
  return {
    async list(params) {
      if (!client.threads.search) {
        throw new Error("LangGraph thread client does not support search.");
      }

      const offset = Number.parseInt(params?.after ?? "0", 10);
      const threads = await client.threads.search({
        limit: THREAD_PAGE_SIZE,
        metadata: { [OWNERSHIP_METADATA_KEY]: assistantId },
        offset: Number.isFinite(offset) ? offset : 0,
        select: THREAD_SELECT_FIELDS,
        sortBy: "updated_at",
        sortOrder: "desc",
      });

      return {
        nextCursor:
          threads.length === THREAD_PAGE_SIZE
            ? String((Number.isFinite(offset) ? offset : 0) + THREAD_PAGE_SIZE)
            : undefined,
        threads: threads.map(toRemoteThreadMetadata),
      };
    },

    async initialize() {
      if (!client.threads.create) {
        throw new Error("LangGraph thread client does not support creation.");
      }

      const remoteThreadId = createRemoteThreadId();
      const thread = await client.threads.create({
        ifExists: "do_nothing",
        metadata: {
          archived: false,
          [OWNERSHIP_METADATA_KEY]: assistantId,
        },
        threadId: remoteThreadId,
      });
      return {
        externalId: thread.thread_id,
        remoteId: thread.thread_id,
      };
    },

    async fetch(threadId) {
      if (!client.threads.get) {
        throw new Error("LangGraph thread client does not support fetching.");
      }

      return toRemoteThreadMetadata(await client.threads.get(threadId));
    },

    async rename(remoteId, newTitle) {
      await updateThreadMetadata(client, remoteId, { title: newTitle });
    },

    async updateCustom(remoteId, custom) {
      await updateThreadMetadata(client, remoteId, { custom });
    },

    async archive(remoteId) {
      await updateThreadMetadata(client, remoteId, { archived: true });
    },

    async unarchive(remoteId) {
      await updateThreadMetadata(client, remoteId, { archived: false });
    },

    async delete(remoteId) {
      if (!client.threads.delete) {
        throw new Error("LangGraph thread client does not support deletion.");
      }

      await client.threads.delete(remoteId);
    },

    async generateTitle(remoteId, messages) {
      const titleMessages = toLangChainTitleMessages(messages);
      const result = await client.runs?.wait?.(null, titleAssistantId, {
        input: { messages: titleMessages },
      });
      const title = titleFromRunResult(result) ?? fallbackTitle(messages);
      await updateThreadMetadata(client, remoteId, { title });

      return createAssistantStream((controller) => {
        controller.appendText(title);
      });
    },
  };
}
