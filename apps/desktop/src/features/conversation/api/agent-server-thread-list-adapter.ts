import type { RemoteThreadListAdapter } from "@assistant-ui/react";
import { createAssistantStream } from "assistant-stream";

import type { AgentServerThreads } from "@/features/conversation/api/agent-server-client";
import {
  titleFromMessages,
  toConversationMetadataPatch,
  toRemoteConversationThread,
  type OpenDesignConversationMetadata,
} from "@/features/conversation/api/thread-metadata";

export type { AgentServerThreads } from "@/features/conversation/api/agent-server-client";

type AdapterOptions = {
  readonly pageSize?: number;
};

const SAFE_THREAD_ID = /^[A-Za-z0-9_-]{1,128}$/u;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function requireThreadId(value: string) {
  if (!SAFE_THREAD_ID.test(value)) {
    throw new Error("Conversation identifier is invalid.");
  }

  return value;
}

function decodeOffset(after: string | undefined) {
  if (after === undefined) {
    return 0;
  }

  let decoded: string;
  try {
    decoded = decodeURIComponent(after);
  } catch {
    throw new Error("Conversation cursor is invalid.");
  }

  if (!/^(?:0|[1-9]\d*)$/u.test(decoded)) {
    throw new Error("Conversation cursor is invalid.");
  }

  const offset = Number(decoded);
  if (!Number.isSafeInteger(offset)) {
    throw new Error("Conversation cursor is invalid.");
  }

  return offset;
}

function encodeOffset(offset: number) {
  return encodeURIComponent(String(offset));
}

function isNotFoundError(error: unknown) {
  return isRecord(error) && error.status === 404;
}

export function createAgentServerThreadListAdapter(
  threads: AgentServerThreads,
  { pageSize = 25 }: AdapterOptions = {},
): RemoteThreadListAdapter {
  async function patchMetadata(
    remoteId: string,
    patch: OpenDesignConversationMetadata,
  ) {
    const safeRemoteId = requireThreadId(remoteId);
    const current: unknown = await threads.get(safeRemoteId);

    toRemoteConversationThread(current);
    await threads.update(safeRemoteId, {
      metadata: toConversationMetadataPatch(
        isRecord(current) ? current.metadata : undefined,
        patch,
      ),
    });
  }

  return {
    async list(params) {
      const offset = decodeOffset(params?.after);
      const rows: readonly unknown[] = await threads.search({
        limit: pageSize + 1,
        offset,
        sortBy: "updated_at",
        sortOrder: "desc",
      });
      const hasMore = rows.length > pageSize;

      return {
        threads: rows.slice(0, pageSize).map(toRemoteConversationThread),
        nextCursor: hasMore ? encodeOffset(offset + pageSize) : undefined,
      };
    },

    async initialize() {
      const created: unknown = await threads.create();
      const projected = toRemoteConversationThread(created);

      return {
        remoteId: projected.remoteId,
        externalId: projected.remoteId,
      };
    },

    async fetch(threadId) {
      return toRemoteConversationThread(
        await threads.get(requireThreadId(threadId)),
      );
    },

    async rename(remoteId, newTitle) {
      await patchMetadata(remoteId, { opendesign_title: newTitle });
    },

    async archive(remoteId) {
      await patchMetadata(remoteId, { opendesign_archived: true });
    },

    async unarchive(remoteId) {
      await patchMetadata(remoteId, { opendesign_archived: false });
    },

    async delete(remoteId) {
      try {
        await threads.delete(requireThreadId(remoteId));
      } catch (error) {
        if (!isNotFoundError(error)) {
          throw error;
        }
      }
    },

    async generateTitle(remoteId, messages) {
      const title = titleFromMessages(messages);
      await patchMetadata(remoteId, { opendesign_title: title });

      return createAssistantStream((controller) => {
        controller.appendText(title);
      });
    },
  };
}
