import type { PropsWithChildren } from "react";

export default function KnowledgeLayout({ children }: PropsWithChildren) {
  return (
    <section
      aria-label="知识库项目"
      className="h-full min-h-0 overflow-hidden"
    >
      {children}
    </section>
  );
}
