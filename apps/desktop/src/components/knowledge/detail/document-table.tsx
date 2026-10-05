import { DocumentDetailsSheet } from "@/components/knowledge/detail/document-details-sheet";
import { DeleteDialog } from "@/components/knowledge/shared/delete-dialog";
import { KnowledgeStatusBadge } from "@/components/knowledge/shared/status-badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type {
  KnowledgeDocumentDetail,
  KnowledgeDocumentSummary,
} from "@/lib/api-server/knowledge-contract";

export function DocumentTable({
  documents,
  loadDocument,
  deleteDocument,
}: {
  readonly documents: readonly KnowledgeDocumentSummary[];
  readonly loadDocument: (id: string) => Promise<KnowledgeDocumentDetail>;
  readonly deleteDocument: (id: string) => Promise<void>;
}) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>文档</TableHead>
          <TableHead>来源</TableHead>
          <TableHead>状态</TableHead>
          <TableHead>更新时间</TableHead>
          <TableHead>
            <span className="sr-only">操作</span>
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {documents.map((document) => (
          <TableRow key={document.id}>
            <TableCell className="max-w-64 truncate font-medium">
              {document.displayName}
            </TableCell>
            <TableCell>
              {document.sourceKind === "local_file"
                ? "本地文件"
                : document.sourceKind === "web_page"
                  ? "网页"
                  : "文件链接"}
            </TableCell>
            <TableCell>
              <KnowledgeStatusBadge status={document.state} />
            </TableCell>
            <TableCell>
              {new Intl.DateTimeFormat("zh-CN", {
                dateStyle: "short",
                timeStyle: "short",
              }).format(new Date(document.updatedAt))}
            </TableCell>
            <TableCell>
              <div className="flex justify-end gap-1">
                <DocumentDetailsSheet
                  document={document}
                  load={() => loadDocument(document.id)}
                />
                <DeleteDialog
                  label="删除文档"
                  description="这会删除该文档的所有版本、本地保留产物和 Qdrant 索引。"
                  disabled={document.state === "deleting"}
                  onDelete={() => deleteDocument(document.id)}
                />
              </div>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
