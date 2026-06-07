import { memo, useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkBreaks from "remark-breaks";
import remarkGfm from "remark-gfm";

type MarkdownMessageProps = {
  content: string;
};

const LONG_MARKDOWN_RENDER_THRESHOLD = 50_000;
const MARKDOWN_REMARK_PLUGINS = [remarkGfm, remarkBreaks];

function useFrameBatchedMarkdownContent(content: string): string {
  const [renderedContent, setRenderedContent] = useState(() =>
    content.length > LONG_MARKDOWN_RENDER_THRESHOLD ? "" : content,
  );

  useEffect(() => {
    if (content.length <= LONG_MARKDOWN_RENDER_THRESHOLD) {
      setRenderedContent(content);
      return;
    }

    if (typeof window.requestAnimationFrame !== "function") {
      setRenderedContent(content);
      return;
    }

    const frameId = window.requestAnimationFrame(() => {
      setRenderedContent(content);
    });

    return () => {
      window.cancelAnimationFrame?.(frameId);
    };
  }, [content]);

  return renderedContent;
}

function MarkdownMessage({ content }: MarkdownMessageProps) {
  const renderedContent = useFrameBatchedMarkdownContent(content);

  return (
    <div className="assistant-markdown">
      <ReactMarkdown remarkPlugins={MARKDOWN_REMARK_PLUGINS} skipHtml>
        {renderedContent}
      </ReactMarkdown>
    </div>
  );
}

export default memo(MarkdownMessage);
