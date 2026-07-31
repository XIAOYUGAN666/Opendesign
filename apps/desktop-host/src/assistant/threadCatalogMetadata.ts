import type { ThreadMessage } from "@assistant-ui/react";

export const THREAD_TITLE_MAX_LENGTH = 64;
export const THREAD_UNREAD_KEY = "is_unread";
export const THREAD_TITLE_METADATA_KEY = "opendesign_title";
export const THREAD_ARCHIVED_METADATA_KEY = "opendesign_archived";
export const THREAD_CUSTOM_METADATA_KEY = "opendesign_custom";

export type ThreadCatalogCustom = Record<string, unknown> | undefined;

export function readThreadCatalogTitle(
  metadata: Record<string, unknown>,
): string | undefined {
  const value = metadata[THREAD_TITLE_METADATA_KEY];
  return typeof value === "string" && value.trim() ? value : undefined;
}

export function readThreadIsArchived(metadata: Record<string, unknown>): boolean {
  return metadata[THREAD_ARCHIVED_METADATA_KEY] === true;
}

export function readThreadCatalogCustom(
  metadata: Record<string, unknown>,
): ThreadCatalogCustom {
  const value = metadata[THREAD_CUSTOM_METADATA_KEY];
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : undefined;
}

export function deriveThreadTitle(
  messages: readonly ThreadMessage[],
): string {
  for (const message of messages) {
    if (message.role !== "user") continue;

    const text = message.content
      .flatMap((part) => (part.type === "text" ? [part.text] : []))
      .join(" ")
      .replace(/\s+/g, " ")
      .trim();
    if (text) return text.slice(0, THREAD_TITLE_MAX_LENGTH);
  }

  return "New Chat";
}

export function isThreadUnread(custom: ThreadCatalogCustom): boolean {
  return custom?.[THREAD_UNREAD_KEY] === true;
}

export function withThreadUnread(
  custom: ThreadCatalogCustom,
  unread: boolean,
): ThreadCatalogCustom {
  const next = { ...(custom ?? {}) };
  if (unread) {
    next[THREAD_UNREAD_KEY] = true;
  } else {
    delete next[THREAD_UNREAD_KEY];
  }
  return Object.keys(next).length > 0 ? next : undefined;
}
