import type { AgentRuntimeContext } from "./generated/runtime-context";

export function createComposerRunConfig(context: AgentRuntimeContext) {
  return { custom: { ...context } };
}
