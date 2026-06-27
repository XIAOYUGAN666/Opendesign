import { StreamdownTextPrimitive } from "@assistant-ui/react-streamdown";
import { cjk } from "@streamdown/cjk";
import { code } from "@streamdown/code";
import { math } from "@streamdown/math";
import { mermaid } from "@streamdown/mermaid";
import "katex/dist/katex.min.css";
import "streamdown/styles.css";

export function StreamdownText() {
  return (
    <StreamdownTextPrimitive
      caret="block"
      plugins={{ code, math, mermaid, cjk }}
      shikiTheme={["github-light", "github-dark"]}
      linkSafety={{ enabled: true }}
      security={{
        allowedProtocols: ["https", "http", "mailto"],
        allowDataImages: false,
      }}
    />
  );
}
