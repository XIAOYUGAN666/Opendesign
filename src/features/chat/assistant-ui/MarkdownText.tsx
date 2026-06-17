import { StreamdownTextPrimitive } from "@assistant-ui/react-streamdown";
import { code } from "@streamdown/code";
import { cjk } from "@streamdown/cjk";
import { math } from "@streamdown/math";
import { mermaid } from "@streamdown/mermaid";
import "katex/dist/katex.min.css";
import "streamdown/styles.css";

export function MarkdownText() {
  return (
    <StreamdownTextPrimitive
      caret="block"
      plugins={{ code, cjk, math, mermaid }}
      containerClassName="opendesign-markdown"
    />
  );
}
