import type { RemoteThreadListAdapter } from "@assistant-ui/react";
import { createAssistantStream } from "assistant-stream";

import type { AgentServerThreads } from "@/features/chat/api/agent-server-client";
import {
  titleFromMessages,
  toRemoteChatThread,
  toChatMetadataPatch,
} from "@/features/chat/api/chat-thread-metadata";

type AdapterOptions = {
  readonly pageSize?: number;
};

function decodeOffset(after: string | undefined) {
  if (!after) {
    return 0;
  }

  try {
    const decoded = decodeURIComponent(after);

    if (!/^(?:0|[1-9]\d*)$/u.test(decoded)) {
      return 0;
    }

    const offset = Number(decoded);

    return Number.isSafeInteger(offset) ? offset : 0;
  } catch {
    return 0;
  }
}

function encodeOffset(offset: number) {
  return encodeURIComponent(String(offset));
}

function isNotFoundError(error: unknown) {
  return (
    typeof error === "object" &&
    error !== null &&
    "status" in error &&
    typeof error.status === "number" &&
    error.status === 404
  );
}

export function createAgentServerThreadListAdapter(
  threads: AgentServerThreads,
  { pageSize = 25 }: AdapterOptions = {},
): RemoteThreadListAdapter {
  async function patchMetadata(
    remoteId: string,
    patch: {
      readonly opendesign_title?: string;
      readonly opendesign_archived?: boolean;
    },
  ) {
    const current = await threads.get(remoteId);

    await threads.update(remoteId, {
      metadata: toChatMetadataPatch(current.metadata, patch),
    });
  }

  return {
    async list(params) {
      const offset = decodeOffset(params?.after);
      const rows = await threads.search({
        limit: pageSize + 1,
        offset,
        sortBy: "updated_at",
        sortOrder: "desc",
      });
      const hasMore = rows.length > pageSize;

      return {
        threads: rows.slice(0, pageSize).map(toRemoteChatThread),
        nextCursor: hasMore ? encodeOffset(offset + pageSize) : undefined,
      };
    },

    async initialize() {
      const created = await threads.create();

      if (
        typeof created.thread_id !== "string" ||
        created.thread_id.trim().length === 0
      ) {
        throw new Error("Agent Server did not return a valid chat session ID.");
      }

      return {
        remoteId: created.thread_id,
        externalId: created.thread_id,
      };
    },

    async fetch(threadId) {
      return toRemoteChatThread(await threads.get(threadId));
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
        await threads.delete(remoteId);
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
