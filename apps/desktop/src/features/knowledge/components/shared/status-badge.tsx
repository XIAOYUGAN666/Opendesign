import { Badge } from "@/components/ui/badge";
import type { KnowledgeDocumentSummary } from "@/features/knowledge/knowledge-contract";

type IndexCoverage = KnowledgeDocumentSummary["indexCoverage"];

export function knowledgeStatusLabel(status: string, coverage?: IndexCoverage) {
  if (["active", "published"].includes(status)) {
    if (coverage === "partial") return "覆盖不完整";
    if (coverage === "unverified" || coverage === null) return "覆盖未核实";
    return "可用";
  }
  if (["accepted", "staged", "source_prepared", "pending"].includes(status))
    return "等待处理";
  if (status === "cancel_requested") return "取消中";
  if (status === "canceled") return "已取消";
  if (status.includes("failed"))
    return status === "delete_failed" ? "删除失败" : "处理失败";
  if (status === "deleting") return "删除中";
  if (status === "deleted") return "已删除";
  if (status === "duplicate") return "重复内容";
  if (status === "action_required") return "需要操作";
  if (status === "superseded") return "已替代";
  return "处理中";
}
export function KnowledgeStatusBadge({
  status,
  coverage,
}: {
  status: string;
  coverage?: IndexCoverage;
}) {
  const label = knowledgeStatusLabel(status, coverage);
  return (
    <Badge
      variant="status"
      title={
        label === "覆盖不完整"
          ? "当前资料的解析范围或索引完整性存在缺口。"
          : undefined
      }
      tone={
        label === "可用"
          ? "success"
          : label.includes("失败")
            ? "danger"
            : ["需要操作", "覆盖不完整", "覆盖未核实"].includes(label)
              ? "warning"
              : ["处理中", "等待处理", "取消中", "删除中"].includes(label)
                ? "information"
                : "neutral"
      }
    >
      {label}
    </Badge>
  );
}
