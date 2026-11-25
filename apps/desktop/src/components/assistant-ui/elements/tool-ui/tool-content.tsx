"use client";
import { useMemo } from "react";
import { SyntaxHighlighter } from "@/components/assistant-ui/elements/syntax-highlighter";
import {
  ToolFallback,
  readToolMediaArtifact,
} from "@/components/assistant-ui/elements/tool-fallback.aui";
import { useCopyToClipboard } from "@/hooks/use-copy-to-clipboard";
import { Copy, Check } from "lucide-react";

const TOOL_PREVIEW_CHARS = 4000;
const MAX_JSON_FORMAT_CHARS = 64_000;

function formatToolValue(value: unknown, preserveText: boolean) {
  if (typeof value !== "string")
    return { text: JSON.stringify(value, null, 2) ?? "", plain: false };
  if (value.length > MAX_JSON_FORMAT_CHARS) {
    const prefix = value.slice(0, 128).trimStart();
    return { text: value, plain: preserveText && !/^[{\[]/u.test(prefix) };
  }
  try {
    return { text: JSON.stringify(JSON.parse(value), null, 2), plain: false };
  } catch {
    return { text: value, plain: preserveText };
  }
}

export function ToolJSON({
  value,
  preserveText = false,
}: {
  value: unknown;
  preserveText?: boolean;
}) {
  const { isCopied, copyToClipboard } = useCopyToClipboard();
  const { text, plain } = useMemo(
    () => formatToolValue(value, preserveText),
    [value, preserveText],
  );
  const truncated = text.length > TOOL_PREVIEW_CHARS;
  const tailChars = TOOL_PREVIEW_CHARS / 4;
  const preview = truncated
    ? `${text.slice(0, TOOL_PREVIEW_CHARS - tailChars)}\n\n…\n\n${text.slice(-tailChars)}`
    : text;
  const label = plain ? "文本" : "JSON";
  return (
    <div className="space-y-2 text-xs">
      <div className="flex items-center justify-between text-muted-foreground">
        <span>{plain ? "text" : "json"}</span>
        <button
          type="button"
          aria-label={`${isCopied ? "已复制" : "复制"}${truncated ? "完整" : ""} ${label}`}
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
        {plain || truncated ? (
          <pre className="m-0 font-mono whitespace-pre-wrap wrap-anywhere">
            {preview}
          </pre>
        ) : (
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
        )}
      </div>
      {truncated && (
        <p className="text-muted-foreground">仅预览首尾，可复制完整内容。</p>
      )}
    </div>
  );
}

export function ToolStructuredResult({
  result,
  artifact,
  preserveText,
}: {
  result: unknown;
  artifact?: unknown;
  preserveText?: boolean;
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
  return <ToolJSON value={result} preserveText={preserveText} />;
}
