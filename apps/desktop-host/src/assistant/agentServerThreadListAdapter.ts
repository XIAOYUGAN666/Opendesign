import type { RemoteThreadListAdapter } from "@assistant-ui/react";
import type { Client, Thread } from "@langchain/langgraph-sdk";
import { createAssistantStream } from "assistant-stream";
import {
  THREAD_ARCHIVED_METADATA_KEY,
  THREAD_CUSTOM_METADATA_KEY,
  THREAD_TITLE_METADATA_KEY,
  deriveThreadTitle,
  readThreadCatalogCustom,
  readThreadCatalogTitle,
  readThreadIsArchived,
} from "./threadCatalogMetadata";

type ThreadsClient = Pick<
  Client["threads"],
  "search" | "get" | "create" | "update" | "delete"
>;

type AdapterOptions = {
  graphId: string;
  pageSize?: number;
};

type RemoteThreadMetadata = Awaited<
  ReturnType<RemoteThreadListAdapter["fetch"]>
>;

const encodeCursor = (offset: number) => `offset:${offset}`;

function decodeCursor(cursor: string | undefined): number {
  if (cursor === undefined) return 0;

  const match = /^offset:(\d+)$/.exec(cursor);
  if (!match) throw new Error("Invalid Agent Server thread cursor");

  return Number(match[1]);
}

function isNotFound(error: unknown): boolean {
  if (typeof error !== "object" || error === null) return false;

  const candidate = error as {
    status?: unknown;
    response?: { status?: unknown };
  };
  return candidate.status === 404 || candidate.response?.status === 404;
}

function mapThread(thread: Thread): RemoteThreadMetadata {
  const metadata = thread.metadata ?? {};

  return {
    remoteId: thread.thread_id,
    externalId: thread.thread_id,
    status: readThreadIsArchived(metadata) ? "archived" : "regular",
    title: readThreadCatalogTitle(metadata),
    lastMessageAt: new Date(thread.state_updated_at || thread.updated_at),
    custom: readThreadCatalogCustom(metadata),
  };
}

export function createAgentServerThreadListAdapter(
  threads: ThreadsClient,
  { graphId, pageSize = 20 }: AdapterOptions,
): RemoteThreadListAdapter {
  return {
    async list({ after } = {}) {
      const offset = decodeCursor(after);
      const rows = await threads.search({
        metadata: { graph_id: graphId },
        limit: pageSize + 1,
        offset,
        sortBy: "updated_at",
        sortOrder: "desc",
      });

      return {
        threads: rows.slice(0, pageSize).map(mapThread),
        ...(rows.length > pageSize
          ? { nextCursor: encodeCursor(offset + pageSize) }
          : {}),
      };
    },

    async initialize() {
      const thread = await threads.create({
        graphId,
        metadata: { [THREAD_ARCHIVED_METADATA_KEY]: false },
      });
      return {
        remoteId: thread.thread_id,
        externalId: thread.thread_id,
      };
    },

    async fetch(threadId) {
      return mapThread(await threads.get(threadId));
    },

    async rename(remoteId, newTitle) {
      await threads.update(remoteId, {
        metadata: { [THREAD_TITLE_METADATA_KEY]: newTitle },
      });
    },

    async updateCustom(remoteId, custom) {
      await threads.update(remoteId, {
        metadata: { [THREAD_CUSTOM_METADATA_KEY]: custom ?? null },
      });
    },

    async archive(remoteId) {
      await threads.update(remoteId, {
        metadata: { [THREAD_ARCHIVED_METADATA_KEY]: true },
      });
    },

    async unarchive(remoteId) {
      await threads.update(remoteId, {
        metadata: { [THREAD_ARCHIVED_METADATA_KEY]: false },
      });
    },

    async delete(remoteId) {
      try {
        await threads.delete(remoteId);
      } catch (error) {
        if (!isNotFound(error)) throw error;
      }
    },

    async generateTitle(remoteId, messages) {
      const title = deriveThreadTitle(messages);
      await threads.update(remoteId, {
        metadata: { [THREAD_TITLE_METADATA_KEY]: title },
      });

      return createAssistantStream((controller) => {
        controller.appendText(title);
      });
    },
  };
}
