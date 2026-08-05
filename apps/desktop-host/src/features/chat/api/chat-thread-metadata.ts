import type {
  RemoteThreadListAdapter,
  ThreadMessage,
} from "@assistant-ui/react";
import type { Thread } from "@langchain/langgraph-sdk";

import type { OpenDesignChatMetadata } from "@/features/chat/types/chat-thread";

type RemoteThreadMetadata = Awaited<
  ReturnType<RemoteThreadListAdapter["fetch"]>
>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function toValidDate(value: string) {
  const date = new Date(value);

  return Number.isNaN(date.getTime()) ? undefined : date;
}

export function readOpenDesignChatMetadata(
  metadata: unknown,
): OpenDesignChatMetadata {
  if (!isRecord(metadata)) {
    return {};
  }

  return {
    opendesign_title:
      typeof metadata.opendesign_title === "string"
        ? metadata.opendesign_title
        : undefined,
    opendesign_archived:
      metadata.opendesign_archived === true ? true : undefined,
  };
}

export function toRemoteChatThread(thread: Thread): RemoteThreadMetadata {
  const metadata = readOpenDesignChatMetadata(thread.metadata);

  return {
    status: metadata.opendesign_archived ? "archived" : "regular",
    remoteId: thread.thread_id,
    externalId: thread.thread_id,
    title: metadata.opendesign_title,
    lastMessageAt:
      toValidDate(thread.state_updated_at) ?? toValidDate(thread.updated_at),
  };
}

export function toChatMetadataPatch(
  metadata: unknown,
  patch: OpenDesignChatMetadata,
): Record<string, unknown> {
  return { ...(isRecord(metadata) ? metadata : {}), ...patch };
}

export function titleFromMessages(messages: readonly ThreadMessage[]) {
  for (const message of messages) {
    if (message.role !== "user") {
      continue;
    }

    for (const part of message.content) {
      if (part.type !== "text") {
        continue;
      }

      const title = part.text.trim().replace(/\s+/gu, " ");

      if (title) {
        return Array.from(title).slice(0, 80).join("");
      }
    }
  }

  return "新对话";
}
