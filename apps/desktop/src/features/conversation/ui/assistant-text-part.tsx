import type { TextMessagePartComponent } from "@assistant-ui/react";
import { useMemo } from "react";

import { MarkdownText } from "@/components/markdown-text";
import { StreamingText } from "@/components/streaming-text";

export const AssistantTextPart: TextMessagePartComponent = ({
  text,
  status,
}) => {
  const segments = useMemo(() => [{ text }], [text]);
  const count = useMemo(
    () => Math.max(0, text.trim().split(/\s+/u).filter(Boolean).length),
    [text],
  );

  if (status.type === "running") {
    return (
      <StreamingText
        segments={segments}
        count={count}
        streaming
        className="min-h-0 max-w-none text-base text-foreground"
      />
    );
  }

  return <MarkdownText />;
};
