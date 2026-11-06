import { presentTool } from "@/components/assistant-ui/elements/tool-ui/tool-presentation";
import { Globe } from "lucide-react";
it.each([
  ["web_search", "已搜索网页"],
  ["web_fetch", "已读取网页"],
])("presents %s as the web operation", (toolName, title) => {
  expect(
    presentTool({ toolName, status: { type: "complete" } }, {}),
  ).toMatchObject({ category: "web", Icon: Globe, title });
  expect(
    presentTool({ toolName, status: { type: "complete" }, isError: true }, {}),
  ).toMatchObject({ category: "web", Icon: Globe, failed: true });
});
it("keeps the operation stable across failure and stops historical shimmer", () => {
  const scope = { liveRunning: true };
  const running = presentTool(
    {
      toolName: "execute",
      args: { command: "python check.py" },
      status: { type: "running" },
    },
    scope,
  );
  const failed = presentTool(
    {
      toolName: "execute",
      args: { command: "python check.py" },
      status: { type: "complete" },
      isError: true,
    },
    scope,
  );
  expect(running.category).toBe("command");
  expect(failed.Icon).toBe(running.Icon);
  expect(failed.failed).toBe(true);
  expect(
    presentTool(
      { toolName: "execute", args: {}, status: { type: "running" } },
      { liveRunning: false },
    ).liveRunning,
  ).toBe(false);
});
it("uses native MCP names and qualifies equal titles from different plugins", () => {
  const descriptor = {
    toolCallId: "c",
    adapterToolName: "opaque-alias",
    packageId: "rfem",
    sourceIdentity: "official",
    nativeToolName: "get_results",
    title: "get_results",
  };
  const other = { ...descriptor, toolCallId: "d", packageId: "rhino" };
  expect(
    presentTool(
      {
        toolName: "opaque-alias",
        toolCallId: "c",
        status: { type: "complete" },
      },
      { descriptor, descriptors: [descriptor, other] },
    ),
  ).toMatchObject({ category: "mcp", title: "Get results · rfem" });
});
it("does not infer MCP identity or false mount prefixes", () => {
  expect(
    presentTool(
      { toolName: "rhino__get", args: {}, status: { type: "complete" } },
      {},
    ).category,
  ).toBe("unknown");
  expect(
    presentTool(
      {
        toolName: "read_file",
        args: { file_path: "/skills-other/a" },
        status: { type: "complete" },
      },
      {},
    ).category,
  ).toBe("file");
});
