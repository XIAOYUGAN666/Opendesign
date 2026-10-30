"use client";
import { SyntaxHighlighter } from "@/components/assistant-ui/elements/syntax-highlighter";
import {
  ToolFallback,
  readToolMediaArtifact,
} from "@/components/assistant-ui/elements/tool-fallback.aui";
import { useCopyToClipboard } from "@/hooks/use-copy-to-clipboard";
import { Copy, Check } from "lucide-react";

export function ToolJSON({ value }: { value: unknown }) {
  const { isCopied, copyToClipboard } = useCopyToClipboard();
  let text: string;
  if (typeof value === "string") {
    try {
      text = JSON.stringify(JSON.parse(value), null, 2);
    } catch {
      text = value;
    }
  } else text = JSON.stringify(value, null, 2) ?? "";
  return (
    <div className="space-y-2 text-xs">
      <div className="flex items-center justify-between text-muted-foreground">
        <span>json</span>
        <button
          type="button"
          aria-label={isCopied ? "已复制 JSON" : "复制 JSON"}
          className="rounded p-1 hover:bg-muted focus-visible:outline-2"
          onClick={() => copyToClipboard(text)}
        >
          {isCopied ? (
            <Check className="size-3.5" />
          ) : (
            <Copy className="size-3.5" />
          )}
        </button>
      </div>
      <div className="max-h-[min(280px,35vh)] overflow-auto [&_pre]:!p-0">
        <SyntaxHighlighter
          language="json"
          code={text}
          components={{
            Pre: (props) => (
              <pre
                {...props}
                className={`${props.className ?? ""} m-0 font-mono whitespace-pre`}
              />
            ),
            Code: (props) => <code {...props} />,
          }}
        />
      </div>
    </div>
  );
}

export function ToolStructuredResult({
  result,
  artifact,
}: {
  result: unknown;
  artifact?: unknown;
}) {
  const rawContent =
    result && typeof result === "object" && "content" in result
      ? result.content
      : result;
  const content =
    rawContent &&
    typeof rawContent === "object" &&
    "type" in rawContent &&
    ["image", "image_url", "input_image", "file"].includes(
      String(rawContent.type),
    )
      ? [rawContent]
      : rawContent;
  const hasMedia =
    Array.isArray(content) &&
    content.some(
      (block: unknown) =>
        block &&
        typeof block === "object" &&
        "type" in block &&
        ["image", "image_url", "input_image", "file"].includes(
          String(block.type),
        ),
    );
  if (readToolMediaArtifact(artifact) || hasMedia)
    return <ToolFallback.Result result={content} artifact={artifact} />;
  if (result === undefined || result === "")
    return <p className="text-xs text-muted-foreground">无返回内容</p>;
  return <ToolJSON value={result} />;
}
