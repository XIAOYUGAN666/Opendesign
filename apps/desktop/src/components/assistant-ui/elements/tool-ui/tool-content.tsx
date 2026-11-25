"use client";
import {
  memo,
  useMemo,
  useRef,
  useState,
  type ComponentProps,
  type ReactNode,
} from "react";
import { SyntaxHighlighter } from "@/components/assistant-ui/elements/syntax-highlighter";
import {
  ToolFallback,
  readToolMediaArtifact,
} from "@/components/assistant-ui/elements/tool-fallback.aui";
import { useCopyToClipboard } from "@/hooks/use-copy-to-clipboard";
import { Copy, Check } from "lucide-react";

const VIRTUAL_JSON_THRESHOLD = 4000;
const CODE_LINE_HEIGHT = 18;
// The scroll viewport caps at 280px. Render at least one screen on each side.
const CODE_LINES_PER_GROUP = 20;
const CODE_VIEWPORT = "max-h-[min(280px,35vh)] overflow-auto";
// Use the same Coldark colors as the short JSON view, in one tree for both themes.
const JSON_COLORS = {
  property: "text-[#005a8e] dark:text-[#6cb8e6]",
  string: "text-[#116b00] dark:text-[#91d076]",
  value: "text-[#755f00] dark:text-[#e6d37a]",
  operator: "text-[#a04900] dark:text-[#e9ae7e]",
};

function formatToolValue(value: unknown, preserveText: boolean) {
  if (typeof value !== "string")
    return { text: JSON.stringify(value, null, 2) ?? "", plain: false };
  try {
    return { text: JSON.stringify(JSON.parse(value), null, 2), plain: false };
  } catch {
    return { text: value, plain: preserveText };
  }
}

function ToolCodePre({ className, ...props }: ComponentProps<"pre">) {
  return (
    <pre
      {...props}
      style={{ ...props.style, lineHeight: `${CODE_LINE_HEIGHT}px` }}
      className={`${className ?? ""} m-0 !p-0 font-mono whitespace-pre`}
    />
  );
}

const toolCodeComponents = {
  Pre: ToolCodePre,
  Code: (props: ComponentProps<"code">) => (
    <code {...props} style={{ ...props.style, lineHeight: "inherit" }} />
  ),
};

const FormattedToolJSON = memo(function FormattedToolJSON({
  text,
}: {
  text: string;
}) {
  return (
    <SyntaxHighlighter
      language="json"
      code={text}
      components={toolCodeComponents}
    />
  );
});

const JSONCodeBlock = memo(function JSONCodeBlock({
  lines,
  group,
}: {
  lines: readonly string[];
  group: number;
}) {
  const first = group * CODE_LINES_PER_GROUP;
  const text = lines.slice(first, first + CODE_LINES_PER_GROUP).join("\n");
  const tokens: ReactNode[] = [];
  let end = 0;
  for (const match of text.matchAll(
    /"(?:\\.|[^"\\\r\n])*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|\b(?:true|false|null)\b|:/gu,
  )) {
    const index = match.index;
    const token = match[0];
    if (index > end) tokens.push(text.slice(end, index));
    end = index + token.length;
    const kind =
      token[0] === '"'
        ? /^[ \t]*:/u.test(text.slice(end))
          ? "property"
          : "string"
        : token === ":"
          ? "operator"
          : "value";
    tokens.push(
      <span key={index} className={JSON_COLORS[kind]}>
        {token}
      </span>,
    );
  }
  if (end < text.length) tokens.push(text.slice(end));
  return (
    <pre
      className="absolute inset-x-0 m-0 font-mono whitespace-pre"
      style={{ top: first * CODE_LINE_HEIGHT }}
    >
      <code>{tokens}</code>
    </pre>
  );
});

function VirtualToolJSON({ text }: { text: string }) {
  const { lines, longest } = useMemo(() => {
    const lines = text.split("\n");
    const longest = lines.reduce((a, b) => (a.length >= b.length ? a : b), "");
    return { lines, longest };
  }, [text]);
  const [group, setGroup] = useState(0);
  const lastGroup = Math.ceil(lines.length / CODE_LINES_PER_GROUP) - 1;
  const visible = Math.min(group, lastGroup);
  const start = Math.max(0, visible - 1);
  const end = Math.min(lastGroup, visible + 1);
  const currentGroup = useRef(0);

  return (
    <div
      aria-label="完整 JSON 内容"
      tabIndex={0}
      className={`${CODE_VIEWPORT} [overflow-anchor:none]`}
      onScroll={(event) => {
        const next = Math.floor(
          event.currentTarget.scrollTop /
            (CODE_LINE_HEIGHT * CODE_LINES_PER_GROUP),
        );
        if (next !== currentGroup.current) {
          currentGroup.current = next;
          setGroup(next);
        }
      }}
    >
      <div
        className="relative w-max min-w-full font-mono whitespace-pre"
        style={{
          height: lines.length * CODE_LINE_HEIGHT,
          lineHeight: `${CODE_LINE_HEIGHT}px`,
        }}
      >
        <span
          aria-hidden="true"
          className="invisible block h-0 w-max overflow-hidden"
        >
          {longest}
        </span>
        <div data-slot="tool-json-lines">
          {Array.from({ length: end - start + 1 }, (_, index) => {
            const block = start + index;
            return <JSONCodeBlock key={block} group={block} lines={lines} />;
          })}
        </div>
      </div>
    </div>
  );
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
  const label = plain ? "文本" : "JSON";
  return (
    <div className="space-y-2 text-xs">
      <div className="flex items-center justify-between text-muted-foreground">
        <span>{plain ? "text" : "json"}</span>
        <button
          type="button"
          aria-label={`${isCopied ? "已复制" : "复制"} ${label}`}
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
      {plain ? (
        <div className={CODE_VIEWPORT}>
          <pre className="m-0 font-mono whitespace-pre-wrap wrap-anywhere">
            {text}
          </pre>
        </div>
      ) : text.length > VIRTUAL_JSON_THRESHOLD ? (
        <VirtualToolJSON text={text} />
      ) : (
        <div className={CODE_VIEWPORT}>
          <FormattedToolJSON text={text} />
        </div>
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
