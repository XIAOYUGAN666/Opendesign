import type { EvidenceLocator } from "@/features/chat/generated/presentation-contract";
import {
  assertKnowledgeId,
  parseKnowledgeSchema,
  type KnowledgeSchema,
} from "@/features/knowledge/knowledge-contract";

type Location = KnowledgeSchema<"KnowledgeChunkView">["location"];
const locationSchemas = {
  page: "PageLocation",
  sheet: "SheetLocation",
  slide: "SlideLocation",
  document: "DocumentLocation",
  web: "WebLocation",
  image: "ImageLocation",
  unknown: "UnknownLocation",
} as const;

export function parseKnowledgeLocations(raw: string | null): Location[] {
  if (!raw || raw.length > 10_000) return [];
  try {
    const decoded: unknown = JSON.parse(raw);
    if (!Array.isArray(decoded) || decoded.length > 24) return [];
    return decoded.map((value) => {
      const kind = value?.kind;
      if (typeof kind !== "string" || !Object.hasOwn(locationSchemas, kind))
        throw new Error("Invalid location");
      return parseKnowledgeSchema(
        locationSchemas[kind as keyof typeof locationSchemas],
        value,
      );
    });
  } catch {
    return [];
  }
}

export function knowledgeReferenceUrl(
  baseId: string,
  documentId: string,
  versionId: string,
  locations: readonly Location[],
  sourceBlockId?: string,
) {
  const params = new URLSearchParams({
    base: assertKnowledgeId(baseId),
    document: assertKnowledgeId(documentId),
    version: assertKnowledgeId(versionId),
  });
  if (locations.length)
    params.set("locations", JSON.stringify(locations.slice(0, 24)));
  if (sourceBlockId) params.set("block", assertKnowledgeId(sourceBlockId));
  return `/knowledge?${params}`;
}

export function pageLinks(
  locations: readonly Location[],
): NonNullable<KnowledgeSchema<"KnowledgeChunkView">["sourceLinks"]> {
  return locations.flatMap((location) =>
    location.kind !== "page"
      ? []
      : [
          {
            pageIndex: location.physicalPage - 1,
            bbox: location.region?.bbox,
            coordinateSpace: location.region?.coordinateSpace,
          },
        ],
  );
}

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
