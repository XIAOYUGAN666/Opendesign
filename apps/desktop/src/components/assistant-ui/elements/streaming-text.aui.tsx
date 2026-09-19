"use client";

import type { TextMessagePartComponent } from "@assistant-ui/react";
import { useMemo } from "react";

import { MarkdownText } from "@/components/assistant-ui/elements/markdown-text";
import {
  StreamingText,
  type Segment,
  tokenizeText,
} from "@/components/assistant-ui/elements/streaming-text";

/** Uses the streaming treatment only while text is arriving, then restores the
 * Thread's rich Markdown renderer once the part settles. */
export const StreamingTextPart: TextMessagePartComponent = ({
  text,
  status,
}) => {
  const segments = useMemo<Segment[]>(() => [{ text }], [text]);
  const count = useMemo(() => tokenizeText(text).length, [text]);
  const streaming = status.type === "running";

  if (!streaming) return <MarkdownText />;
  if (!text.trim()) return null;

  return (
    <StreamingText
      segments={segments}
      count={count}
      streaming
      aria-busy="true"
      className="min-h-0 max-w-none text-base"
    />
  );
};
