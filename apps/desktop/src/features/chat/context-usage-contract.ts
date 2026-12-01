import Ajv2020 from "ajv/dist/2020";
import schema from "./generated/presentation-contract.schema.json";
import type {
  ContextCompactionRecord,
  ContextUsageRecord,
} from "./generated/presentation-contract";

const ajv = new Ajv2020({ strict: false, validateFormats: false });
const usage = ajv.compile<ContextUsageRecord>({
  $defs: schema.$defs,
  $ref: "#/$defs/ContextUsageRecord",
});
const compaction = ajv.compile<ContextCompactionRecord>({
  $defs: schema.$defs,
  $ref: "#/$defs/ContextCompactionRecord",
});

export function parseContextUsage(value: unknown) {
  return usage(value) ? value : undefined;
}

export function parseContextCompaction(value: unknown) {
  return compaction(value) ? value : undefined;
}
