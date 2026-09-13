import Link from "next/link";

import { KnowledgeStatusBadge } from "@/components/knowledge/shared/status-badge";
import type { KnowledgeBaseSummary } from "@/lib/api-server/knowledge-contract";

export function KnowledgeList({
  bases,
  selectedId,
}: {
  readonly bases: readonly KnowledgeBaseSummary[];
  readonly selectedId: string | null;
}) {
  return (
    <nav aria-label="知识库目录" className="min-w-0">
      <ul className="flex flex-col gap-1">
        {bases.map((base) => (
          <li key={base.id}>
            <Link
              aria-current={selectedId === base.id ? "page" : undefined}
              className="flex min-w-0 flex-col gap-1 rounded-lg px-3 py-2 hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              href={`/knowledge?base=${base.id}`}
            >
              <span className="flex min-w-0 items-center justify-between gap-2">
                <span className="truncate font-medium">{base.name}</span>
                <KnowledgeStatusBadge status={base.state} />
              </span>
              <span className="text-xs text-muted-foreground">
                {base.documentCount} 个文档 ·{" "}
                {new Intl.DateTimeFormat("zh-CN", {
                  dateStyle: "short",
                }).format(new Date(base.updatedAt))}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
