import { MarkdownTextPrimitive } from "@assistant-ui/react-markdown";
import { memo } from "react";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";

import "katex/dist/katex.min.css";

const MarkdownTextImpl = () => {
  return (
    <MarkdownTextPrimitive
      remarkPlugins={[remarkGfm, remarkMath]}
      rehypePlugins={[rehypeKatex]}
      className="prose dark:prose-invert max-w-none text-sm leading-relaxed"
    />
  );
};

export const MarkdownText = memo(MarkdownTextImpl);
