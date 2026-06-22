export type HeadlessToolPayload = {
  type: "tool";
  tool_call: {
    id: string;
    name: string;
    args: Record<string, unknown>;
  };
};

export type HeadlessToolResult =
  | { ok: true; id: string; name: string; result: unknown }
  | { ok: false; id: string; name: string; error: string };

type HeadlessToolHandler = (
  args: Record<string, unknown>,
) => unknown | Promise<unknown>;

export const headlessTools: Record<string, HeadlessToolHandler> = {
  frontend_get_selection: async () => window.getSelection()?.toString() ?? "",
};

export function isHeadlessToolPayload(value: unknown): value is HeadlessToolPayload {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<HeadlessToolPayload>;
  return (
    candidate.type === "tool" &&
    typeof candidate.tool_call?.id === "string" &&
    typeof candidate.tool_call.name === "string" &&
    typeof candidate.tool_call.args === "object" &&
    candidate.tool_call.args !== null
  );
}

export async function runHeadlessToolPayload(
  payload: HeadlessToolPayload,
): Promise<HeadlessToolResult> {
  const handler = headlessTools[payload.tool_call.name];
  if (!handler) {
    return {
      ok: false,
      id: payload.tool_call.id,
      name: payload.tool_call.name,
      error: `Unknown frontend headless tool: ${payload.tool_call.name}`,
    };
  }

  try {
    const result = await handler(payload.tool_call.args);
    return {
      ok: true,
      id: payload.tool_call.id,
      name: payload.tool_call.name,
      result,
    };
  } catch (error) {
    return {
      ok: false,
      id: payload.tool_call.id,
      name: payload.tool_call.name,
      error: error instanceof Error ? error.message : String(error),
    };
  }
}
