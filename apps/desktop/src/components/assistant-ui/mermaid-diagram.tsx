import { useAuiState } from "@assistant-ui/react";
import { renderMermaidSVG } from "beautiful-mermaid";
import { memo, useMemo } from "react";

export type MermaidDiagramProps = {
  readonly code?: string;
  readonly children?: React.ReactNode;
  readonly language?: string;
};

const MermaidDiagramImpl = ({ code, children }: MermaidDiagramProps) => {
  const isStreaming = useAuiState(
    (s) => s.message?.status?.type === "running",
  );
  const rawCode =
    typeof code === "string"
      ? code
      : typeof children === "string"
        ? children
        : "";

  const svgHtml = useMemo(() => {
    if (!rawCode || isStreaming) return null;
    try {
      return renderMermaidSVG(rawCode, {
        bg: "var(--background)",
        fg: "var(--foreground)",
        muted: "var(--muted-foreground)",
        border: "var(--border)",
        accent: "var(--foreground)",
        transparent: true,
      });
    } catch {
      return null;
    }
  }, [rawCode, isStreaming]);

  if (isStreaming) {
    return (
      <div
        data-testid="mermaid-skeleton"
        className="my-4 flex h-32 w-full animate-pulse items-center justify-center rounded-lg border bg-muted/30 text-xs text-muted-foreground"
      >
        绘制 Mermaid 图表中...
      </div>
    );
  }

  if (svgHtml) {
    return (
      <div
        data-testid="mermaid-svg-container"
        className="my-4 flex justify-center overflow-x-auto rounded-lg border bg-card p-4 shadow-xs"
        dangerouslySetInnerHTML={{ __html: svgHtml }}
      />
    );
  }

  return (
    <pre
      data-testid="mermaid-fallback"
      className="my-4 overflow-x-auto rounded-lg border bg-muted/40 p-4 font-mono text-xs text-muted-foreground"
    >
      <code>{rawCode}</code>
    </pre>
  );
};

export const MermaidDiagram = memo(MermaidDiagramImpl);
