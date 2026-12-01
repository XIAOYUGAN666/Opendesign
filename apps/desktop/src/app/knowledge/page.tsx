import { Suspense } from "react";

import { KnowledgePage } from "@/features/knowledge/components/knowledge-page";
import { Skeleton } from "@/components/ui/skeleton";

export default function KnowledgeRoute() {
  return (
    <Suspense
      fallback={
        <Skeleton aria-label="知识库加载中" className="h-full w-full" />
      }
    >
      <KnowledgePage />
    </Suspense>
  );
}
