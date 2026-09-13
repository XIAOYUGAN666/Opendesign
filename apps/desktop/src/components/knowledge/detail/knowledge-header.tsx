import { KnowledgeFormDialog } from "@/components/knowledge/catalog/knowledge-form-dialog";
import { DeleteDialog } from "@/components/knowledge/shared/delete-dialog";
import { KnowledgeStatusBadge } from "@/components/knowledge/shared/status-badge";
import type { KnowledgeBaseDetail } from "@/lib/api-server/knowledge-contract";

export function KnowledgeHeader({
  base,
  onRename,
  onDelete,
}: {
  readonly base: KnowledgeBaseDetail;
  readonly onRename: (name: string) => Promise<void>;
  readonly onDelete: () => Promise<void>;
}) {
  const deleting = base.state === "deleting";
  return (
    <header className="flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <h2 className="truncate text-xl font-semibold">{base.name}</h2>
          <KnowledgeStatusBadge status={base.state} />
        </div>
        <p className="mt-1 text-sm text-muted-foreground">
          {base.description || `${base.documentCount} 个文档`}
        </p>
      </div>
      <div className="flex gap-2">
        <KnowledgeFormDialog
          mode="rename"
          initialName={base.name}
          onSubmit={onRename}
        />
        <DeleteDialog
          disabled={deleting}
          label="删除知识库"
          description="这会删除知识库、其中的文档、本地保留产物和 Qdrant 索引。"
          onDelete={onDelete}
        />
      </div>
    </header>
  );
}
