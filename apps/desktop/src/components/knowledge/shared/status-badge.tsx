import { cn } from "@/lib/utils";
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
    <span
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap text-xs",
        label === "可用"
          ? "text-emerald-700 dark:text-emerald-400"
          : label.includes("失败")
            ? "text-destructive"
            : label === "处理中"
              ? "text-primary"
              : "text-muted-foreground",
      )}
    >
      <span
        aria-hidden="true"
        className="size-1 shrink-0 rounded-full bg-current"
      />
      {label}
    </span>
  );
}
