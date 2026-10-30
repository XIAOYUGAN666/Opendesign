import { structuredPatch } from "diff";
import type { DiffLine } from "@/components/assistant-ui/elements/code-diff";
import type { FileChangeRecordV1 } from "@/lib/agent-server/tool-artifact-contract";
export type FileChangeView =
  | { kind: "unavailable"; reason: string }
  | { kind: "unchanged" }
  | {
      kind: "diff";
      filename: string;
      additions: number;
      deletions: number;
      lines: DiffLine[];
      newlineNote?: string;
    };
export function buildFileChangeView(
  record: FileChangeRecordV1,
): FileChangeView {
  if ("reason" in record)
    return {
      kind: "unavailable",
      reason: {
        capture_failed: "无法取得完整快照",
        evidence_conflict: "前后像与本次操作不一致",
        too_large: "文件超出展示上限",
        unsupported: "不支持此类文件",
        not_public: "文件不在公开项目目录",
      }[record.reason],
    };
  if (record.beforeText === record.afterText) return { kind: "unchanged" };
  const patch = structuredPatch(
    record.virtualPath,
    record.virtualPath,
    record.beforeText ?? "",
    record.afterText,
    undefined,
    undefined,
    { context: 3, timeout: 100 },
  );
  if (!patch) return { kind: "unavailable", reason: "展示计算超限" };
  const lines: DiffLine[] = patch.hunks.flatMap((h) =>
    h.lines
      .filter((l) => !l.startsWith("\\"))
      .map((l) => ({
        kind:
          l[0] === "+"
            ? ("added" as const)
            : l[0] === "-"
              ? ("removed" as const)
              : ("context" as const),
        text: l.slice(1),
      })),
  );
  return {
    kind: "diff",
    filename: record.virtualPath,
    lines,
    ...(record.beforeText !== null &&
    record.beforeText.replace(/\r\n/g, "\n") ===
      record.afterText.replace(/\r\n/g, "\n")
      ? { newlineNote: "换行格式发生变化（LF / CRLF）" }
      : {}),
    additions: lines.filter((l) => l.kind === "added").length,
    deletions: lines.filter((l) => l.kind === "removed").length,
  };
}
