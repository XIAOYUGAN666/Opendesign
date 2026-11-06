import Ajv2020 from "ajv/dist/2020";
import schema from "./generated/web-tool-artifact.schema.json";
import type { WebReadArtifactV1 } from "./generated/web-tool-artifact";

const validate = new Ajv2020({
  strict: false,
  validateFormats: false,
}).compile<WebReadArtifactV1>(schema);

/** Accept the explicit versioned artifact, never model content or legacy results. */
export function parseWebReadArtifact(
  value: unknown,
): WebReadArtifactV1 | undefined {
  if (!validate(value)) return undefined;
  // JSON Schema describes Python defaults but validation must not invent them.
  if (value.kind !== "web-read" || value.version !== 1) return undefined;
  if (value.result.operation !== "search" && value.result.operation !== "fetch")
    return undefined;
  return value;
}
