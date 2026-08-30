import type {
  RemoteThreadListAdapter,
  ThreadMessage,
} from "@assistant-ui/react";

type RemoteThreadMetadata = Awaited<
  ReturnType<RemoteThreadListAdapter["fetch"]>
>;

export type OpenDesignConversationMetadata = {
  readonly opendesign_title?: string;
  readonly opendesign_archived?: boolean;
};

const GRAPHEME_SEGMENTER = new Intl.Segmenter("zh-Hans", {
  granularity: "grapheme",
});
const SAFE_THREAD_ID = /^[A-Za-z0-9_-]{1,128}$/u;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function hasOwn(value: Record<string, unknown>, key: string) {
  return Object.prototype.hasOwnProperty.call(value, key);
}

function truncateTitle(value: string) {
  const graphemes = Array.from(
    GRAPHEME_SEGMENTER.segment(value),
    ({ segment }) => segment,
  );

  return graphemes.length <= 48 ? value : `${graphemes.slice(0, 48).join("")}…`;
}

function toValidDate(value: unknown) {
  if (typeof value !== "string") {
    return undefined;
  }

  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? undefined : date;
}

export function readOpenDesignConversationMetadata(
  metadata: unknown,
): OpenDesignConversationMetadata {
  if (!isRecord(metadata)) {
    return {};
  }

  return {
    opendesign_title:
      hasOwn(metadata, "opendesign_title") &&
      typeof metadata.opendesign_title === "string"
        ? metadata.opendesign_title
        : undefined,
    opendesign_archived:
      hasOwn(metadata, "opendesign_archived") &&
      metadata.opendesign_archived === true
        ? true
        : undefined,
  };
}

export function toRemoteConversationThread(
  value: unknown,
): RemoteThreadMetadata {
  if (
    !isRecord(value) ||
    !hasOwn(value, "thread_id") ||
    !hasOwn(value, "metadata") ||
    typeof value.thread_id !== "string" ||
    !SAFE_THREAD_ID.test(value.thread_id)
  ) {
    throw new Error("Agent Server returned an invalid conversation.");
  }

  const remoteId = value.thread_id;
  const metadata = readOpenDesignConversationMetadata(value.metadata);

  return {
    status: metadata.opendesign_archived ? "archived" : "regular",
    remoteId,
    externalId: remoteId,
    title: metadata.opendesign_title,
    lastMessageAt:
      toValidDate(value.state_updated_at) ?? toValidDate(value.updated_at),
  };
}

export function toConversationMetadataPatch(
  metadata: unknown,
  patch: OpenDesignConversationMetadata,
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
        return truncateTitle(title);
      }
    }
  }

  return "新对话";
}
