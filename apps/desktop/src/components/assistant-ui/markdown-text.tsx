import {
  MarkdownTextPrimitive,
  unstable_memoizeMarkdownComponents,
} from "@assistant-ui/react-markdown";
import { memo } from "react";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";

import { MermaidDiagram } from "@/components/assistant-ui/mermaid-diagram";
import { SyntaxHighlighter } from "@/components/assistant-ui/shiki-highlighter";

import "katex/dist/katex.min.css";

const defaultComponents = unstable_memoizeMarkdownComponents({
  SyntaxHighlighter: SyntaxHighlighter,
});

const MarkdownTextImpl = () => {
  return (
    <MarkdownTextPrimitive
      remarkPlugins={[remarkGfm, remarkMath]}
      rehypePlugins={[rehypeKatex]}
      className="prose dark:prose-invert max-w-none text-sm leading-relaxed"
      components={defaultComponents}
      componentsByLanguage={{
        mermaid: {
          SyntaxHighlighter: MermaidDiagram,
        },
      }}
    />
  );
};

export const MarkdownText = memo(MarkdownTextImpl);
