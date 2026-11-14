import { toast } from "@/components/ui/toast";
import type { KnowledgeClient } from "@/lib/api-server/knowledge-client";

export async function notifyDocumentDeletion({
  client,
  baseId,
  documentIds,
  signal,
  onRetry,
}: {
  client: KnowledgeClient;
  baseId: string;
  documentIds: ReadonlySet<string>;
  signal: AbortSignal;
  onRetry: (id: string) => Promise<void>;
}) {
  if (!documentIds.size) return;
  try {
    while (!signal.aborted) {
      const rows = await client.listDocumentDeletions(baseId, { signal });
      if (signal.aborted) return;
      const requested = rows.filter((item) => documentIds.has(item.documentId));
      if (
        requested.length === documentIds.size &&
        requested.every((item) => item.state !== "deleting")
      ) {
        const completed = requested.filter((item) => item.state === "deleted");
        if (completed.length)
          toast.add({
            title:
              completed.length === 1
                ? "文档已清理"
                : `已清理 ${completed.length} 份文档`,
            type: "success",
          });
        for (const item of requested) {
          if (item.state !== "delete_failed") continue;
          const id = crypto.randomUUID();
          toast.add({
            id,
            title: "文档清理失败",
            description: item.displayName,
            type: "error",
            timeout: 0,
            data: {
              actions: [
                {
                  children: "重试清理",
                  onClick: () => {
                    toast.close(id);
                    void onRetry(item.documentId).catch(() => undefined);
                  },
                },
              ],
            },
          });
        }
        return;
      }
      await new Promise<void>((resolve) => setTimeout(resolve, 1500));
    }
  } catch {
    if (!signal.aborted)
      toast.add({ title: "暂时无法确认文档清理结果", type: "warning" });
  }
}
