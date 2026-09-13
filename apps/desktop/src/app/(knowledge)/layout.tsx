import type { PropsWithChildren } from "react";

export default function KnowledgeLayout({ children }: PropsWithChildren) {
  return (
    <section
      aria-label="知识库工作区"
      className="h-full min-h-0 overflow-hidden"
    >
      {children}
    </section>
  );
}
