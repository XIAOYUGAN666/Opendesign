import { createElement, type ReactNode } from "react";

import type { McpCapabilityDescriptor } from "../../connectors/types";
import type { ToolCallSnapshot } from "../lib/toolCalls";
import { parseMcpToolName } from "../lib/toolCalls";
import { GenericMcpToolCard } from "./renderers/GenericMcpToolCard";

export type ToolRendererContext = {
  snapshot: ToolCallSnapshot;
  descriptor?: Partial<McpCapabilityDescriptor>;
};

export type ToolRenderer = {
  id: string;
  matches: (context: ToolRendererContext) => boolean;
  render: (context: ToolRendererContext) => ReactNode;
};

const genericMcpRenderer: ToolRenderer = {
  id: "generic-mcp",
  matches: ({ snapshot }) => parseMcpToolName(snapshot.name) !== null,
  render: (context) => createElement(GenericMcpToolCard, context),
};

const renderers: ToolRenderer[] = [genericMcpRenderer];

export function findToolRenderer(context: ToolRendererContext): ToolRenderer {
  return renderers.find((renderer) => renderer.matches(context)) ?? genericMcpRenderer;
}

export function renderToolWithRegistry(context: ToolRendererContext): ReactNode | null {
  const renderer = renderers.find((entry) => entry.matches(context));
  return renderer?.render(context) ?? null;
}
