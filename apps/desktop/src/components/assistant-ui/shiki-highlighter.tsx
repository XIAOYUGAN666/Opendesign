import * as React from "react";
import ShikiHighlighter from "react-shiki";
import { useAuiState } from "@assistant-ui/react";

export type SyntaxHighlighterProps = {
  language: string;
  code: string;
};

export function SyntaxHighlighter({ language, code }: SyntaxHighlighterProps) {
  const isRunning = useAuiState((s) => s.thread?.isRunning);

  if (isRunning) {
    return (
      <pre className="overflow-x-auto rounded-lg bg-muted p-4 font-mono text-xs text-muted-foreground">
        <code>{code}</code>
      </pre>
    );
  }

  return (
    <ShikiHighlighter
      language={language || "text"}
      theme={{
        light: "github-light",
        dark: "github-dark",
      }}
      defaultColor="light-dark()"
      className="overflow-x-auto rounded-lg text-xs font-mono"
    >
      {code}
    </ShikiHighlighter>
  );
}
