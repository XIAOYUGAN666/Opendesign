export function formatArchivedThreadDate(date: Date | undefined): string {
  if (!date) return "暂无消息";
  return new Intl.DateTimeFormat("zh-CN", {
    day: "numeric",
    hour: "2-digit",
    hour12: false,
    minute: "2-digit",
    month: "long",
    year: "numeric",
  }).format(date);
}
