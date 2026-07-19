export const THREAD_TITLE_MAX_LENGTH = 64;
export const THREAD_UNREAD_KEY = "is_unread";

export type ThreadCatalogCustom = Record<string, unknown> | undefined;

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
