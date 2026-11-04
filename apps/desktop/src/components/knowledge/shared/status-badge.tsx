import { Badge } from "@/components/ui/badge";
export function knowledgeStatusLabel(status: string) {
  if (["active", "published"].includes(status)) return "可用";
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
export function KnowledgeStatusBadge({ status }: { status: string }) {
  const label = knowledgeStatusLabel(status);
  return (
    <Badge
      variant="status"
      tone={
        label === "可用"
          ? "success"
          : label.includes("失败")
            ? "danger"
            : label === "需要操作"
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
