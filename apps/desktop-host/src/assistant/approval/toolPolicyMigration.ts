import type { McpToolAnnotations } from "@/lib/pluginCatalog";
import type { ToolPolicy } from "./types";

type LegacyVisibleTool = {
  enabled: boolean;
  annotations?: McpToolAnnotations;
};

/**
 * Converts the former visibility-only setting to the approval policy that
 * preserves its least-surprising behavior. The caller persists this value only
 * when the Store has no policy for the native tool yet.
 */
export function policyForVisibleTool(tool: LegacyVisibleTool): ToolPolicy {
  if (!tool.enabled) return "block";
  return tool.annotations?.readOnlyHint ? "always_allow" : "ask";
}

export function toolShouldBeVisible(policy: ToolPolicy): boolean {
  return policy !== "block";
}
