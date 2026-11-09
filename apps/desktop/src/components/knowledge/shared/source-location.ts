import type { EvidenceLocator } from "@/lib/agent-server/generated/presentation-contract";

export function safeKnowledgeText(value: string): string {
  return value
    .split("\n")
    .map((line) =>
      /(?:\b[a-z]:[\\/]|\\\\[a-z0-9][a-z0-9.-]*\\[a-z0-9]|\/(?:Users|home|tmp|var)\/)/iu.test(
        line,
      )
        ? "来源包含本地路径，已隐藏该行。"
        : line.replace(
            /\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b/giu,
            "原文定位",
          ),
    )
    .join("\n");
}

export function formatKnowledgeLocation(
  location: EvidenceLocator["location"],
): string {
  switch (location.kind) {
    case "page":
      return location.printedLabel &&
        location.printedLabel !== String(location.physicalPage)
        ? `原文第 ${safeKnowledgeText(location.printedLabel)} 页（文件第 ${location.physicalPage} 页）`
        : `第 ${location.physicalPage} 页`;
    case "slide":
      return `第 ${location.slideNumber} 张幻灯片`;
    case "sheet":
      return `工作表 ${safeKnowledgeText(location.sheetName)}${location.cellRange ? ` · ${safeKnowledgeText(location.cellRange)}` : ""}`;
    case "document":
      return `第 ${location.paragraph} 段`;
    case "web":
      return location.fragment
        ? `网页章节 ${safeKnowledgeText(location.fragment)}`
        : "网页正文";
    case "image":
      return location.region ? "原图局部" : "原图";
    case "unknown":
      return "原文位置未标注";
  }
}
