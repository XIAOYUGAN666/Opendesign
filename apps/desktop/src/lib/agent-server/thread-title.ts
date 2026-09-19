import type { ThreadMessage } from "@assistant-ui/react";

export const NEW_THREAD_TITLE = "新对话";

type GraphemeSegmenter = new (
  locales?: string | string[],
  options?: { granularity: "grapheme" },
) => {
  segment(input: string): Iterable<{ segment: string }>;
};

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

export function createThreadTitle(
  messages: readonly ThreadMessage[],
): string | undefined {
  const firstUserMessage = messages.find((message) => message.role === "user");
  const text = firstUserMessage
    ? getThreadText(firstUserMessage).replace(/\s+/gu, " ").trim()
    : "";

  if (!text) return undefined;
  return takeFirstGraphemes(text, 50);
}

export function hasThreadTitle(title: unknown): title is string {
  const normalizedTitle = typeof title === "string" ? title.trim() : "";
  return (
    typeof title === "string" &&
    normalizedTitle.length > 0 &&
    normalizedTitle !== NEW_THREAD_TITLE &&
    normalizedTitle !== "新对话…"
  );
}
