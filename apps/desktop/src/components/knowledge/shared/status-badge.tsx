import { Badge } from "@/components/ui/badge";

const LABELS: Readonly<Record<string, string>> = {
  active: "可用",
  processing: "处理中",
  accepted: "已接收",
  staged: "已暂存",
  awaiting_confirmation: "等待确认",
  source_prepared: "来源已准备",
  mineru_submitted: "已提交 MinerU",
  mineru_processing: "MinerU 解析中",
  artifacts_saved: "产物已保存",
  normalized: "已规范化",
  chunked: "已分块",
  embedded: "已嵌入",
  qdrant_staged: "索引已暂存",
  coverage_verified: "覆盖已校验",
  published: "已发布",
  superseded: "已替代",
  pending: "等待发布",
  duplicate: "重复内容",
  action_required: "需要操作",
  retryable_failed: "可重试失败",
  terminal_failed: "处理失败",
  failed: "失败",
  deleting: "删除中",
  delete_failed: "删除失败",
  deleted: "已删除",
};

export function KnowledgeStatusBadge({ status }: { readonly status: string }) {
  const destructive = status.includes("failed") || status === "action_required";
  return (
    <Badge
      variant={
        destructive
          ? "destructive"
          : status === "active" || status === "published"
            ? "default"
            : "secondary"
      }
    >
      {LABELS[status] ?? "未知状态"}
    </Badge>
  );
}
