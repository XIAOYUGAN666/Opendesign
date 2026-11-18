import Ajv2020 from "ajv/dist/2020";
import schema from "./generated/presentation-contract.schema.json";
import mediaSchema from "./media-result.schema.generated.json";
import type {
  FileChangeArtifactV1,
  FileChangeIdentity,
  ToolErrorArtifactV1,
} from "./generated/presentation-contract";
import type { MediaDeliveryArtifactV1 } from "./media-result-contract.generated";

export type FileCallIdentity = Omit<FileChangeIdentity, "sandboxGeneration">;
export type FileChangeRecordV1 = FileChangeArtifactV1["fileChange"];
const ajv = new Ajv2020({ strict: false, validateFormats: false });
const validChange = ajv.compile<FileChangeArtifactV1>({
  $defs: schema.$defs,
  $ref: "#/$defs/FileChangeArtifactV1",
});
const validMedia = ajv.compile<MediaDeliveryArtifactV1>(mediaSchema);
const validToolError = ajv.compile<ToolErrorArtifactV1>({
  $defs: schema.$defs,
  $ref: "#/$defs/ToolErrorArtifactV1",
});

export function readToolErrorArtifact(
  value: unknown,
): ToolErrorArtifactV1 | undefined {
  const artifact = selectToolArtifact(value, undefined).originalArtifact;
  if (
    validToolError(artifact) &&
    artifact.kind === "tool-error" &&
    artifact.version === 1
  ) {
    return artifact;
  }
  return undefined;
}
const identityKeys = [
  "threadId",
  "logicalRunId",
  "branchCheckpointId",
  "taskToolCallId",
  "sourceMessageId",
  "toolCallId",
] as const;
function boundedRecord(record: FileChangeRecordV1): boolean {
  if (record.evidence !== "available" && record.evidence !== "unavailable")
    return false;
  const path = record.virtualPath;
  if (
    !path.startsWith("/workspace/") ||
    path
      .split("/")
      .slice(2)
      .some((part) => !part || part === "." || part === "..") ||
    path.includes("\\") ||
    path.includes("\u0000")
  )
    return false;
  if ("reason" in record) return true;
  const size = (text: string) => new TextEncoder().encode(text).length;
  return (
    (record.beforeText !== null || record.operation === "write") &&
    (record.beforeText === null || size(record.beforeText) <= 256 * 1024) &&
    size(record.afterText) <= 256 * 1024 &&
    size(JSON.stringify(record)) <= 1024 * 1024
  );
}

export function selectToolArtifact(
  artifact: unknown,
  expected: FileCallIdentity | undefined,
): { fileChange?: FileChangeRecordV1; originalArtifact: unknown } {
  function visit(
    value: unknown,
    depth: number,
  ): { fileChange?: FileChangeRecordV1; originalArtifact: unknown } {
    if (depth >= 4) return { originalArtifact: value };
    if (
      value !== null &&
      typeof value === "object" &&
      "kind" in value &&
      value.kind === "file-change" &&
      "version" in value &&
      value.version === 1
    ) {
      const nested = visit(
        "originalArtifact" in value ? value.originalArtifact : undefined,
        depth + 1,
      );
      if (!validChange(value)) return nested;
      const record = value.fileChange;
      const matches =
        expected !== undefined &&
        identityKeys.every(
          (key) =>
            Object.hasOwn(expected, key) &&
            record.identity[key] === expected[key],
        ) &&
        boundedRecord(record);
      return { ...nested, ...(matches ? { fileChange: record } : {}) };
    }
    if (validMedia(value)) {
      const nested = visit(value.original_artifact, depth + 1);
      return {
        ...nested,
        originalArtifact: {
          ...value,
          original_artifact: nested.originalArtifact,
        },
      };
    }
    return { originalArtifact: value };
  }
  return visit(artifact, 0);
}
